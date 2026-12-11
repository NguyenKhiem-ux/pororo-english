from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import Numeric, and_, case, cast, func, or_, select
from sqlalchemy.orm import Session
from sqlalchemy.sql.selectable import CTE

from app.models.attendance import Attendance
from app.models.class_session import ClassSession
from app.models.course import Course
from app.models.enrollment import Enrollment
from app.models.english_class import EnglishClass
from app.models.room import Room
from app.models.teacher_assignment import TeacherAssignment
from app.models.user import User
from app.services.session_lifecycle import confirmed_session_conditions, enrollment_eligibility_conditions, session_time_expression


@dataclass(frozen=True)
class StatisticsScope:
    sessions: CTE
    observations: CTE
    students: CTE
    classes: CTE


def _session_time(column):
    return session_time_expression(column)


def _confirmed_conditions(as_of: datetime):
    return confirmed_session_conditions(as_of)


def _invalid_enrollment():
    return or_(
        Enrollment.enrolled_at.is_(None), Enrollment.status.is_(None),
        Enrollment.status.not_in(("active", "cancelled")), User.role != "student",
        and_(Enrollment.status == "active", Enrollment.cancelled_at.is_not(None)),
        and_(Enrollment.status == "cancelled", Enrollment.cancelled_at.is_(None)),
        and_(Enrollment.cancelled_at.is_not(None), Enrollment.enrolled_at.is_not(None),
             Enrollment.cancelled_at < Enrollment.enrolled_at),
    )


def _rate(row):
    return case((and_(
        row.invalid_history.is_(False), row.unlinked_attendance == 0,
        row.total_required > 0, row.missing == 0,
    ), cast(row.present, Numeric) * 100 / func.nullif(row.total_required, 0)), else_=None)


