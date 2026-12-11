"""Shared rules and building blocks for writes that create or change class sessions."""
from collections.abc import Iterator
from calendar import monthrange
from contextlib import contextmanager
from datetime import date, datetime, time, timedelta
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import or_, select, text
from sqlalchemy.orm import Session

from app.core.transactions import database_write
from app.models.attendance import Attendance
from app.models.class_session import ClassSession
from app.models.english_class import EnglishClass
from app.models.room import Room
from app.models.teacher_assignment import TeacherAssignment
from app.models.user import User
from app.schemas.scheduling import WeekSession
from app.schemas.class_session import SessionResponse
from app.services.session_lifecycle import LOCAL_TIMEZONE, session_end_utc, session_start_utc


SHIFT_TIMES = {
    "evening_1": (time(18, 0), time(19, 45)),
    "evening_2": (time(20, 0), time(21, 45)),
}
PATTERN_WEEKDAYS = {"246": {0, 2, 4}, "357": {1, 3, 5}}
PATTERN_LABELS = {"246": "thứ 2, 4, 6", "357": "thứ 3, 5, 7"}
SHIFT_LABELS = {"evening_1": "ca 1 (18:00–19:45)", "evening_2": "ca 2 (20:00–21:45)"}
WEEKDAY_LABELS = ("thứ 2", "thứ 3", "thứ 4", "thứ 5", "thứ 6", "thứ 7", "Chủ nhật")

SCHEDULE_LOCK_TIMEOUT = "5s"
SLOT_CONFLICT_MESSAGES = {
    "uq_class_sessions_live_room_slot": "Phòng học đã được lớp khác sử dụng vào ngày và ca này; hãy tải lại lịch và chọn phòng khác",
    "uq_class_sessions_live_teacher_slot": "Giáo viên đã có lớp khác vào ngày và ca này; hãy tải lại lịch và kiểm tra lại",
    "uq_class_sessions_live_class_slot": "Lớp đã có buổi học vào ngày và ca này; hãy tải lại lịch và kiểm tra lại",
}


class SlotRejected(HTTPException):
    """A 409 scheduling rejection that also carries a stable reason code for read APIs."""

    def __init__(self, reason_code: str, detail: str) -> None:
        super().__init__(status_code=409, detail=detail)
        self.reason_code = reason_code


def current_time() -> datetime:
    """Return the business clock; tests patch this function to control time."""
    return datetime.now(LOCAL_TIMEZONE)


def next_teaching_start(opened_at: datetime, study_pattern: str) -> date:
    """KG01–KG08: first class day in the following Monday–Sunday week, in Vietnam."""
    if opened_at.utcoffset() is None or study_pattern not in PATTERN_WEEKDAYS:
        raise ValueError("Cần thời điểm có múi giờ và lịch học 246 hoặc 357")
    opened_on = opened_at.astimezone(LOCAL_TIMEZONE).date()
    first_weekday = 0 if study_pattern == "246" else 1
    return opened_on + timedelta(days=7 - opened_on.weekday() + first_weekday)


