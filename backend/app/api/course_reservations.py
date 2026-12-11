from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.registration_common import add_history, find_request, lock_course, registration_block_reason
from app.core.dependencies import require_roles
from app.core.transactions import database_write
from app.database import get_db
from app.models.course import Course
from app.models.course_reservation import CourseReservation
from app.models.enrollment import Enrollment
from app.models.english_class import EnglishClass
from app.models.class_session import ClassSession
from app.models.user import User
from app.schemas.course_reservation import (
    ReservationClosure, ReservationCreate, ReservationDecision, ReservationList,
    ReservationResponse, ReservationStatus, StudentReservations,
)
from app.services.attendance_statistics import search_pattern
from app.services.course_reservations import reservation_blockers
from app.services.scheduling_rules import apply_schedule_lock_timeout
from app.services.session_lifecycle import session_progress

router = APIRouter(tags=["Course Reservations"])
staff_roles = require_roles("admin", "consultant")
CONFLICT = "Hồ sơ bảo lưu hoặc ghi danh đã thay đổi; chưa lưu thay đổi, vui lòng tải lại."


def find_reservation(db: Session, reservation_id: UUID, *, lock=False):
    statement = select(CourseReservation).where(CourseReservation.id == reservation_id)
    if lock:
        statement = statement.with_for_update(of=CourseReservation).execution_options(populate_existing=True)
    row = db.scalar(statement)
    if row is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy hồ sơ bảo lưu")
    return row


def lock_reservation_context(db: Session, reservation_id: UUID):
    apply_schedule_lock_timeout(db)
    initial = find_reservation(db, reservation_id)
    lock_course(db, initial.course_id)
    db.scalar(select(User).where(User.id == initial.student_id).with_for_update(of=User))
    item = db.scalar(select(EnglishClass).where(EnglishClass.id == initial.original_class_id)
                     .with_for_update(of=EnglishClass).execution_options(populate_existing=True))
    request = find_request(db, initial.request_id, lock=True)
    enrollment = db.scalar(select(Enrollment).where(Enrollment.id == initial.original_enrollment_id)
                           .with_for_update(of=Enrollment).execution_options(populate_existing=True))
    row = find_reservation(db, reservation_id, lock=True)
    if enrollment is None or (enrollment.student_id, enrollment.class_id, enrollment.request_id) != (row.student_id, row.original_class_id, row.request_id) or item.course_id != row.course_id:
        raise HTTPException(status_code=409, detail="Liên kết hồ sơ cũ không nhất quán; không tự sửa lịch sử.")
    return row, item, request, enrollment


def require_original_request(request, enrollment, item):
    if request.student_id != enrollment.student_id or request.status != "approved" or request.requested_class_id != item.id or request.requested_course_id != item.course_id:
        raise HTTPException(status_code=409, detail="Yêu cầu và ghi danh cũ không nhất quán; cần kiểm tra hồ sơ.")


@router.get("/student/course-reservations", response_model=StudentReservations)
def student_reservations(student: User = Depends(require_roles("student")), db: Session = Depends(get_db)):
    rows = db.scalars(select(CourseReservation).where(CourseReservation.student_id == student.id)
                      .order_by(CourseReservation.created_at.desc(), CourseReservation.id.desc())).unique().all()
    enrolled = db.scalars(select(Enrollment).where(Enrollment.student_id == student.id, Enrollment.status == "active")
                          .order_by(Enrollment.id)).unique().all()
    class_ids = [row.class_id for row in enrolled]
    counts = dict(db.execute(select(ClassSession.class_id, func.count()).where(
        ClassSession.class_id.in_(class_ids), ClassSession.status == "completed", ClassSession.confirmed_at.is_not(None),
    ).group_by(ClassSession.class_id)).all()) if class_ids else {}
    effective = any(row.status in ("pending", "active") for row in rows)
    options = []
    for enrollment in enrolled:
        item = enrollment.english_class
        count = counts.get(item.id, 0)
        blockers = reservation_blockers(item.status, count, effective)
        options.append({"enrollment_id": enrollment.id, "class_id": item.id, "class_name": item.name,
                        "course_name": item.course_name, "completed_sessions": count, "can_request": not blockers, "blockers": blockers})
    return {"items": rows, "total": len(rows), "options": options}


@router.post("/student/course-reservations", response_model=ReservationResponse, status_code=201)
def submit_reservation(data: ReservationCreate, student: User = Depends(require_roles("student")), db: Session = Depends(get_db)):
    with database_write(db, CONFLICT):
        apply_schedule_lock_timeout(db)
        initial = db.scalar(select(Enrollment).where(Enrollment.id == data.enrollment_id, Enrollment.student_id == student.id))
        if initial is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy ghi danh của bạn")
        lock_course(db, initial.english_class.course_id)
        db.scalar(select(User).where(User.id == student.id).with_for_update(of=User))
        item = db.scalar(select(EnglishClass).where(EnglishClass.id == initial.class_id).with_for_update(of=EnglishClass).execution_options(populate_existing=True))
        request = find_request(db, initial.request_id, lock=True)
        enrollment = db.scalar(select(Enrollment).where(Enrollment.id == data.enrollment_id).with_for_update(of=Enrollment).execution_options(populate_existing=True))
        if enrollment.status != "active":
            raise HTTPException(status_code=409, detail="Ghi danh không còn hiệu lực, không thể gửi yêu cầu bảo lưu.")
        require_original_request(request, enrollment, item)
        count = session_progress(db, item).completed_sessions
        effective = db.scalar(select(CourseReservation.id).where(CourseReservation.student_id == student.id, CourseReservation.status.in_(("pending", "active"))).limit(1)) is not None
        blockers = reservation_blockers(item.status, count, effective)
        if blockers:
            raise HTTPException(status_code=409, detail=" ".join(blockers))
        row = CourseReservation(student_id=student.id, course_id=item.course_id, request_id=request.id,
                                original_enrollment_id=enrollment.id, original_class_id=item.id,
                                reason=data.reason, completed_sessions_at_request=count, status="pending")
        db.add(row)
        add_history(db, request, student, "reservation_requested", request.status, item.id, data.reason)
    db.refresh(row)
    return row


