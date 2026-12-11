from datetime import datetime, timezone
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.classes import find_class
from app.core.dependencies import require_roles
from app.core.transactions import database_write
from app.database import get_db
from app.models.english_class import EnglishClass
from app.models.teacher_assignment import TeacherAssignment
from app.models.user import User
from app.models.class_session import ClassSession
from app.schemas.english_class import ClassResponse
from app.schemas.teacher_assignment import (
    AssignmentCreate, AssignmentUpdate, AssignmentResponse, AssignmentListResponse,
    AssignmentClassListResponse, TeacherListResponse,
)
from app.services.scheduling_rules import require_teacher_schedule_free, schedule_write


router = APIRouter(prefix="/admin/teacher-assignments", tags=["Admin - Teacher Assignments"], dependencies=[Depends(require_roles("admin"))])
CONFLICT = "Giáo viên bị trùng lịch/ca hoặc lớp đã có giáo viên đang hiệu lực"


def search_pattern(q: str) -> str:
    return "%" + q.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


def find_assignment(db: Session, assignment_id: UUID, *, lock: bool = False) -> TeacherAssignment:
    statement = select(TeacherAssignment).where(TeacherAssignment.id == assignment_id)
    if lock:
        statement = statement.with_for_update(of=TeacherAssignment).execution_options(populate_existing=True)
    item = db.scalar(statement)
    if item is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy phân công giáo viên")
    return item


def cancel(item: TeacherAssignment) -> None:
    if item.status != "active":
        raise HTTPException(status_code=409, detail="Phân công đã được hủy")
    item.status = "cancelled"
    item.cancelled_at = datetime.now(timezone.utc)


def prepare_assignment(
    db: Session, item: EnglishClass, teacher_id: UUID, excluded_id: UUID | None = None, *, check_schedule: bool = True,
) -> TeacherAssignment:
    if item.status not in ("pending", "ongoing"):
        raise HTTPException(status_code=409, detail="Không thể phân công lớp đã kết thúc hoặc đã hủy")
    teacher = db.scalar(select(User).where(User.id == teacher_id).with_for_update().execution_options(populate_existing=True))
    if teacher is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy giáo viên")
    if teacher.role != "teacher" or teacher.status != "active":
        raise HTTPException(status_code=409, detail="Chỉ được chọn giáo viên có tài khoản đang hoạt động")
    conditions = [TeacherAssignment.status == "active", TeacherAssignment.class_id == item.id]
    if excluded_id is not None:
        conditions.append(TeacherAssignment.id != excluded_id)
    if db.scalar(select(TeacherAssignment.id).where(*conditions).limit(1)):
        raise HTTPException(status_code=409, detail=CONFLICT)
    if check_schedule:
        require_teacher_schedule_free(db, teacher.id, item, item.start_date, item.end_date)
    return TeacherAssignment(teacher_id=teacher.id, class_id=item.id, study_pattern=item.study_pattern, shift_code=item.shift_code, status="active")


