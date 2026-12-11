from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.dependencies import require_roles
from app.core.transactions import database_write
from app.database import get_db
from app.models.course import Course
from app.models.english_class import EnglishClass
from app.models.enrollment import Enrollment
from app.models.user import User
from app.schemas.student import (
    StudentEnrollmentListResponse, StudentListResponse, StudentProfileResponse,
    StudentProfileUpdate, StudentResponse,
)
from app.services.account_management import find_account, list_accounts, set_account_status


router = APIRouter(prefix="/admin/students", tags=["Admin - Students"],
                   dependencies=[Depends(require_roles("admin"))])


def find_student(db: Session, student_id: UUID, *, lock: bool = False) -> User:
    return find_account(db, student_id, "student", lock=lock)


def student_responses(db: Session, users: list[User], *, preview: bool) -> list[StudentResponse]:
    if not users:
        return []
    ids = [user.id for user in users]
    has_enrollments = set(db.scalars(select(Enrollment.student_id).where(
        Enrollment.student_id.in_(ids),
    ).distinct()))
    current = select(
        Enrollment.student_id, EnglishClass.id, EnglishClass.name,
        Course.name.label("course_name"), EnglishClass.status,
        func.count().over(partition_by=Enrollment.student_id).label("total"),
        func.row_number().over(partition_by=Enrollment.student_id,
                               order_by=(EnglishClass.name, EnglishClass.id)).label("position"),
    ).select_from(Enrollment).join(EnglishClass, EnglishClass.id == Enrollment.class_id).join(Course, Course.id == EnglishClass.course_id).where(
        Enrollment.student_id.in_(ids), Enrollment.status == "active",
        EnglishClass.status.in_(("pending", "ongoing")),
    ).subquery()
    statement = select(current).order_by(current.c.student_id, current.c.position)
    if preview:
        statement = statement.where(current.c.position <= 2)
    by_student = {user_id: [] for user_id in ids}
    counts = {}
    for row in db.execute(statement).mappings():
        by_student[row["student_id"]].append(row)
        counts[row["student_id"]] = row["total"]
    return [StudentResponse(
        **StudentProfileResponse.model_validate(user).model_dump(),
        current_classes=by_student[user.id], current_class_count=counts.get(user.id, 0),
        has_enrollments=user.id in has_enrollments,
    ) for user in users]


@router.get("", response_model=StudentListResponse)
def list_students(
    q: str = Query(default="", max_length=150), status: Literal["active", "inactive"] | None = None,
    sort_by: Literal["created_at", "full_name"] = "created_at", sort_order: Literal["asc", "desc"] = "desc",
    limit: int = Query(default=10, ge=1, le=100), offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    users, total = list_accounts(db, "student", q, status, sort_by, sort_order, limit, offset)
    return {"items": student_responses(db, users, preview=True), "total": total}


@router.get("/{student_id}", response_model=StudentResponse)
def get_student(student_id: UUID, db: Session = Depends(get_db)):
    return student_responses(db, [find_student(db, student_id)], preview=False)[0]


@router.get("/{student_id}/enrollments", response_model=StudentEnrollmentListResponse)
def student_enrollments(
    student_id: UUID, limit: int = Query(default=10, ge=1, le=100),
    offset: int = Query(default=0, ge=0), db: Session = Depends(get_db),
):
    find_student(db, student_id)
    rows = db.execute(select(
        Enrollment.id, Enrollment.class_id, EnglishClass.name.label("class_name"),
        Course.name.label("course_name"), EnglishClass.status.label("class_status"),
        Enrollment.status, Enrollment.enrolled_at, Enrollment.cancelled_at,
    ).select_from(Enrollment).join(EnglishClass, EnglishClass.id == Enrollment.class_id).join(Course, Course.id == EnglishClass.course_id).where(
        Enrollment.student_id == student_id,
    ).order_by(Enrollment.enrolled_at.desc(), Enrollment.id).offset(offset).limit(limit)).mappings().all()
    total = db.scalar(select(func.count()).select_from(Enrollment).where(Enrollment.student_id == student_id))
    return {"items": rows, "total": total}


@router.put("/{student_id}", response_model=StudentProfileResponse)
def update_student(student_id: UUID, data: StudentProfileUpdate, db: Session = Depends(get_db)):
    with database_write(db, "Không thể cập nhật hồ sơ học viên"):
        student = find_student(db, student_id, lock=True)
        student.full_name = data.full_name
        student.phone = data.phone
        result = StudentProfileResponse.model_validate(student)
    return result


def change_student_status(db: Session, student_id: UUID, expected: str, target: str) -> StudentProfileResponse:
    with database_write(db, "Không thể thay đổi trạng thái tài khoản học viên"):
        student = find_student(db, student_id, lock=True)
        set_account_status(db, student, expected, target)
        result = StudentProfileResponse.model_validate(student)
    return result


@router.post("/{student_id}/lock", response_model=StudentProfileResponse)
def lock_student(student_id: UUID, db: Session = Depends(get_db)):
    return change_student_status(db, student_id, "active", "inactive")


@router.post("/{student_id}/unlock", response_model=StudentProfileResponse)
def unlock_student(student_id: UUID, db: Session = Depends(get_db)):
    return change_student_status(db, student_id, "inactive", "active")