def statistics_scope(class_ids: list[UUID], as_of: datetime, *, student_id: UUID | None = None) -> StatisticsScope:
    enrollment_conditions = [Enrollment.class_id.in_(class_ids)]
    if student_id is not None:
        enrollment_conditions.append(Enrollment.student_id == student_id)
    sessions = select(
        ClassSession.id.label("session_id"), ClassSession.class_id, ClassSession.session_date,
        ClassSession.shift_code, ClassSession.start_time, ClassSession.end_time,
        ClassSession.room_id, ClassSession.makeup_for_session_id,
        _session_time(ClassSession.start_time).label("started_at"),
    ).where(ClassSession.class_id.in_(class_ids), *_confirmed_conditions(as_of)).cte("confirmed_sessions")

    partition = (Enrollment.class_id, Enrollment.student_id)
    ranked = select(
        Enrollment.class_id, Enrollment.student_id, Enrollment.id.label("enrollment_id"),
        Enrollment.status.label("enrollment_status"), Enrollment.enrolled_at, Enrollment.cancelled_at,
        Enrollment.dropped_out_at, Enrollment.dropped_out_by, Enrollment.dropped_out_at.is_not(None).label("is_dropped_out"),
        User.full_name.label("student_name"), User.email.label("student_email"),
        func.count().over(partition_by=partition).label("enrollment_count"),
        func.coalesce(func.bool_or(_invalid_enrollment()).over(partition_by=partition), True).label("invalid_history"),
        func.row_number().over(partition_by=partition, order_by=(
            case((Enrollment.status == "active", 0), else_=1),
            Enrollment.enrolled_at.desc().nulls_last(), Enrollment.id.desc(),
        )).label("position"),
    ).join(User, User.id == Enrollment.student_id).where(*enrollment_conditions).cte("ranked_enrollments")
    roster = select(*(column for column in ranked.c if column.key != "position")).where(ranked.c.position == 1).cte("historical_roster")

    # DISTINCT counts an obligation once even when several enrollment intervals cover it.
    pairs = select(sessions.c.class_id, Enrollment.student_id, sessions.c.session_id).select_from(Enrollment).join(
        User, User.id == Enrollment.student_id,
    ).join(sessions, and_(*enrollment_eligibility_conditions(sessions.c.class_id, sessions.c.started_at))).where(
        *enrollment_conditions, ~_invalid_enrollment(),
    ).distinct().cte("eligible_student_sessions")
    observations = select(
        pairs.c.class_id, pairs.c.student_id, pairs.c.session_id,
        Attendance.status.label("attendance_status"), Attendance.note,
    ).select_from(pairs).outerjoin(Attendance, and_(
        Attendance.session_id == pairs.c.session_id, Attendance.student_id == pairs.c.student_id,
    )).cte("eligible_attendance")
    counts = select(
        observations.c.class_id, observations.c.student_id, func.count().label("total_required"),
        *(func.count().filter(observations.c.attendance_status == status).label(status)
          for status in ("present", "excused", "absent")),
    ).group_by(observations.c.class_id, observations.c.student_id).cte("student_attendance_counts")

    unexpected = select(
        sessions.c.class_id, Attendance.student_id, func.count().label("unexpected_attendance"),
        func.count().filter(roster.c.student_id.is_(None)).label("unlinked_attendance"),
    ).select_from(
        Attendance,
    ).join(sessions, sessions.c.session_id == Attendance.session_id).outerjoin(pairs, and_(
        pairs.c.session_id == Attendance.session_id, pairs.c.student_id == Attendance.student_id,
    )).outerjoin(roster, and_(
        roster.c.class_id == sessions.c.class_id, roster.c.student_id == Attendance.student_id,
    )).where(pairs.c.session_id.is_(None)).group_by(sessions.c.class_id, Attendance.student_id)
    if student_id is not None:
        unexpected = unexpected.where(Attendance.student_id == student_id)
    unexpected = unexpected.cte("unexpected_attendance")

    known_total = func.coalesce(counts.c.total_required, 0)
    present, excused, absent = (func.coalesce(counts.c[status], 0) for status in ("present", "excused", "absent"))
    student_raw = select(
        *roster.c, known_total.label("total_required"), present.label("present"), excused.label("excused"), absent.label("absent"),
        (known_total - present - excused - absent).label("missing"),
        func.coalesce(unexpected.c.unexpected_attendance, 0).label("unexpected_attendance"),
        func.coalesce(unexpected.c.unlinked_attendance, 0).label("unlinked_attendance"),
    ).select_from(roster).outerjoin(counts, and_(
        counts.c.class_id == roster.c.class_id, counts.c.student_id == roster.c.student_id,
    )).outerjoin(unexpected, and_(
        unexpected.c.class_id == roster.c.class_id, unexpected.c.student_id == roster.c.student_id,
    )).cte("student_statistics_raw")
    students = select(*student_raw.c, _rate(student_raw.c).label("attendance_rate")).cte("student_statistics")

    class_counts = select(
        students.c.class_id, func.count().label("historical_students"),
        func.count().filter(students.c.enrollment_status == "active").label("current_enrollments"),
        *(func.sum(students.c[name]).label(name) for name in ("total_required", "present", "excused", "absent", "missing")),
        func.bool_or(students.c.invalid_history).label("invalid_history"),
        func.count().filter(and_(
            students.c.attendance_rate.is_not(None), students.c.present * 100 < students.c.total_required * 70,
        )).label("students_below_70"),
    ).group_by(students.c.class_id).cte("class_attendance_counts")
    session_counts = select(sessions.c.class_id, func.count().label("confirmed_sessions")).group_by(sessions.c.class_id).cte("confirmed_session_counts")
    unexpected_counts = select(
        unexpected.c.class_id, func.sum(unexpected.c.unexpected_attendance).label("unexpected_attendance"),
        func.sum(unexpected.c.unlinked_attendance).label("unlinked_attendance"),
    ).group_by(unexpected.c.class_id).cte("class_unexpected_counts")
    class_raw = select(
        EnglishClass.id.label("class_id"),
        *(func.coalesce(class_counts.c[name], 0).label(name) for name in (
            "historical_students", "current_enrollments", "total_required", "present", "excused", "absent", "missing", "students_below_70",
        )),
        func.coalesce(class_counts.c.invalid_history, False).label("invalid_history"),
        func.coalesce(session_counts.c.confirmed_sessions, 0).label("confirmed_sessions"),
        func.coalesce(unexpected_counts.c.unexpected_attendance, 0).label("unexpected_attendance"),
        func.coalesce(unexpected_counts.c.unlinked_attendance, 0).label("unlinked_attendance"),
    ).select_from(EnglishClass).outerjoin(class_counts, class_counts.c.class_id == EnglishClass.id).outerjoin(
        session_counts, session_counts.c.class_id == EnglishClass.id,
    ).outerjoin(unexpected_counts, unexpected_counts.c.class_id == EnglishClass.id).where(EnglishClass.id.in_(class_ids)).cte("class_statistics_raw")
    classes = select(*class_raw.c, _rate(class_raw.c).label("attendance_rate")).cte("class_statistics")
    return StatisticsScope(sessions, observations, students, classes)


