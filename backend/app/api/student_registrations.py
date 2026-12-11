from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import case, func, or_, select
from sqlalchemy.orm import Session

from app.api.registration_common import add_history, registration_block_reason
from app.core.dependencies import require_roles
from app.core.transactions import database_write
from app.database import get_db
from app.models.course import Course
from app.models.enrollment import Enrollment
from app.models.english_class import EnglishClass
from app.models.registration_request import RegistrationRequest
from app.models.user import User
from app.schemas.registration import (
    RegistrationCreate, RegistrationRequestListResponse, RegistrationRequestResponse,
    RequestStatus, StudentRegistrationCatalog, StudentRequestDetail, StudentRequestPage,
)
from app.services.attendance_statistics import search_pattern
from app.services.scheduling_rules import apply_schedule_lock_timeout


router = APIRouter(prefix="/student", tags=["Student - Registrations"])


def available_classes_query(q: str = ""):
    active_count = select(func.count(Enrollment.id)).where(
        Enrollment.class_id == EnglishClass.id, Enrollment.status == "active",
    ).correlate(EnglishClass).scalar_subquery()
    conditions = [
        EnglishClass.status == "pending",
        EnglishClass.study_pattern.in_(("246", "357")),
        EnglishClass.shift_code.in_(("evening_1", "evening_2")),
        active_count < EnglishClass.max_students,
    ]
    if q.strip():
        search = q.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        conditions.append(EnglishClass.name.ilike(f"%{search}%", escape="\\"))
    return active_count, conditions


def list_available_classes(db: Session, q: str, limit: int, offset: int, *,
                           course_id: UUID | None = None, study_pattern: str | None = None, shift_code: str | None = None):
    active_count, conditions = available_classes_query(q)
    for field, value in ((EnglishClass.course_id, course_id), (EnglishClass.study_pattern, study_pattern), (EnglishClass.shift_code, shift_code)):
        if value is not None:
            conditions.append(field == value)
    if course_id is not None:
        conditions.extend((Course.status == "active", Course.deleted_at.is_(None)))
    base = select(EnglishClass, active_count.label("active_count")).join(Course, Course.id == EnglishClass.course_id).where(*conditions)
    rows = db.execute(
        base.order_by(EnglishClass.name, EnglishClass.id).offset(offset).limit(limit)
    ).all()
    total = db.scalar(select(func.count()).select_from(base.subquery())) or 0
    return {
        "items": [{
            "id": item.id, "name": item.name, "course_id": item.course_id,
            "course_name": item.course_name, "study_pattern": item.study_pattern,
            "shift_code": item.shift_code, "max_students": item.max_students,
            "active_enrollments": count, "remaining_slots": item.max_students - count,
        } for item, count in rows],
        "total": total,
    }


@router.get("/registration-classes")
def get_registration_classes(student: User = Depends(require_roles("student"))):
    raise HTTPException(status_code=410, detail="Vui lòng đăng ký khóa học và chọn lịch, ca mong muốn.")


@router.get("/registration-courses", response_model=StudentRegistrationCatalog)
def get_registration_courses(
    q: str = Query(default="", max_length=150),
    limit: int = Query(default=50, ge=1, le=100), offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db), student: User = Depends(require_roles("student")),
):
    conditions = [Course.status == "active", Course.deleted_at.is_(None)]
    if q.strip():
        pattern = search_pattern(q)
        conditions.append(or_(Course.name.ilike(pattern, escape="\\"), Course.code.ilike(pattern, escape="\\"),
                              Course.program.ilike(pattern, escape="\\")))
    total = db.scalar(select(func.count()).select_from(Course).where(*conditions)) or 0
    items = db.scalars(select(Course).where(*conditions).order_by(
        Course.name, Course.id,
    ).limit(limit).offset(offset)).all()
    return {"items": items, "total": total, "registration_block_reason": registration_block_reason(db, student.id)}


@router.post("/registration-requests", response_model=RegistrationRequestResponse, status_code=201)
def submit_registration(
    data: RegistrationCreate,
    db: Session = Depends(get_db),
    student: User = Depends(require_roles("student")),
):
    with database_write(db, "Bạn đã có một yêu cầu đang mở"):
        apply_schedule_lock_timeout(db)
        # Course first serializes submissions with deactivation and class cancellation.
        item = db.scalar(select(Course).where(Course.id == data.course_id).with_for_update(of=Course))
        if item is None or item.deleted_at is not None or item.status != "active":
            raise HTTPException(status_code=404, detail="Khóa học không còn nhận đăng ký")
        db.scalar(select(User).where(User.id == student.id).with_for_update(of=User))
        reason = registration_block_reason(db, student.id)
        if reason:
            raise HTTPException(status_code=409, detail=reason)
        request = RegistrationRequest(
            student_id=student.id, course_id=item.id, study_pattern=data.study_pattern,
            shift_code=data.shift_code, status="pending",
        )
        db.add(request)
        db.flush()
        add_history(db, request, student, "submit", "pending")
    db.refresh(request)
    return request


