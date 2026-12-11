from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.course_reservation import CourseReservation
from app.models.registration_request import RegistrationRequestHistory


def reservation_blockers(class_status: str, completed_sessions: int, has_effective: bool) -> list[str]:
    blockers = []
    if class_status not in ("pending", "ongoing"):
        blockers.append("Chỉ ghi danh trong lớp chờ khai giảng hoặc đang học mới được yêu cầu bảo lưu.")
    elif class_status == "ongoing" and completed_sessions > 2:
        blockers.append("Lớp đã hoàn thành từ 3 buổi, không còn đủ điều kiện gửi yêu cầu bảo lưu.")
    if has_effective:
        blockers.append("Bạn đã có yêu cầu bảo lưu đang chờ hoặc hồ sơ đang bảo lưu.")
    return blockers


def reject_pending_reservations(db: Session, enrollment_ids, actor, note: str) -> None:
    # An ended enrollment cannot later be reserved; close its pending review atomically.
    rows = db.scalars(select(CourseReservation).where(
        CourseReservation.original_enrollment_id.in_(enrollment_ids), CourseReservation.status == "pending",
    ).order_by(CourseReservation.id).with_for_update(of=CourseReservation).execution_options(populate_existing=True)).unique().all()
    for row in rows:
        row.status, row.reviewed_by, row.reviewed_at, row.review_note = "rejected", actor.id, datetime.now(timezone.utc), note
        db.add(RegistrationRequestHistory(request_id=row.request_id, actor_id=actor.id, action="reservation_rejected",
                                          from_status=row.request.status, to_status=row.request.status,
                                          related_class_id=row.original_class_id, note=note))