def class_metadata(as_of: datetime):
    active_teacher = select(TeacherAssignment.teacher_id).join(User, User.id == TeacherAssignment.teacher_id).where(
        TeacherAssignment.class_id == EnglishClass.id, TeacherAssignment.status == "active",
        TeacherAssignment.cancelled_at.is_(None), TeacherAssignment.study_pattern == EnglishClass.study_pattern,
        TeacherAssignment.shift_code == EnglishClass.shift_code, User.role == "teacher",
        or_(EnglishClass.status == "completed", User.status == "active"),
    ).order_by(TeacherAssignment.created_at.desc(), TeacherAssignment.id).limit(1).correlate(EnglishClass).scalar_subquery()
    historical_teacher = select(ClassSession.teacher_id).join(User, User.id == ClassSession.teacher_id).where(
        ClassSession.class_id == EnglishClass.id, User.role == "teacher", *_confirmed_conditions(as_of),
    ).order_by(ClassSession.session_date.desc(), ClassSession.start_time.desc(), ClassSession.id.desc()).limit(1).correlate(EnglishClass).scalar_subquery()
    candidates = select(
        EnglishClass.id.label("class_id"), EnglishClass.name.label("class_name"), EnglishClass.status.label("class_status"),
        Course.id.label("course_id"), Course.name.label("course_name"),
        active_teacher.label("current_teacher"),
        case((EnglishClass.status == "completed", historical_teacher), else_=None).label("historical_teacher"),
    ).join(Course, Course.id == EnglishClass.course_id).cte("class_teacher_candidates")
    teacher = User.__table__.alias("responsible_teacher")
    teacher_id = func.coalesce(candidates.c.current_teacher, candidates.c.historical_teacher)
    return select(
        candidates.c.class_id, candidates.c.class_name, candidates.c.class_status, candidates.c.course_id, candidates.c.course_name,
        teacher_id.label("teacher_id"), teacher.c.full_name.label("teacher_name"),
        case((candidates.c.current_teacher.is_not(None), "current_assignment"),
             (candidates.c.historical_teacher.is_not(None), "last_confirmed_session"), else_=None).label("teacher_source"),
    ).select_from(candidates).outerjoin(teacher, teacher.c.id == teacher_id).cte("class_metadata")


def _attendance(row):
    unknown = bool(row["invalid_history"] or row["unlinked_attendance"])
    issues = []
    if row["invalid_history"]:
        issues.append("invalid_enrollment_history")
    if row["unlinked_attendance"]:
        issues.append("missing_enrollment_history")
    if row["missing"]:
        issues.append("missing_attendance")
    rate = row["attendance_rate"]
    warning = "not_evaluated" if rate is None else (
        "good" if row["present"] * 100 >= row["total_required"] * 90 else
        "attention" if row["present"] * 100 >= row["total_required"] * 70 else "warning"
    )
    return {
        **{name: None if unknown else int(row[name]) for name in ("total_required", "present", "excused", "absent", "missing")},
        "excluded_attendance": int(row["unexpected_attendance"]), "unlinked_attendance": int(row["unlinked_attendance"]),
        "enrollment_scope_known": not unknown,
        "attendance_rate": float(rate) if rate is not None else None, "warning_level": warning,
        "data_status": "incomplete" if issues else "no_data" if not row["total_required"] else "complete", "data_issues": issues,
    }


def _class_data(metadata, row):
    return {**metadata, **{name: int(row[name]) for name in ("current_enrollments", "historical_students", "confirmed_sessions")}, "attendance": _attendance(row)}