def planned_teaching_end(start: date, duration_months: int, total_sessions: int | None) -> date:
    """Inclusive course duration, extended if three regular lessons/week need more time."""
    if duration_months <= 0 or (total_sessions is not None and total_sessions <= 0):
        raise ValueError("Thời lượng và chỉ tiêu phải dương")
    year, month = divmod(start.year * 12 + start.month - 1 + duration_months, 12)
    duration_end = date(year, month + 1, min(start.day, monthrange(year, month + 1)[1])) - timedelta(days=1)
    if total_sessions is None:
        return duration_end
    last_regular = start + timedelta(weeks=(total_sessions - 1) // 3, days=2 * ((total_sessions - 1) % 3))
    return max(duration_end, last_regular)


def require_schedulable_class(item: EnglishClass, session_date: date, prefix: str = "") -> None:
    if item.status == "completed":
        raise SlotRejected("CLASS_COMPLETED", prefix + "Lớp đã kết thúc")
    if item.status != "ongoing":
        raise SlotRejected("CLASS_NOT_STARTED", prefix + "Lớp chưa khai giảng; không được tạo lịch hoặc học bù mới")
    if item.start_date is None:
        raise SlotRejected("CLASS_DATES_MISSING", prefix + "Lớp chưa có ngày bắt đầu giảng dạy")
    if session_date < item.start_date:
        raise SlotRejected("BEFORE_TEACHING_START", prefix + f"Chỉ được lập lịch từ ngày bắt đầu giảng dạy {item.start_date:%d/%m/%Y}")


def slot_start(session_date: date, shift_code: str) -> datetime:
    return datetime.combine(session_date, SHIFT_TIMES[shift_code][0], LOCAL_TIMEZONE)


def slot_has_started(session_date: date, shift_code: str) -> bool:
    return current_time() >= slot_start(session_date, shift_code)


def require_slot_not_started(session_date: date, shift_code: str, prefix: str = "") -> None:
    if slot_has_started(session_date, shift_code):
        raise SlotRejected("SLOT_STARTED", f"{prefix}Không thể xếp lịch đã qua giờ bắt đầu")


def require_regular_slot(item: EnglishClass, session_date: date, shift_code: str, prefix: str = "") -> None:
    """Check the fixed timetable of a class; make-up sessions are exempt from this rule."""
    if item.start_date is None or item.end_date is None:
        raise SlotRejected("CLASS_DATES_MISSING", prefix + "Lớp chưa có đủ ngày bắt đầu và kết thúc")
    if session_date.weekday() not in PATTERN_WEEKDAYS[item.study_pattern]:
        raise SlotRejected("WRONG_WEEKDAY", (
            f"{prefix}Lớp {item.name} học {PATTERN_LABELS[item.study_pattern]}; "
            f"ngày {session_date:%d/%m/%Y} là {WEEKDAY_LABELS[session_date.weekday()]}"
        ))
    if shift_code != item.shift_code:
        raise SlotRejected("WRONG_SHIFT", f"{prefix}Lớp {item.name} học {SHIFT_LABELS[item.shift_code]}")
    if item.start_date is not None and item.end_date is not None and not item.start_date <= session_date <= item.end_date:
        raise SlotRejected("OUTSIDE_CLASS_DATES", f"{prefix}Ngày học nằm ngoài thời gian của lớp")


def check_slot(db: Session, candidate: WeekSession, class_item: EnglishClass, teacher_id: UUID, room: Room, position: int) -> None:
    existing = db.scalar(select(ClassSession).where(
        ClassSession.session_date == candidate.session_date,
        ClassSession.shift_code == candidate.shift_code,
        ClassSession.status != "cancelled",
        or_(ClassSession.class_id == class_item.id, ClassSession.teacher_id == teacher_id, ClassSession.room_id == room.id),
    ).limit(1))
    if existing is None:
        return
    slot = "ca 1" if candidate.shift_code == "evening_1" else "ca 2"
    if existing.class_id == class_item.id:
        reason_code, detail = "CLASS_BUSY", f"Lớp {class_item.name} đã có buổi học"
    elif existing.teacher_id == teacher_id:
        reason_code, detail = "TEACHER_BUSY", f"Giáo viên đã dạy lớp {existing.class_name}"
    else:
        reason_code, detail = "ROOM_OCCUPIED", f"Phòng {room.name} đã được lớp {existing.class_name} sử dụng"
    raise SlotRejected(reason_code, f"Buổi {position}: {detail} ngày {candidate.session_date:%d/%m/%Y}, {slot}")


def check_class_slot(
    item: EnglishClass, assignment: TeacherAssignment | None, session_date: date, shift_code: str,
    prefix: str, *, regular: bool, allow_past: bool = False,
) -> None:
    require_schedulable_class(item, session_date, prefix)
    if regular:
        require_regular_slot(item, session_date, shift_code, prefix)
    if not allow_past:
        require_slot_not_started(session_date, shift_code, prefix)
    if (assignment is None or assignment.status != "active" or assignment.cancelled_at is not None
        or assignment.class_id != item.id or assignment.study_pattern != item.study_pattern
        or assignment.shift_code != item.shift_code
        or assignment.teacher.role != "teacher" or assignment.teacher.status != "active"):
        raise SlotRejected("TEACHER_UNAVAILABLE", prefix + "Lớp chưa có giáo viên đang hoạt động")


def check_candidate(
    db: Session, candidate: WeekSession, item: EnglishClass, assignment: TeacherAssignment | None,
    room: Room | None, position: int, *, regular: bool = True, allow_past: bool = False,
) -> None:
    """Apply every placement rule. Only the demo seed may set allow_past, to record confirmed lessons."""
    prefix = f"Buổi {position}: "
    check_class_slot(item, assignment, candidate.session_date, candidate.shift_code, prefix, regular=regular, allow_past=allow_past)
    if room is None or room.deleted_at is not None or room.status != "active":
        raise SlotRejected("ROOM_UNAVAILABLE", prefix + "Phòng không hoạt động hoặc không tồn tại")
    if room.capacity < item.max_students:
        raise SlotRejected("ROOM_TOO_SMALL", prefix + f"Phòng {room.name} không đủ {item.max_students} chỗ")
    check_slot(db, candidate, item, assignment.teacher_id, room, position)


def new_scheduled_session(
    item: EnglishClass, assignment: TeacherAssignment, room: Room, session_date: date, shift_code: str,
    *, room_allocation_id: UUID | None = None, makeup_for_session_id: UUID | None = None,
) -> ClassSession:
    start_time, end_time = SHIFT_TIMES[shift_code]
    return ClassSession(
        class_id=item.id, teacher_assignment_id=assignment.id, room_allocation_id=room_allocation_id,
        makeup_for_session_id=makeup_for_session_id, teacher_id=assignment.teacher_id, room_id=room.id,
        session_date=session_date, shift_code=shift_code, start_time=start_time, end_time=end_time, status="scheduled",
    )


def room_change_issue(session: ClassSession, actor_role: str, has_attendance: bool) -> SlotRejected | None:
    if actor_role not in ("admin", "consultant"):
        return SlotRejected("NOT_ALLOWED", "Chỉ Admin hoặc Tư vấn viên được đổi phòng")
    if session.confirmed_at is not None:
        return SlotRejected("SESSION_CONFIRMED", "Buổi đã xác nhận giảng dạy, không được đổi phòng")
    if session.status != "scheduled":
        return SlotRejected("SESSION_NOT_SCHEDULED", "Chỉ buổi đang lên lịch mới được đổi phòng")
    if actor_role != "admin" and slot_has_started(session.session_date, session.shift_code):
        return SlotRejected("SLOT_STARTED", "Đã qua giờ bắt đầu; cần Admin xử lý ngoại lệ")
    if has_attendance:
        return SlotRejected("SESSION_HAS_ATTENDANCE", "Buổi đã có điểm danh nên không được đổi phòng")
    return None


def require_room_change_allowed(db: Session, session: ClassSession, actor_role: str) -> None:
    issue = room_change_issue(session, actor_role, bool(db.scalar(
        select(Attendance.id).where(Attendance.session_id == session.id).limit(1)
    )))
    if issue:
        raise issue


def cancellation_issue(session: ClassSession, actor_role: str, has_attendance: bool, at: datetime) -> str | None:
    """Eligibility only; after start the write also requires an explicit not-held attestation."""
    if actor_role not in ("admin", "consultant"):
        return "Chỉ Admin hoặc Tư vấn viên được hủy buổi"
    if session.english_class.status not in ("pending", "ongoing"):
        return "Chỉ được hủy buổi của lớp Chờ mở hoặc Đang học"
    if session.confirmed_at is not None:
        return "Buổi đã xác nhận giảng dạy, không được hủy"
    if session.status == "cancelled":
        return "Buổi học đã được hủy"
    if session.status not in ("scheduled", "completed"):
        return "Trạng thái buổi học không hợp lệ"
    if has_attendance:
        return "Buổi đã có dữ liệu điểm danh, không được hủy theo quy trình này"
    if at >= session_end_utc(session) and actor_role != "admin":
        return "Đã đến giờ kết thúc; chỉ Admin được hủy ngoại lệ"
    return None


def session_responses(db: Session, sessions: list[ClassSession], actor_role: str) -> list[SessionResponse]:
    """Batch read capabilities share the write rules; they never replace validation under lock."""
    if not sessions:
        return []
    ids = [row.id for row in sessions]
    marked = set(db.scalars(select(Attendance.session_id).where(Attendance.session_id.in_(ids)).distinct()))
    children = {row.makeup_for_session_id: row for row in db.execute(select(
        ClassSession.makeup_for_session_id, ClassSession.id, ClassSession.session_date,
    ).where(ClassSession.makeup_for_session_id.in_(ids)))}
    at = current_time()
    result = []
    for row in sessions:
        cancel_issue = cancellation_issue(row, actor_role, row.id in marked, at)
        room_issue = room_change_issue(row, actor_role, row.id in marked)
        child = children.get(row.id)
        result.append(SessionResponse.model_validate(row).model_copy(update={
            "class_status": row.english_class.status,
            "cancellation_allowed": cancel_issue is None,
            "cancellation_requires_confirmation": at >= session_start_utc(row),
            "cancellation_block_reason": cancel_issue,
            "room_change_allowed": room_issue is None,
            "room_change_block_reason": room_issue.detail if room_issue else None,
            "replacement_session_id": child.id if child else None,
            "replacement_session_date": child.session_date if child else None,
        }))
    return result


def require_teacher_schedule_free(
    db: Session, teacher_id: UUID, item: EnglishClass, start_date: date | None, end_date: date | None,
) -> None:
    """Apply D-04; the caller must hold the teacher row lock so concurrent writers are serialized."""
    others = db.execute(select(EnglishClass.name, EnglishClass.start_date, EnglishClass.end_date).join(
        TeacherAssignment, TeacherAssignment.class_id == EnglishClass.id,
    ).where(
        TeacherAssignment.teacher_id == teacher_id, TeacherAssignment.status == "active",
        EnglishClass.id != item.id, EnglishClass.status.in_(("pending", "ongoing")),
        EnglishClass.study_pattern == item.study_pattern, EnglishClass.shift_code == item.shift_code,
    ).order_by(EnglishClass.name)).all()
    for other in others:
        if None in (start_date, end_date, other.start_date, other.end_date):
            raise HTTPException(status_code=409, detail=(
                f"Giáo viên đang phụ trách lớp {other.name} cùng lịch và ca. "
                "Hãy nhập đủ ngày bắt đầu và kết thúc cho cả hai lớp"
            ))
        if start_date <= other.end_date and other.start_date <= end_date:
            raise HTTPException(status_code=409, detail=(
                f"Giáo viên đang phụ trách lớp {other.name} cùng lịch và ca trong khoảng thời gian giao nhau"
            ))


def apply_schedule_lock_timeout(db: Session) -> None:
    """Limit lock waits for the current PostgreSQL transaction only."""
    if db.get_bind().dialect.name == "postgresql":
        db.execute(text(f"SET LOCAL lock_timeout = '{SCHEDULE_LOCK_TIMEOUT}'"))


@contextmanager
def schedule_write(db: Session, conflict_message: str) -> Iterator[None]:
    """Run a class-session write with a bounded lock wait and clear slot conflicts."""
    with database_write(db, conflict_message, SLOT_CONFLICT_MESSAGES):
        apply_schedule_lock_timeout(db)
        yield


def lock_room(db: Session, room_id: UUID) -> Room | None:
    """Lock a room and return the values committed when the lock was acquired."""
    return db.scalar(
        select(Room).where(Room.id == room_id)
        .with_for_update().execution_options(populate_existing=True)
    )


def lock_teacher(db: Session, teacher_id: UUID) -> User | None:
    """Lock a teacher and return the values committed when the lock was acquired."""
    return db.scalar(
        select(User).where(User.id == teacher_id)
        .with_for_update().execution_options(populate_existing=True)
    )