@router.get("/staff/course-reservations", response_model=ReservationList)
def list_reservations(q: str = Query(default="", max_length=150), status: ReservationStatus | None = None,
                      limit: int = Query(default=10, ge=1, le=100), offset: int = Query(default=0, ge=0),
                      staff: User = Depends(staff_roles), db: Session = Depends(get_db)):
    statement = select(CourseReservation).join(User, User.id == CourseReservation.student_id).join(Course, Course.id == CourseReservation.course_id).join(EnglishClass, EnglishClass.id == CourseReservation.original_class_id)
    if status:
        statement = statement.where(CourseReservation.status == status)
    if q.strip():
        pattern = search_pattern(q)
        statement = statement.where(or_(*(field.ilike(pattern, escape="\\") for field in (User.full_name, User.email, User.phone, Course.name, Course.code, EnglishClass.name))))
    total = db.scalar(select(func.count()).select_from(statement.with_only_columns(CourseReservation.id).subquery())) or 0
    items = db.scalars(statement.order_by(CourseReservation.created_at.desc(), CourseReservation.id.desc()).offset(offset).limit(limit)).unique().all()
    return {"items": items, "total": total}


@router.get("/staff/course-reservations/{reservation_id}", response_model=ReservationResponse)
def reservation_detail(reservation_id: UUID, staff: User = Depends(staff_roles), db: Session = Depends(get_db)):
    return find_reservation(db, reservation_id)


@router.post("/staff/course-reservations/{reservation_id}/approve", response_model=ReservationResponse)
def approve_reservation(reservation_id: UUID, staff: User = Depends(staff_roles), db: Session = Depends(get_db)):
    with database_write(db, CONFLICT):
        row, item, request, enrollment = lock_reservation_context(db, reservation_id)
        if row.status != "pending" or enrollment.status != "active" or item.status not in ("pending", "ongoing"):
            raise HTTPException(status_code=409, detail="Yêu cầu hoặc ghi danh không còn phù hợp để duyệt bảo lưu; không sửa hồi tố lịch sử lớp.")
        require_original_request(request, enrollment, item)
        if registration_block_reason(db, row.student_id, exclude_request_id=request.id, exclude_enrollment_id=enrollment.id):
            raise HTTPException(status_code=409, detail="Học viên còn nhu cầu hoặc ghi danh khác hiệu lực; cần kiểm tra hồ sơ cũ.")
        if request.course_id is None:
            request.course_id, request.study_pattern, request.shift_code = item.course_id, item.study_pattern, item.shift_code
        at = datetime.now(timezone.utc)
        enrollment.status, enrollment.cancelled_by, enrollment.cancelled_at = "cancelled", staff.id, at
        row.status, row.reviewed_by, row.reviewed_at = "active", staff.id, at
        add_history(db, request, staff, "reservation_approved", request.status, item.id, row.reason)
    db.refresh(row)
    return row


@router.post("/staff/course-reservations/{reservation_id}/reject", response_model=ReservationResponse)
def reject_reservation(reservation_id: UUID, data: ReservationDecision, staff: User = Depends(staff_roles), db: Session = Depends(get_db)):
    with database_write(db, CONFLICT):
        row, item, request, enrollment = lock_reservation_context(db, reservation_id)
        if row.status != "pending":
            raise HTTPException(status_code=409, detail="Chỉ yêu cầu bảo lưu đang chờ mới được từ chối.")
        row.status, row.reviewed_by, row.reviewed_at, row.review_note = "rejected", staff.id, datetime.now(timezone.utc), data.reason
        add_history(db, request, staff, "reservation_rejected", request.status, item.id, data.reason)
    db.refresh(row)
    return row


@router.post("/staff/course-reservations/{reservation_id}/close", response_model=ReservationResponse)
def close_reservation(reservation_id: UUID, data: ReservationClosure, admin: User = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    with database_write(db, CONFLICT):
        row, item, request, enrollment = lock_reservation_context(db, reservation_id)
        if row.status != "active" or enrollment.status != "cancelled" or request.status != "approved" or db.scalar(select(Enrollment.id).where(Enrollment.request_id == request.id, Enrollment.status == "active").limit(1)):
            raise HTTPException(status_code=409, detail="Hồ sơ không còn đang bảo lưu hoặc đã có ghi danh mới; hãy tải lại.")
        row.status, row.closed_by, row.closed_at, row.closure_reason = "closed", admin.id, datetime.now(timezone.utc), data.reason
        row.refund_required, row.refund_completed = data.refund_required, data.refund_completed
        add_history(db, request, admin, "reservation_closed", "cancelled", item.id, data.reason)
        request.status, request.reviewed_by, request.reviewed_at = "cancelled", admin.id, row.closed_at
    db.refresh(row)
    return row