def _student_data(row):
    fields = ("student_id", "student_name", "student_email", "enrollment_id", "enrollment_status", "enrolled_at", "cancelled_at", "enrollment_count", "is_dropped_out", "dropped_out_at", "dropped_out_by")
    return {
        **{name: row[name] for name in fields},
        "enrollment_status": row["enrollment_status"] if row["enrollment_status"] in ("active", "cancelled") else None,
        "attendance": _attendance(row),
    }


def student_class_attendance(db: Session, class_ids: list[UUID], student_id: UUID, as_of: datetime):
    scope = statistics_scope(class_ids, as_of, student_id=student_id)
    rows = db.execute(select(scope.students, scope.classes.c.confirmed_sessions).join_from(
        scope.students, scope.classes, scope.students.c.class_id == scope.classes.c.class_id,
    )).mappings()
    classes = {}
    for row in rows:
        student = _student_data(row)
        classes[row["class_id"]] = {
            "enrollment_status": student["enrollment_status"],
            "is_dropped_out": student["is_dropped_out"], "dropped_out_at": student["dropped_out_at"], "dropped_out_by": student["dropped_out_by"],
            "confirmed_sessions": int(row["confirmed_sessions"]),
            "attendance": student["attendance"],
        }
    return classes


def search_pattern(q: str):
    escaped = q.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def list_class_statistics(db: Session, q: str, teacher_id: UUID | None, status: str | None, limit: int, offset: int):
    as_of = datetime.now(timezone.utc)
    metadata = class_metadata(as_of)
    conditions = []
    if q.strip():
        conditions.append(metadata.c.class_name.ilike(search_pattern(q), escape="\\"))
    if teacher_id is not None:
        conditions.append(metadata.c.teacher_id == teacher_id)
    if status is not None:
        conditions.append(metadata.c.class_status == status)
    total = db.scalar(select(func.count()).select_from(metadata).where(*conditions)) or 0
    rows = db.execute(select(metadata).where(*conditions).order_by(metadata.c.class_name, metadata.c.class_id).limit(limit).offset(offset)).mappings().all()
    if not rows:
        return {"as_of": as_of, "items": [], "total": total}
    scope = statistics_scope([row["class_id"] for row in rows], as_of)
    counts = {row["class_id"]: row for row in db.execute(select(scope.classes)).mappings()}
    return {"as_of": as_of, "items": [_class_data(row, counts[row["class_id"]]) for row in rows if row["class_id"] in counts], "total": total}


def _load_class(db: Session, class_id: UUID, as_of: datetime):
    metadata = class_metadata(as_of)
    item = db.execute(select(metadata).where(metadata.c.class_id == class_id)).mappings().one_or_none()
    if item is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy lớp học")
    scope = statistics_scope([class_id], as_of)
    counts = db.execute(select(scope.classes)).mappings().one_or_none()
    if counts is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy lớp học")
    return _class_data(item, counts), int(counts["students_below_70"]), scope


def class_student_statistics(
    db: Session, class_id: UUID, q: str, limit: int, offset: int, *,
    level: str | None = None, names_only: bool = False,
):
    as_of = datetime.now(timezone.utc)
    class_summary, below_70, scope = _load_class(db, class_id, as_of)
    conditions = []
    if q.strip():
        pattern = search_pattern(q)
        name_matches = scope.students.c.student_name.ilike(pattern, escape="\\")
        conditions.append(name_matches if names_only else or_(name_matches, scope.students.c.student_email.ilike(pattern, escape="\\")))
    if level is not None:
        student = scope.students.c
        rate_known = student.attendance_rate.is_not(None)
        present_percent = student.present * 100
        conditions.append({
            "good": and_(rate_known, present_percent >= student.total_required * 90),
            "attention": and_(rate_known, present_percent >= student.total_required * 70, present_percent < student.total_required * 90),
            "warning": and_(rate_known, present_percent < student.total_required * 70),
            "not_evaluated": student.attendance_rate.is_(None),
        }[level])
    total = db.scalar(select(func.count()).select_from(scope.students).where(*conditions)) or 0
    rows = db.execute(select(scope.students).where(*conditions).order_by(
        scope.students.c.attendance_rate.asc().nulls_last(), scope.students.c.student_name, scope.students.c.student_id,
    ).limit(limit).offset(offset)).mappings().all()
    return {"as_of": as_of, "class_summary": class_summary, "students_below_70": below_70, "items": [_student_data(row) for row in rows], "total": total}


