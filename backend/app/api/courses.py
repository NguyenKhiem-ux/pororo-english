from datetime import datetime, timezone
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.dependencies import require_roles
from app.api.registration_common import cancel_course_waiting, waiting_course_requests
from app.core.transactions import database_write
from app.database import get_db
from app.models.course import Course
from app.models.registration_request import RegistrationRequest
from app.models.user import User
from app.schemas.course import CourseInput, CourseListResponse, CourseResponse, CourseStatus, CourseUpdate, CourseDeactivation, CourseDeactivationCheck
from app.services.scheduling_rules import apply_schedule_lock_timeout


router = APIRouter(
    prefix="/admin/courses",
    tags=["Admin - Courses"],
    dependencies=[Depends(require_roles("admin"))],
)


def find_course(db: Session, course_id: UUID, *, lock: bool = False) -> Course:
    statement = select(Course).where(Course.id == course_id, Course.deleted_at.is_(None))
    if lock:
        statement = statement.with_for_update().execution_options(populate_existing=True)
    course = db.scalar(statement)
    if course is None:
        raise HTTPException(status_code=404, detail="Khong tim thay khoa hoc")
    return course


@router.get("", response_model=CourseListResponse)
def list_courses(
    q: str = Query(default="", max_length=150),
    status: CourseStatus | None = None,
    sort_by: Literal["name", "created_at"] = "created_at",
    sort_order: Literal["asc", "desc"] = "desc",
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    conditions = [Course.deleted_at.is_(None)]
    if q.strip():
        # Treat SQL wildcard characters as literal search text.
        search = q.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        conditions.append(or_(
            Course.name.ilike(f"%{search}%", escape="\\"),
            Course.program.ilike(f"%{search}%", escape="\\"),
            Course.code.ilike(f"%{search}%", escape="\\"),
        ))
    if status is not None:
        conditions.append(Course.status == status)
    column = getattr(Course, sort_by)
    items = db.scalars(
        select(Course).where(*conditions)
        .order_by(column.asc() if sort_order == "asc" else column.desc(), Course.id)
        .offset(offset).limit(limit)
    ).all()
    total = db.scalar(select(func.count()).select_from(Course).where(*conditions))
    return {"items": items, "total": total}


@router.get("/{course_id}", response_model=CourseResponse)
def get_course(course_id: UUID, db: Session = Depends(get_db)):
    return find_course(db, course_id)


@router.get("/{course_id}/deactivation-check", response_model=CourseDeactivationCheck)
def deactivation_check(course_id: UUID, db: Session = Depends(get_db)):
    course = find_course(db, course_id)
    statement = waiting_course_requests(course.id).with_only_columns(RegistrationRequest.id)
    return {"course_id": course.id, "waiting_requests": db.scalar(select(func.count()).select_from(statement.subquery())) or 0}


@router.post("", response_model=CourseResponse, status_code=201)
def create_course(data: CourseInput, db: Session = Depends(get_db)):
    course = Course(**data.model_dump())
    with database_write(db, "Mã khóa học đã tồn tại", {"uq_courses_code": "Mã khóa học đã tồn tại"}):
        db.add(course)
    db.refresh(course)
    return course


@router.put("/{course_id}", response_model=CourseResponse)
def update_course(course_id: UUID, data: CourseUpdate, db: Session = Depends(get_db), user: User = Depends(require_roles("admin"))):
    with database_write(db, "Mã khóa học đã tồn tại", {"uq_courses_code": "Mã khóa học đã tồn tại"}):
        apply_schedule_lock_timeout(db)
        course = find_course(db, course_id, lock=True)
        values = data.model_dump()
        reason = values.pop("deactivation_reason")
        # Older clients omit description; only an explicit value clears or replaces it.
        if "description" not in data.model_fields_set:
            values.pop("description")
        for field in ("code", "default_min_students", "default_max_students"):
            if field not in data.model_fields_set:
                values.pop(field)
        minimum = values.get("default_min_students", course.default_min_students)
        maximum = values.get("default_max_students", course.default_max_students)
        if (minimum is None) != (maximum is None) or (minimum is not None and minimum > maximum):
            raise HTTPException(status_code=422, detail="Cần đủ sĩ số mặc định tối thiểu và tối đa; tối thiểu không được vượt quá tối đa")
        if course.status == "active" and data.status == "inactive":
            cancel_course_waiting(db, course, user, reason)
        for field, value in values.items():
            setattr(course, field, value)
    db.refresh(course)
    return course


@router.delete("/{course_id}", status_code=204)
def delete_course(course_id: UUID, data: CourseDeactivation | None = None, db: Session = Depends(get_db), user: User = Depends(require_roles("admin"))):
    with database_write(db, "Không thể xóa khóa học lúc này; chưa thay đổi dữ liệu"):
        apply_schedule_lock_timeout(db)
        course = find_course(db, course_id, lock=True)
        cancel_course_waiting(db, course, user, data.reason if data else None)
        course.deleted_at = datetime.now(timezone.utc)
        course.status = "inactive"
    return Response(status_code=204)