@router.get("/teachers", response_model=TeacherListResponse)
def list_available_teachers(
    q: str = Query(default="", max_length=150),
    limit: int = Query(default=50, ge=1, le=100), offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    conditions = [User.role == "teacher", User.status == "active"]
    if q.strip():
        pattern = search_pattern(q)
        conditions.append(or_(User.full_name.ilike(pattern, escape="\\"), User.email.ilike(pattern, escape="\\")))
    items = db.execute(select(User.id, User.full_name, User.email).where(*conditions).order_by(User.full_name, User.id).offset(offset).limit(limit)).all()
    total = db.scalar(select(func.count()).select_from(User).where(*conditions))
    return {"items": items, "total": total}


@router.get("/classes", response_model=AssignmentClassListResponse)
def list_assignment_classes(
    q: str = Query(default="", max_length=150), course_id: UUID | None = None,
    assignment_status: Literal["assigned", "unassigned"] | None = None,
    limit: int = Query(default=10, ge=1, le=100), offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    # The unique active-class index keeps this outer join at one row per class.
    base = (
        select(EnglishClass, TeacherAssignment)
        .outerjoin(TeacherAssignment, (TeacherAssignment.class_id == EnglishClass.id)
                   & (TeacherAssignment.status == "active"))
        .outerjoin(User, User.id == TeacherAssignment.teacher_id)
        .where(EnglishClass.status.in_(("pending", "ongoing")))
    )
    if course_id is not None:
        base = base.where(EnglishClass.course_id == course_id)
    if assignment_status is not None:
        base = base.where(TeacherAssignment.id.is_not(None) if assignment_status == "assigned"
                          else TeacherAssignment.id.is_(None))
    if q.strip():
        pattern = search_pattern(q)
        base = base.where(or_(EnglishClass.name.ilike(pattern, escape="\\"),
                              User.full_name.ilike(pattern, escape="\\"),
                              User.email.ilike(pattern, escape="\\")))
    total, assigned = db.execute(base.with_only_columns(
        func.count(EnglishClass.id), func.count(TeacherAssignment.id), maintain_column_froms=True,
    )).one()
    has_scheduled_sessions = select(ClassSession.id).where(
        ClassSession.teacher_assignment_id == TeacherAssignment.id,
        ClassSession.status == "scheduled",
    ).correlate(TeacherAssignment).exists()
    rows = db.execute(base.add_columns(has_scheduled_sessions).order_by(
        EnglishClass.created_at.desc(), EnglishClass.id,
    ).offset(offset).limit(limit)).all()
    return {
        "items": [{**ClassResponse.model_validate(item).model_dump(), "assignment": assignment,
                   "has_scheduled_sessions": has_scheduled}
                  for item, assignment, has_scheduled in rows],
        "total": total,
        "stats": {"assigned": assigned, "unassigned": total - assigned, "total": total},
    }


@router.get("", response_model=AssignmentListResponse)
def list_assignments(
    q: str = Query(default="", max_length=150),
    teacher_id: UUID | None = None, class_id: UUID | None = None,
    status: Literal["active", "cancelled"] | None = None,
    limit: int = Query(default=50, ge=1, le=100), offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    conditions = []
    for field, value in (("teacher_id", teacher_id), ("class_id", class_id), ("status", status)):
        if value is not None:
            conditions.append(getattr(TeacherAssignment, field) == value)
    if q.strip():
        pattern = search_pattern(q)
        conditions.append(or_(EnglishClass.name.ilike(pattern, escape="\\"), User.full_name.ilike(pattern, escape="\\"), User.email.ilike(pattern, escape="\\")))
    base = select(TeacherAssignment).join(EnglishClass, EnglishClass.id == TeacherAssignment.class_id).join(User, User.id == TeacherAssignment.teacher_id).where(*conditions)
    items = db.scalars(base.order_by(TeacherAssignment.created_at.desc(), TeacherAssignment.id).offset(offset).limit(limit)).all()
    total = db.scalar(select(func.count()).select_from(base.subquery()))
    return {"items": items, "total": total}


@router.post("", response_model=AssignmentResponse, status_code=201)
def create_assignment(data: AssignmentCreate, db: Session = Depends(get_db)):
    with schedule_write(db, CONFLICT):
        item = find_class(db, data.class_id, lock=True)
        assignment = prepare_assignment(db, item, data.teacher_id)
        db.add(assignment)
    db.refresh(assignment)
    return assignment


@router.put("/{assignment_id}", response_model=AssignmentResponse)
def update_assignment(assignment_id: UUID, data: AssignmentUpdate, db: Session = Depends(get_db)):
    with schedule_write(db, CONFLICT):
        existing = find_assignment(db, assignment_id)
        # Match class edits/completion: class -> assignment -> target teacher.
        item = find_class(db, existing.class_id, lock=True)
        existing = find_assignment(db, assignment_id, lock=True)
        if existing.status != "active":
            raise HTTPException(status_code=409, detail="Không thể sửa phân công đã hủy")
        if existing.teacher_id != data.teacher_id and db.scalar(select(ClassSession.id).where(
            ClassSession.teacher_assignment_id == existing.id,
            ClassSession.status == "scheduled",
        ).limit(1)):
            raise HTTPException(status_code=409, detail="Hay huy cac buoi hoc da len lich truoc khi doi giao vien")
        assignment = prepare_assignment(
            db, item, data.teacher_id, existing.id, check_schedule=existing.teacher_id != data.teacher_id,
        )
        if existing.teacher_id == data.teacher_id:
            assignment = existing
        else:
            cancel(existing)
            db.flush()
            db.add(assignment)
    db.refresh(assignment)
    return assignment


@router.post("/{assignment_id}/cancel", response_model=AssignmentResponse)
def cancel_assignment(assignment_id: UUID, db: Session = Depends(get_db)):
    with database_write(db, "Không thể hủy phân công lúc này"):
        item = find_assignment(db, assignment_id)
        find_class(db, item.class_id, lock=True)
        item = find_assignment(db, assignment_id, lock=True)
        if db.scalar(select(ClassSession.id).where(
            ClassSession.teacher_assignment_id == item.id,
            ClassSession.status == "scheduled",
        ).limit(1)):
            raise HTTPException(status_code=409, detail="Hay huy cac buoi hoc da len lich truoc khi huy phan cong")
        cancel(item)
    db.refresh(item)
    return item
