from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from app.core.dependencies import require_roles
from app.core.transactions import database_write
from app.database import get_db
from app.models.class_session import ClassSession
from app.models.course import Course
from app.models.english_class import EnglishClass
from app.models.teacher_assignment import TeacherAssignment
from app.models.user import User
from app.schemas.account import AccountProfileUpdate
from app.schemas.teacher import (
    TeacherHistoryResponse, TeacherListResponse, TeacherLockBlockers,
    TeacherProfileResponse, TeacherResponse,
)
from app.services.account_management import find_account, list_accounts, set_account_status


router = APIRouter(prefix="/admin/teachers", tags=["Admin - Teachers"],
                   dependencies=[Depends(require_roles("admin"))])


def active_class_conditions():
    return (TeacherAssignment.status == "active", TeacherAssignment.cancelled_at.is_(None),
            EnglishClass.status.in_(("pending", "ongoing")))


def unresolved_sessions():
    return or_(ClassSession.status == "scheduled", and_(
        ClassSession.status == "completed", ClassSession.confirmed_at.is_(None),
    ))


def responsibilities(db: Session, ids: list[UUID]) -> dict[UUID, TeacherLockBlockers]:
    class_counts = dict(db.execute(select(TeacherAssignment.teacher_id, func.count()).select_from(TeacherAssignment).join(
        EnglishClass, EnglishClass.id == TeacherAssignment.class_id,
    ).where(TeacherAssignment.teacher_id.in_(ids), *active_class_conditions()).group_by(TeacherAssignment.teacher_id)).all())
    session_counts = dict(db.execute(select(ClassSession.teacher_id, func.count()).where(
        ClassSession.teacher_id.in_(ids), unresolved_sessions(),
    ).group_by(ClassSession.teacher_id)).all())
    return {teacher_id: TeacherLockBlockers(class_count=class_counts.get(teacher_id, 0),
                                          session_count=session_counts.get(teacher_id, 0)) for teacher_id in ids}


def blocker_details(db: Session, teacher_id: UUID, blockers: TeacherLockBlockers) -> TeacherLockBlockers:
    # Samples stay bounded; the counts above always cover all dates and classes.
    classes = db.execute(select(EnglishClass.id, EnglishClass.name, EnglishClass.status).select_from(
        TeacherAssignment,
    ).join(EnglishClass, EnglishClass.id == TeacherAssignment.class_id).where(
        TeacherAssignment.teacher_id == teacher_id, *active_class_conditions(),
    ).order_by(EnglishClass.name, EnglishClass.id).limit(10)).mappings().all()
    sessions = db.execute(select(
        ClassSession.id, EnglishClass.name.label("class_name"), ClassSession.session_date,
        ClassSession.shift_code, ClassSession.status,
    ).select_from(ClassSession).join(EnglishClass, EnglishClass.id == ClassSession.class_id).where(
        ClassSession.teacher_id == teacher_id, unresolved_sessions(),
    ).order_by(ClassSession.session_date, ClassSession.start_time, ClassSession.id).limit(10)).mappings().all()
    return TeacherLockBlockers(class_count=blockers.class_count, session_count=blockers.session_count,
                               classes=classes, sessions=sessions)


def teacher_responses(db: Session, users: list[User], *, preview: bool) -> list[TeacherResponse]:
    if not users:
        return []
    ids = [user.id for user in users]
    history = set(db.scalars(select(TeacherAssignment.teacher_id).where(TeacherAssignment.teacher_id.in_(ids)).distinct()))
    blockers = responsibilities(db, ids)
    current = select(
        TeacherAssignment.teacher_id, EnglishClass.id, EnglishClass.name, Course.name.label("course_name"),
        EnglishClass.status, TeacherAssignment.study_pattern, TeacherAssignment.shift_code,
        func.count().over(partition_by=TeacherAssignment.teacher_id).label("total"),
        func.row_number().over(partition_by=TeacherAssignment.teacher_id,
                               order_by=(EnglishClass.name, EnglishClass.id)).label("position"),
    ).select_from(TeacherAssignment).join(EnglishClass, EnglishClass.id == TeacherAssignment.class_id).join(
        Course, Course.id == EnglishClass.course_id,
    ).where(TeacherAssignment.teacher_id.in_(ids), *active_class_conditions(),
            TeacherAssignment.study_pattern == EnglishClass.study_pattern,
            TeacherAssignment.shift_code == EnglishClass.shift_code).subquery()
    statement = select(current).order_by(current.c.teacher_id, current.c.position)
    if preview:
        statement = statement.where(current.c.position <= 2)
    classes = {teacher_id: [] for teacher_id in ids}
    counts = {}
    for row in db.execute(statement).mappings():
        classes[row["teacher_id"]].append(row)
        counts[row["teacher_id"]] = row["total"]
    return [TeacherResponse(
        **TeacherProfileResponse.model_validate(user).model_dump(),
        current_classes=classes[user.id], current_class_count=counts.get(user.id, 0),
        has_assignments=user.id in history, lock_allowed=not (blockers[user.id].class_count or blockers[user.id].session_count),
        lock_blockers=blockers[user.id],
    ) for user in users]


