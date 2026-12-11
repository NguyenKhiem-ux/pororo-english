from dataclasses import dataclass
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from sqlalchemy import DateTime, and_, func, or_, select
from sqlalchemy.orm import Session

from app.models.attendance import Attendance
from app.models.class_session import ClassSession
from app.models.enrollment import Enrollment
from app.models.english_class import EnglishClass
from app.models.user import User


LOCAL_TIMEZONE = ZoneInfo("Asia/Ho_Chi_Minh")


def session_start_utc(item: ClassSession) -> datetime:
    return datetime.combine(item.session_date, item.start_time, LOCAL_TIMEZONE).astimezone(timezone.utc)


def session_end_utc(item: ClassSession) -> datetime:
    return datetime.combine(item.session_date, item.end_time, LOCAL_TIMEZONE).astimezone(timezone.utc)


def session_time_expression(column):
    return func.timezone(str(LOCAL_TIMEZONE), ClassSession.session_date + column, type_=DateTime(timezone=True))


def confirmed_session_conditions(as_of: datetime):
    return (
        ClassSession.status == "completed", ClassSession.confirmed_at.is_not(None),
        session_time_expression(ClassSession.end_time) <= as_of,
    )


def enrollment_eligibility_conditions(class_id, started_at):
    return (
        Enrollment.class_id == class_id,
        Enrollment.enrolled_at <= started_at,
        or_(Enrollment.cancelled_at.is_(None), Enrollment.cancelled_at > started_at),
        User.role == "student",
    )


def eligible_enrollment_statement(item: ClassSession):
    return select(Enrollment).join(User, User.id == Enrollment.student_id).where(
        *enrollment_eligibility_conditions(item.class_id, session_start_utc(item)),
    )


def attendance_issue(db: Session, item: ClassSession) -> str | None:
    expected = {row.student_id for row in db.scalars(eligible_enrollment_statement(item)).unique()}
    marked = set(db.scalars(select(Attendance.student_id).where(Attendance.session_id == item.id)))
    if marked - expected:
        return "Điểm danh chứa học viên không thuộc lớp tại thời điểm buổi học"
    if expected - marked:
        return f"Còn {len(expected - marked)} học viên chưa được điểm danh"
    return None


@dataclass(frozen=True)
class SessionProgress:
    total_sessions: int | None
    completed_sessions: int
    scheduled_sessions: int
    cancelled_sessions: int
    unconfirmed_sessions: int
    remaining_to_complete: int | None
    available_to_schedule: int | None


def session_progress(db: Session, item: EnglishClass) -> SessionProgress:
    return session_progresses(db, [item])[item.id]


def session_progresses(db: Session, items: list[EnglishClass]) -> dict:
    counts = {item.id: {"scheduled": 0, "completed": 0, "cancelled": 0, "confirmed": 0} for item in items}
    if not items:
        return {}
    for class_id, status, count, confirmed in db.execute(select(
        ClassSession.class_id, ClassSession.status, func.count(),
        func.count().filter(ClassSession.confirmed_at.is_not(None)),
    ).where(ClassSession.class_id.in_(counts)).group_by(ClassSession.class_id, ClassSession.status)):
        counts[class_id][status] = count
        if status == "completed":
            counts[class_id]["confirmed"] = confirmed
    result = {}
    for item in items:
        count = counts[item.id]
        target = item.total_sessions_snapshot if item.total_sessions_snapshot is not None else item.course.total_sessions
        reserved = count["scheduled"] + count["completed"]
        result[item.id] = SessionProgress(
            total_sessions=target, completed_sessions=count["confirmed"],
            scheduled_sessions=count["scheduled"], cancelled_sessions=count["cancelled"],
            unconfirmed_sessions=count["completed"] - count["confirmed"],
            remaining_to_complete=max(target - count["confirmed"], 0) if target is not None else None,
            available_to_schedule=max(target - reserved, 0) if target is not None else None,
        )
    return result


def check_session_quota(db: Session, item: EnglishClass, adding: int) -> SessionProgress:
    progress = session_progress(db, item)
    if item.total_sessions_snapshot is None:
        target = item.course.total_sessions
        if target is None:
            raise HTTPException(status_code=409, detail="Khóa học chưa cấu hình tổng số buổi; hãy cập nhật trước khi lập lịch")
        existing = progress.scheduled_sessions + progress.completed_sessions + progress.unconfirmed_sessions
        if existing > target:
            raise HTTPException(status_code=409, detail="Số buổi hiện có vượt chỉ tiêu khóa học; cần rà soát trước khi lập lịch")
        item.total_sessions_snapshot = target
        progress = session_progress(db, item)
    if adding > (progress.available_to_schedule or 0):
        raise HTTPException(status_code=409, detail=f"Lớp chỉ còn {progress.available_to_schedule} buổi có thể xếp")
    return progress


