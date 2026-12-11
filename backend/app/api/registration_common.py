from uuid import UUID
from collections.abc import Sequence
from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from app.models.enrollment import Enrollment
from app.models.course import Course
from app.models.english_class import EnglishClass
from app.models.registration_request import RegistrationRequest, RegistrationRequestHistory
from app.models.user import User
from app.models.course_reservation import CourseReservation


OPEN_STATUSES = ("pending", "awaiting_student_confirmation", "student_confirmed")


def lock_course(db: Session, course_id: UUID) -> Course:
    course = db.scalar(select(Course).where(Course.id == course_id).with_for_update(of=Course)
                       .execution_options(populate_existing=True))
    if course is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy khóa học")
    return course


def waiting_course_requests(course_id: UUID):
    return select(RegistrationRequest).where(
        RegistrationRequest.status.in_(OPEN_STATUSES),
        or_(RegistrationRequest.course_id == course_id, and_(RegistrationRequest.course_id.is_(None),
            RegistrationRequest.requested_class_id.in_(select(EnglishClass.id).where(EnglishClass.course_id == course_id)))),
    )


def cancel_course_waiting(db: Session, course: Course, actor: User, reason: str | None) -> int:
    # Caller holds the course lock; submissions and assignments take that lock before student locks.
    statement = waiting_course_requests(course.id)
    student_ids = db.scalars(statement.with_only_columns(RegistrationRequest.student_id).distinct()).all()
    if not student_ids:
        return 0
    if not reason:
        raise HTTPException(status_code=422, detail="Vui lòng nhập lý do hủy nhu cầu đang chờ khi ngừng hoặc xóa khóa học.")
    db.scalars(select(User).where(User.id.in_(student_ids)).order_by(User.id).with_for_update(of=User)).all()
    requests = db.scalars(statement.order_by(RegistrationRequest.id).with_for_update(of=RegistrationRequest)
                          .execution_options(populate_existing=True)).unique().all()
    if requests and db.scalar(select(Enrollment.id).where(
        Enrollment.request_id.in_([r.id for r in requests]), Enrollment.status == "active",
    ).limit(1)):
        raise HTTPException(status_code=409, detail="Có nhu cầu chờ nhưng đã có ghi danh active; dữ liệu cũ cần được kiểm tra, chưa thay đổi hồ sơ.")
    at = datetime.now(timezone.utc)
    for request in requests:
        add_history(db, request, actor, "course_deactivated", "cancelled", request.requested_class_id, reason)
        request.status, request.reviewed_by, request.reviewed_at = "cancelled", actor.id, at
    return len(requests)


def registration_block_reasons(db: Session, student_ids: Sequence[UUID], exclude_request_ids: Sequence[UUID] = (), *, exclude_enrollment_id: UUID | None = None, exclude_reservation_id: UUID | None = None) -> dict[UUID, str]:
    open_request = select(RegistrationRequest.student_id).where(
        RegistrationRequest.student_id.in_(student_ids), RegistrationRequest.status.in_(OPEN_STATUSES),
    )
    if exclude_request_ids:
        open_request = open_request.where(RegistrationRequest.id.not_in(exclude_request_ids))
    reasons = {student_id: "Bạn đang có yêu cầu chờ xếp lớp. Vui lòng liên hệ tư vấn viên nếu cần thay đổi."
               for student_id in db.scalars(open_request).all()}
    enrolled_statement = select(Enrollment.student_id).join(EnglishClass, EnglishClass.id == Enrollment.class_id).where(
        Enrollment.student_id.in_(student_ids), Enrollment.status == "active",
        EnglishClass.status.in_(("pending", "ongoing")),
    )
    if exclude_enrollment_id is not None:
        enrolled_statement = enrolled_statement.where(Enrollment.id != exclude_enrollment_id)
    enrolled = db.scalars(enrolled_statement).all()
    for student_id in enrolled:
        reasons.setdefault(student_id, "Bạn đang ghi danh tại lớp chờ khai giảng hoặc đang học. Bạn có thể đăng ký khóa học khi lớp hiện tại đã kết thúc.")
    reserved = select(CourseReservation.student_id).where(CourseReservation.student_id.in_(student_ids), CourseReservation.status == "active")
    if exclude_reservation_id is not None:
        reserved = reserved.where(CourseReservation.id != exclude_reservation_id)
    for student_id in db.scalars(reserved):
        reasons.setdefault(student_id, "Bạn đang bảo lưu khóa học. Vui lòng liên hệ tư vấn viên để học trở lại hoặc xử lý hồ sơ.")
    return reasons


def registration_block_reason(db: Session, student_id: UUID, exclude_request_id: UUID | None = None, *, exclude_enrollment_id: UUID | None = None) -> str | None:
    return registration_block_reasons(db, [student_id], [exclude_request_id] if exclude_request_id else [], exclude_enrollment_id=exclude_enrollment_id).get(student_id)


def enrollment_count(db: Session, class_id: UUID) -> int:
    return db.scalar(select(func.count()).select_from(Enrollment).where(
        Enrollment.class_id == class_id, Enrollment.status == "active",
    )) or 0


def ensure_available(db: Session, item: EnglishClass) -> int:
    if item.status != "pending" or item.study_pattern not in ("246", "357") or item.shift_code not in ("evening_1", "evening_2"):
        raise HTTPException(status_code=409, detail="Lớp không còn nhận đăng ký hoặc lịch học không hợp lệ")
    active = enrollment_count(db, item.id)
    if active >= item.max_students:
        raise HTTPException(status_code=409, detail="Lớp đã đủ sĩ số")
    return active


def ensure_not_enrolled(db: Session, student_id: UUID, class_id: UUID) -> None:
    if db.scalar(select(Enrollment.id).where(
        Enrollment.student_id == student_id, Enrollment.class_id == class_id,
        Enrollment.status == "active",
    ).limit(1)):
        raise HTTPException(status_code=409, detail="Học viên đã được ghi danh vào lớp này")


def add_history(
    db: Session, request: RegistrationRequest, actor: User, action: str,
    to_status: str, related_class_id: UUID | None = None, note: str | None = None,
    *, old_study_pattern: str | None = None, new_study_pattern: str | None = None,
    old_shift_code: str | None = None, new_shift_code: str | None = None,
    enrollment_id: UUID | None = None,
) -> None:
    db.add(RegistrationRequestHistory(
        request_id=request.id, actor_id=actor.id, action=action,
        from_status=None if action == "submit" else request.status,
        to_status=to_status, related_class_id=related_class_id, note=note,
        old_study_pattern=old_study_pattern, new_study_pattern=new_study_pattern,
        old_shift_code=old_shift_code, new_shift_code=new_shift_code,
        enrollment_id=enrollment_id,
    ))


def find_request(db: Session, request_id: UUID, *, lock: bool = False) -> RegistrationRequest:
    statement = select(RegistrationRequest).where(RegistrationRequest.id == request_id)
    if lock:
        statement = statement.with_for_update(of=RegistrationRequest).execution_options(populate_existing=True)
    request = db.scalar(statement)
    if request is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy yêu cầu đăng ký")
    return request