@router.get("", response_model=TeacherListResponse)
def list_teachers(
    q: str = Query(default="", max_length=150), status: Literal["active", "inactive"] | None = None,
    sort_by: Literal["created_at", "full_name"] = "created_at", sort_order: Literal["asc", "desc"] = "desc",
    limit: int = Query(default=10, ge=1, le=100), offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    users, total = list_accounts(db, "teacher", q, status, sort_by, sort_order, limit, offset)
    return {"items": teacher_responses(db, users, preview=True), "total": total}


@router.get("/{teacher_id}", response_model=TeacherResponse)
def get_teacher(teacher_id: UUID, db: Session = Depends(get_db)):
    teacher = find_account(db, teacher_id, "teacher")
    result = teacher_responses(db, [teacher], preview=False)[0]
    result.lock_blockers = blocker_details(db, teacher.id, result.lock_blockers)
    return result


@router.get("/{teacher_id}/assignments", response_model=TeacherHistoryResponse)
def teacher_history(
    teacher_id: UUID, limit: int = Query(default=10, ge=1, le=100),
    offset: int = Query(default=0, ge=0), db: Session = Depends(get_db),
):
    find_account(db, teacher_id, "teacher")
    rows = db.execute(select(
        TeacherAssignment.id, TeacherAssignment.class_id, EnglishClass.name.label("class_name"),
        Course.name.label("course_name"), EnglishClass.status.label("class_status"),
        TeacherAssignment.study_pattern, TeacherAssignment.shift_code, TeacherAssignment.status,
        TeacherAssignment.created_at, TeacherAssignment.cancelled_at,
    ).select_from(TeacherAssignment).join(EnglishClass, EnglishClass.id == TeacherAssignment.class_id).join(
        Course, Course.id == EnglishClass.course_id,
    ).where(TeacherAssignment.teacher_id == teacher_id).order_by(
        TeacherAssignment.created_at.desc(), TeacherAssignment.id,
    ).offset(offset).limit(limit)).mappings().all()
    total = db.scalar(select(func.count()).select_from(TeacherAssignment).where(TeacherAssignment.teacher_id == teacher_id))
    return {"items": rows, "total": total}


@router.put("/{teacher_id}", response_model=TeacherProfileResponse)
def update_teacher(teacher_id: UUID, data: AccountProfileUpdate, db: Session = Depends(get_db)):
    with database_write(db, "Không thể cập nhật hồ sơ giáo viên"):
        teacher = find_account(db, teacher_id, "teacher", lock=True)
        teacher.full_name, teacher.phone = data.full_name, data.phone
        result = TeacherProfileResponse.model_validate(teacher)
    return result


@router.post("/{teacher_id}/lock", response_model=TeacherProfileResponse)
def lock_teacher_account(teacher_id: UUID, db: Session = Depends(get_db)):
    with database_write(db, "Không thể khóa tài khoản giáo viên"):
        # Assignment and scheduling writers also lock this User before creating responsibilities.
        teacher = find_account(db, teacher_id, "teacher", lock=True)
        if teacher.status != "active":
            raise HTTPException(409, "Trạng thái tài khoản đã thay đổi. Vui lòng tải lại hồ sơ.")
        blockers = responsibilities(db, [teacher.id])[teacher.id]
        if blockers.class_count or blockers.session_count:
            detail = blocker_details(db, teacher.id, blockers).model_dump(mode="json")
            raise HTTPException(409, detail={
                "code": "TEACHER_RESPONSIBILITIES",
                "message": "Giáo viên còn phân công hoặc buổi giảng dạy chưa xử lý. Vui lòng xử lý tại Phân công giáo viên hoặc Lịch học trước khi khóa.",
                "blockers": detail,
            })
        set_account_status(db, teacher, "active", "inactive")
        result = TeacherProfileResponse.model_validate(teacher)
    return result


@router.post("/{teacher_id}/unlock", response_model=TeacherProfileResponse)
def unlock_teacher_account(teacher_id: UUID, db: Session = Depends(get_db)):
    with database_write(db, "Không thể mở khóa tài khoản giáo viên"):
        teacher = find_account(db, teacher_id, "teacher", lock=True)
        set_account_status(db, teacher, "inactive", "active")
        result = TeacherProfileResponse.model_validate(teacher)
    return result