def student_attendance_history(
    db: Session, class_id: UUID, student_id: UUID, limit: int, offset: int, *,
    status: str | None = None, oldest_first: bool = False,
):
    as_of = datetime.now(timezone.utc)
    class_summary, _, scope = _load_class(db, class_id, as_of)
    row = db.execute(select(scope.students).where(scope.students.c.student_id == student_id)).mappings().one_or_none()
    if row is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy học viên có ghi danh trong lớp này")
    student = _student_data(row)
    return {
        "as_of": as_of, "class_summary": class_summary, "student": student,
        "history_scope_complete": student["attendance"]["enrollment_scope_known"],
        **_attendance_history_page(db, scope, student_id, limit, offset, status=status, oldest_first=oldest_first),
    }


def personal_attendance_classes(db: Session, student_id: UUID):
    columns = (
        EnglishClass.id.label("class_id"), EnglishClass.name.label("class_name"), Course.name.label("course_name"),
        EnglishClass.status.label("class_status"), EnglishClass.start_date,
    )
    return db.execute(select(
        *columns, func.bool_or(Enrollment.status == "active").label("has_active_enrollment"),
    ).select_from(Enrollment).join(
        EnglishClass, EnglishClass.id == Enrollment.class_id,
    ).join(Course, Course.id == EnglishClass.course_id).where(
        Enrollment.student_id == student_id,
    ).group_by(*columns).order_by(EnglishClass.name, EnglishClass.id)).mappings().all()


def personal_attendance_history(
    db: Session, class_id: UUID, student_id: UUID, limit: int, offset: int, *, status: str | None = None,
):
    name = db.scalar(select(EnglishClass.name).select_from(Enrollment).join(
        EnglishClass, EnglishClass.id == Enrollment.class_id,
    ).where(Enrollment.class_id == class_id, Enrollment.student_id == student_id).limit(1))
    if name is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy lớp trong lịch sử ghi danh của bạn")
    scope = statistics_scope([class_id], datetime.now(timezone.utc), student_id=student_id)
    page = _attendance_history_page(db, scope, student_id, limit, offset, status=status)
    return {
        "total": page["total"],
        "items": [{**item, "class_id": class_id, "class_name": name} for item in page["items"]],
    }


def _attendance_history_page(
    db: Session, scope: StatisticsScope, student_id: UUID, limit: int, offset: int, *,
    status: str | None = None, oldest_first: bool = False,
):
    observations, sessions = scope.observations.c, scope.sessions.c
    marked = ("present", "excused", "absent")
    history_status = case((observations.attendance_status.in_(marked), observations.attendance_status), else_="missing")
    condition = observations.student_id == student_id
    status_counts = dict.fromkeys((*marked, "missing"), 0)
    status_counts.update(db.execute(select(history_status, func.count()).where(condition).group_by(history_status)).all())
    ordering = (sessions.session_date, sessions.start_time, sessions.session_id)
    query = select(
        observations.session_id, observations.note, history_status.label("attendance_status"),
        sessions.session_date, sessions.shift_code, sessions.start_time, sessions.end_time,
        sessions.makeup_for_session_id, Room.name.label("room_name"),
    ).select_from(scope.observations).join(
        scope.sessions, sessions.session_id == observations.session_id,
    ).outerjoin(Room, Room.id == sessions.room_id).where(condition)
    if status is not None:
        query = query.where(history_status == status)
    rows = db.execute(query.order_by(
        *[column.asc() if oldest_first else column.desc() for column in ordering],
    ).limit(limit).offset(offset)).mappings().all()
    return {
        "status_counts": status_counts, "total": status_counts[status] if status is not None else sum(status_counts.values()),
        "items": [{
            "session_id": item["session_id"], "session_date": item["session_date"], "shift_code": item["shift_code"],
            "start_time": item["start_time"], "end_time": item["end_time"], "room_name": item["room_name"],
            "session_type": "makeup" if item["makeup_for_session_id"] else "regular",
            "attendance_status": item["attendance_status"],
            "note": item["note"],
        } for item in rows],
    }