def require_consistent_attendance(db: Session, item: ClassSession) -> None:
    issue = attendance_issue(db, item)
    if issue:
        raise HTTPException(status_code=409, detail=issue)


def teaching_progress_query(class_ids: list, as_of: datetime):
    """Aggregate the existing completion rules without loading each session's roster."""
    started_at = session_time_expression(ClassSession.start_time)
    expected_missing = select(Enrollment.id).join(User, User.id == Enrollment.student_id).where(
        *enrollment_eligibility_conditions(ClassSession.class_id, started_at),
        ~select(Attendance.id).where(
            Attendance.session_id == ClassSession.id, Attendance.student_id == Enrollment.student_id,
        ).correlate(ClassSession, Enrollment).exists(),
    ).correlate(ClassSession).exists()
    unexpected = select(Attendance.id).where(
        Attendance.session_id == ClassSession.id,
        ~select(Enrollment.id).join(User, User.id == Enrollment.student_id).where(
            Enrollment.student_id == Attendance.student_id,
            *enrollment_eligibility_conditions(ClassSession.class_id, started_at),
        ).correlate(ClassSession, Attendance).exists(),
    ).correlate(ClassSession).exists()
    cancelled_attendance = select(Attendance.id).where(Attendance.session_id == ClassSession.id).correlate(ClassSession).exists()
    return select(
        ClassSession.class_id,
        func.count().filter(and_(*confirmed_session_conditions(as_of))).label("confirmed_sessions"),
        func.count().filter(ClassSession.status == "scheduled").label("scheduled_sessions"),
        func.count().filter(and_(ClassSession.status == "completed", ClassSession.confirmed_at.is_(None))).label("unconfirmed_sessions"),
        func.count().filter(and_(
            ClassSession.status == "completed", ClassSession.confirmed_at.is_not(None),
            session_time_expression(ClassSession.end_time) > as_of,
        )).label("invalid_confirmed_sessions"),
        func.count().filter(or_(
            and_(ClassSession.status == "cancelled", cancelled_attendance),
            and_(ClassSession.status == "completed", or_(expected_missing, unexpected)),
        )).label("attendance_conflict_sessions"),
    ).where(ClassSession.class_id.in_(class_ids)).group_by(ClassSession.class_id)


def teaching_completion(target: int | None, counts) -> dict:
    values = {name: int(counts.get(name, 0) or 0) for name in (
        "confirmed_sessions", "scheduled_sessions", "unconfirmed_sessions", "invalid_confirmed_sessions", "attendance_conflict_sessions",
    )}
    issues = []
    if target is None or target <= 0:
        issues.append("missing_session_target")
    elif values["confirmed_sessions"] != target:
        issues.append("session_count_mismatch")
    issues.extend(name for name in ("scheduled_sessions", "unconfirmed_sessions", "invalid_confirmed_sessions", "attendance_conflict_sessions") if values[name])
    return {"required_sessions": target, **values, "teaching_complete": not issues, "issues": issues}


def class_teaching_completion(db: Session, item: EnglishClass) -> dict:
    row = db.execute(teaching_progress_query([item.id], datetime.now(timezone.utc))).mappings().one_or_none()
    return teaching_completion(item.total_sessions_snapshot, row or {})


def require_teaching_complete(progress: dict) -> None:
    if progress["teaching_complete"]:
        return
    if progress["required_sessions"] is None:
        message = "Lớp chưa có tổng số buổi cố định; cần cấu hình trước"
    elif progress["scheduled_sessions"]:
        message = f"Còn {progress['scheduled_sessions']} buổi đã xếp lịch chưa xử lý"
    elif progress["unconfirmed_sessions"]:
        message = f"Còn {progress['unconfirmed_sessions']} buổi cũ chưa được xác nhận"
    elif progress["invalid_confirmed_sessions"]:
        message = "Có buổi đã xác nhận nhưng chưa qua giờ kết thúc; cần rà soát dữ liệu"
    elif progress["attendance_conflict_sessions"]:
        message = f"Có {progress['attendance_conflict_sessions']} buổi có dữ liệu điểm danh chưa nhất quán"
    elif progress["confirmed_sessions"] > progress["required_sessions"]:
        message = f"Đã xác nhận {progress['confirmed_sessions']}/{progress['required_sessions']} buổi; số buổi vượt chỉ tiêu, cần rà soát trước khi nhập điểm cuối kỳ hoặc hoàn thành lớp"
    else:
        message = f"Lớp mới hoàn thành {progress['confirmed_sessions']}/{progress['required_sessions']} buổi giảng dạy. Chưa đủ điều kiện nhập điểm cuối kỳ hoặc hoàn thành lớp."
    raise HTTPException(status_code=409, detail=message)