@router.get("/registration-requests", response_model=RegistrationRequestListResponse)
def get_my_requests(
    limit: int = Query(default=50, ge=1, le=100), offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    student: User = Depends(require_roles("student")),
):
    conditions = [RegistrationRequest.student_id == student.id]
    items = db.scalars(select(RegistrationRequest).where(*conditions).order_by(
        RegistrationRequest.created_at.desc(), RegistrationRequest.id,
    ).offset(offset).limit(limit)).all()
    total = db.scalar(select(func.count()).select_from(RegistrationRequest).where(*conditions)) or 0
    return {"items": items, "total": total}


@router.get("/registration-requests/summary", response_model=StudentRequestPage)
def my_request_summaries(
    q: str = Query(default="", max_length=150), status: RequestStatus | None = None,
    limit: int = Query(default=10, ge=1, le=100), offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db), student: User = Depends(require_roles("student")),
):
    owned = RegistrationRequest.student_id == student.id
    counts = dict(db.execute(select(RegistrationRequest.status, func.count()).where(owned).group_by(RegistrationRequest.status)).tuples().all())
    query = select(
        RegistrationRequest.id, RegistrationRequest.requested_class_id, EnglishClass.name.label("requested_class_name"),
        Course.name.label("course_name"), Course.id.label("requested_course_id"),
        func.coalesce(RegistrationRequest.study_pattern, EnglishClass.study_pattern).label("study_pattern"),
        func.coalesce(RegistrationRequest.shift_code, EnglishClass.shift_code).label("shift_code"),
        RegistrationRequest.status, RegistrationRequest.created_at,
    ).select_from(RegistrationRequest).outerjoin(
        EnglishClass, EnglishClass.id == RegistrationRequest.requested_class_id,
    ).join(Course, Course.id == func.coalesce(RegistrationRequest.course_id, EnglishClass.course_id)).where(owned)
    if status:
        query = query.where(RegistrationRequest.status == status)
    if q.strip():
        pattern = search_pattern(q)
        query = query.where(or_(EnglishClass.name.ilike(pattern, escape="\\"), Course.name.ilike(pattern, escape="\\")))
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    items = db.execute(query.order_by(
        case((RegistrationRequest.status == "pending", 0), else_=1),
        RegistrationRequest.created_at.desc(), RegistrationRequest.id,
    ).limit(limit).offset(offset)).mappings().all()
    return {"items": items, "total": total, "counts": counts}


@router.get("/registration-requests/{request_id}", response_model=StudentRequestDetail)
def my_request_detail(
    request_id: UUID, db: Session = Depends(get_db), student: User = Depends(require_roles("student")),
):
    request = db.scalar(select(RegistrationRequest).where(
        RegistrationRequest.id == request_id, RegistrationRequest.student_id == student.id,
    ))
    if request is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy yêu cầu đăng ký của bạn")
    item = request.requested_class
    enrollment = db.scalar(select(Enrollment).where(
        Enrollment.request_id == request.id, Enrollment.student_id == student.id,
    ).order_by(case((Enrollment.status == "active", 0), else_=1), Enrollment.enrolled_at.desc(), Enrollment.id.desc()).limit(1))
    return {
        "id": request.id, "requested_class_id": request.requested_class_id, "requested_class_name": request.requested_class_name,
        "requested_course_id": request.requested_course_id, "course_name": request.requested_course_name, "status": request.status, "created_at": request.created_at,
        "study_pattern": request.study_pattern if request.course_id else item.study_pattern,
        "shift_code": request.shift_code if request.course_id else item.shift_code,
        "proposed_class_name": request.proposed_class_name, "reviewed_at": request.reviewed_at,
        "enrollment_class_id": enrollment.class_id if enrollment else None,
        "enrollment_class_name": enrollment.class_name if enrollment else None,
        "enrollment_status": enrollment.status if enrollment else None,
        "enrollment_class_status": enrollment.english_class.status if enrollment else None,
        "history": [{
            "id": event.id, "action": event.action, "to_status": event.to_status,
            "enrollment_id": event.enrollment_id,
            "created_at": event.created_at, "note": event.note if event.action in ("reject", "cancel", "adjust_preferences", "class_cancelled", "course_deactivated", "reservation_requested", "reservation_approved", "reservation_rejected", "reservation_closed") else None,
            "old_study_pattern": event.old_study_pattern, "new_study_pattern": event.new_study_pattern,
            "old_shift_code": event.old_shift_code, "new_shift_code": event.new_shift_code,
        } for event in sorted(request.history, key=lambda event: (event.created_at, event.id))],
    }


@router.post("/registration-requests/{request_id}/confirm", response_model=RegistrationRequestResponse)
def confirm_proposal(
    request_id: UUID,
    student: User = Depends(require_roles("student")),
):
    raise HTTPException(status_code=410, detail="Chức năng đề xuất lớp thay thế hiện đang tạm ngừng.")


@router.post("/registration-requests/{request_id}/reject-proposal", response_model=RegistrationRequestResponse)
def reject_proposal(
    request_id: UUID,
    student: User = Depends(require_roles("student")),
):
    raise HTTPException(status_code=410, detail="Chức năng đề xuất lớp thay thế hiện đang tạm ngừng.")
