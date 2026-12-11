"""Seed persistent Pororo demo data. Default: read-only preview.

Run from backend/: python -m scripts.seed_demo [--dry-run | --apply | --validate]
Set DEMO_SEED_ENV=local/development/test and DEMO_SEED_PASSWORD before apply/validate.
Every mode requires DEMO_SEED_DATABASE_URL to name a separate local database and never falls back to the
application database; --apply additionally requires a database ending in _demo or _test.
"""

import argparse
import uuid
import os
from datetime import datetime, time, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from fastapi import HTTPException
from sqlalchemy import create_engine, func, inspect, or_, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.class_sessions import confirm_session
from app.api.classes import check_class_start
from app.core.security import hash_password, verify_password
from app.database import PRIMARY_DATABASE_URL
from app.db_base import Base
from app.models.course_reservation import CourseReservation
from app.models.attendance import Attendance, AttendanceChange
from app.models.class_session import ClassSession
from app.models.class_session_room_change import ClassSessionRoomChange
from app.models.course import Course
from app.models.enrollment import Enrollment
from app.models.english_class import EnglishClass, ClassCodeCounter
from app.models.learning_result import LearningResult
from app.models.registration_request import RegistrationRequest, RegistrationRequestHistory
from app.models.room import Room
from app.models.room_allocation import RoomAllocation
from app.models.teacher_assignment import TeacherAssignment
from app.models.user import User
from app.schemas.scheduling import WeekSession
from app.services.scheduling_rules import (
    PATTERN_WEEKDAYS, SHIFT_TIMES, check_candidate, new_scheduled_session,
    next_teaching_start, planned_teaching_end, require_teacher_schedule_free, slot_start,
)
from app.services.session_lifecycle import LOCAL_TIMEZONE, attendance_issue, check_session_quota, session_end_utc, session_start_utc, session_progress, eligible_enrollment_statement, class_teaching_completion
from app.services.learning_result_statistics import class_completion_check
from app.api.registration_common import registration_block_reason


ROOT = Path(__file__).resolve().parents[1]
TAG = "pororo-demo-seed-v3"
DOMAIN = "pororo.demo"
LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1"}
WRITABLE_DATABASE_SUFFIXES = ("_demo", "_test")
REDIRECTING_URL_OPTIONS = {"host", "hostaddr", "port", "dbname", "service", "servicefile"}
USERS = {
    "admin": ("Quản trị viên", "admin", "admin"),
    "consultant1": ("Trần Ngọc Mai", "consultant", "consultant01"),
    "consultant2": ("Phạm Thảo Linh", "consultant", "consultant02"),
    "teacher1": ("Nguyễn Hoàng Anh", "teacher", "teacher01"),
    "teacher2": ("Lê Thu Hà", "teacher", "teacher02"),
    "teacher3": ("Trần Minh Đức", "teacher", "teacher03"),
    "teacher4": ("Phạm Khánh Linh", "teacher", "teacher04"),
}
STUDENT_NAMES = (
    "Nguyễn Đức Anh", "Trần Gia Hân", "Lê Minh Khang", "Phạm Ngọc Anh", "Đỗ Phương Thảo",
    "Bùi Tuấn Kiệt", "Hoàng Minh Châu", "Nguyễn Bảo Ngọc", "Trần Quốc Huy", "Vũ Hải Yến",
    "Đặng Quang Minh", "Phan Khánh Vy", "Đoàn Anh Tuấn", "Lý Mai Chi", "Hồ Nhật Nam",
    "Ngô Bảo Trâm", "Mai Thanh Tùng", "Đinh Hà My", "Cao Minh Nhật", "Tạ Phương Nhi",
    "Lý Hải Đăng", "Phùng Lan Anh", "Võ Gia Bảo", "Đào Thanh Vân", "Trương Đức Long",
    "Lâm Khánh Ngân", "Huỳnh Quốc Bảo", "Ninh Quỳnh Trang", "Dương Minh Tú", "Phùng Hải An",
    "Nguyễn Thanh Hà", "Trần Hoài Nam", "Lê Khánh Ngọc", "Phạm Tuấn Minh", "Đỗ Thu Uyên",
    "Bùi Hải Phong", "Hoàng Ngọc Diệp", "Vũ Đình Hưng", "Đặng Bảo Châu", "Phan Minh Tâm",
)
USERS.update({f"student{i}": (name, "student", f"student{i:02d}") for i, name in enumerate(STUDENT_NAMES, 1)})
# name, code, description, months, tuition, sessions, passing score, min, max
COURSES = {
    "a1": ("Tiếng Anh giao tiếp cơ bản A1", "A1", "Xây dựng nền tảng nghe nói, phát âm và giao tiếp hằng ngày.", 2, Decimal("2800000"), 18, Decimal("6"), 4, 12),
    "a2": ("Tiếng Anh giao tiếp A2", "A2", "Phát triển phản xạ giao tiếp và sử dụng tiếng Anh trong học tập, công việc.", 3, Decimal("3800000"), 24, Decimal("6.5"), 4, 12),
    "b1": ("Tiếng Anh giao tiếp trung cấp B1", "B1", "Luyện thảo luận, thuyết trình và diễn đạt quan điểm bằng tiếng Anh.", 3, Decimal("4800000"), 24, Decimal("7"), 4, 12),
    "toeic": ("TOEIC 450–650", "TOEIC", "Củng cố từ vựng, ngữ pháp và kỹ năng làm bài nghe đọc TOEIC.", 2, Decimal("4200000"), 18, Decimal("6.5"), 4, 16),
    "ielts": ("IELTS Foundation", "IELTS", "Phát triển bốn kỹ năng và phương pháp học để chuẩn bị luyện thi IELTS.", 3, Decimal("6800000"), 24, Decimal("6.5"), 4, 12),
}
ROOMS = {"room1": ("P101", 12), "room2": ("P102", 16), "room3": ("P201", 20), "room4": ("P202", 24)}
# purpose, course, teacher, room for sessions, pattern, shift, state, start Monday offset
CLASSES = {
    "a": ("Bảo lưu: hai buổi", "a1", "teacher1", "room1", "246", "evening_1", "ongoing", -7),
    "b": ("Chờ đủ sĩ số", "a2", "teacher2", "room2", "246", "evening_2", "pending", None),
    "c": ("Bỏ học: ba buổi", "a2", "teacher2", "room2", "357", "evening_2", "ongoing", -7),
    "d": ("Chờ giáo viên", "b1", None, "room3", "246", "evening_2", "pending", None),
    "e": ("Đánh giá và kết thúc", "toeic", "teacher3", "room3", "357", "evening_1", "ongoing", -42),
    "f": ("Sẵn sàng khai giảng", "a1", "teacher1", "room1", "357", "evening_1", "pending", None),
    "g": ("Đã hủy, trở lại chờ", "b1", "teacher4", "room3", "246", "evening_2", "cancelled", None),
    "h": ("Đã hoàn thành", "ielts", "teacher4", "room4", "246", "evening_1", "completed", -84),
}
ENROLLMENTS = tuple((f"student{i}", key) for key, numbers in {
    "a": (4, *range(11, 18)), "b": (5, 6), "c": range(18, 24), "d": range(7, 11),
    "e": range(24, 28), "f": (1, 2, 3), "g": range(36, 40), "h": range(30, 34),
}.items() for i in numbers)
PENDING = (("student28", "e"), ("student29", "e"), ("student30", "f"), ("student34", "d"))
# None means derive the dated plan; tests can replace this with an invalid plan.
SESSIONS = None


class SeedError(Exception):
    pass


def require(condition: bool, message: str) -> None:
    if not condition:
        raise SeedError(message)


def address(key: str) -> str:
    return f"{USERS[key][2]}@{DOMAIN}"


def monday_today():
    today = datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).date()
    return today - timedelta(days=today.weekday())


def server_address(url) -> tuple[str, int]:
    host = (url.host or "").lower()
    return ("loopback" if host in LOCAL_HOSTS else host, url.port or 5432)


def require_write_target(url) -> None:
    """Allow --apply only on a verifiable demo or test database away from the application server."""
    require(url.port is not None and not REDIRECTING_URL_OPTIONS & {key.lower() for key in url.query},
            "--apply needs a target with an explicit port and no connection overrides.")
    require((url.database or "").lower().endswith(WRITABLE_DATABASE_SUFFIXES),
            "--apply only writes to a database whose name ends in _demo or _test.")
    # Compare with the fixed primary server, not the application URL: when the backend itself runs on
    # the demo database (PORORO_DATABASE_URL), seeding that verified demo database stays allowed.
    require(server_address(url) != server_address(PRIMARY_DATABASE_URL) and url.database.lower() != PRIMARY_DATABASE_URL.database.lower(),
            "--apply refuses the application's primary PostgreSQL server.")


def require_connected_target(db: Session, url) -> None:
    require(db.scalar(text("SELECT current_database()")) == url.database,
            "The connected database does not match DEMO_SEED_DATABASE_URL.")


def database_engine(*, write: bool = False):
    environment = os.getenv("DEMO_SEED_ENV", "").lower()
    require(environment in {"local", "development", "test"}, "Set DEMO_SEED_ENV to local, development or test.")
    raw_url = os.getenv("DEMO_SEED_DATABASE_URL", "").strip()
    # No mode may silently read or write the application database.
    require(bool(raw_url), "Set DEMO_SEED_DATABASE_URL to name a separate demo or test database; the seed never falls back to the application database.")
    try:
        url = make_url(raw_url)
    except (ArgumentError, ValueError):
        raise SeedError("DEMO_SEED_DATABASE_URL is not a valid database URL.") from None
    require(url.get_backend_name() == "postgresql", "Only PostgreSQL is supported.")
    require(url.host in LOCAL_HOSTS, "Only a local PostgreSQL host is allowed.")
    if environment == "test":
        require(bool(url.database and url.database.endswith("_test")), "Test mode requires a database ending in _test.")
    if write:
        require_write_target(url)
    require(server_address(url) != server_address(PRIMARY_DATABASE_URL), "The seed refuses the application's primary PostgreSQL server in every mode.")
    if environment != "test":
        require((url.host, url.port, url.database, url.username) ==
                ("127.0.0.1", 5434, "english_center_demo", "english_demo"),
                "Local seed modes only use english_center_demo at 127.0.0.1:5434 as english_demo.")
    return create_engine(url, pool_pre_ping=True, connect_args={"connect_timeout": 5})


def check_revision(engine) -> str:
    config = Config(str(ROOT / "alembic.ini"))
    heads = ScriptDirectory.from_config(config).get_heads()
    require(len(heads) == 1, "Expected one Alembic head.")
    with engine.connect() as connection:
        current = MigrationContext.configure(connection).get_current_revision()
    require(current == heads[0], f"Database revision does not match Alembic head ({heads[0]}).")
    required = {
        "courses": {"total_sessions", "passing_score"},
        "english_classes": {"total_sessions_snapshot", "passing_score_snapshot"},
        "class_sessions": {"confirmed_at", "makeup_for_session_id"},
        "attendance": {"session_id", "student_id"},
        "learning_results": {"final_score"},
        "class_session_room_changes": {"session_id", "old_room_id", "new_room_id"},
    }
    schema = inspect(engine)
    for table, columns in required.items():
        require(schema.has_table(table) and columns <= {row["name"] for row in schema.get_columns(table)},
                f"Schema is missing required columns in {table}.")
    return heads[0]


def one(db: Session, model, condition, label: str):
    rows = db.scalars(select(model).where(condition).limit(2)).unique().all()
    require(len(rows) <= 1, f"Duplicate {label}; no changes made.")
    return rows[0] if rows else None


def seed_id(model, key):
    return uuid.uuid5(uuid.NAMESPACE_URL, f"{TAG}/{model.__tablename__}/{key}")


def class_created(key, anchor):
    offset = CLASSES[key][7]
    day = anchor + timedelta(days=offset - 14 if offset is not None else -17 if key == "g" else -10)
    return datetime.combine(day, time(9), LOCAL_TIMEZONE)


def session_plan(anchor):
    plan = {}
    now = datetime.now(LOCAL_TIMEZONE)
    for key, completed in (("a", 2), ("c", 3), ("e", 18), ("h", 24)):
        spec = CLASSES[key]
        first = anchor + timedelta(days=spec[7])
        weekdays = sorted(PATTERN_WEEKDAYS[spec[4]])
        rows = [(7 * (n // 3) + weekdays[n % 3], True, spec[3]) for n in range(completed)]
        if key in ("a", "c"):
            future = [first + timedelta(days=n) for n in range(70)
                      if (first + timedelta(days=n)).weekday() in weekdays
                      and slot_start(first + timedelta(days=n), spec[5]) > now][:2]
            rows += [((day - first).days, False, spec[3]) for day in future]
        plan[key] = rows
    return plan


def demo_state(db: Session):
    marker = db.get(User, seed_id(User, "consultant1"))
    if marker is None:
        require(not any(db.scalar(select(func.count()).select_from(table)) for table in Base.metadata.sorted_tables),
                "The database is not empty or contains an older/partial seed; no record will be inherited or overwritten.")
        return None
    users = {key: db.get(User, seed_id(User, key)) for key in USERS}
    courses = {key: db.get(Course, seed_id(Course, key)) for key in COURSES}
    rooms = {key: db.get(Room, seed_id(Room, key)) for key in ROOMS}
    classes = {key: db.get(EnglishClass, seed_id(EnglishClass, key)) for key in CLASSES}
    return users, courses, rooms, classes


def create_demo(db: Session, password: str) -> None:
    require(demo_state(db) is None, "Seed data already exists; use --apply to validate without changing it.")
    anchor = monday_today()
    now = datetime.now(timezone.utc)
    origin = class_created("h", anchor) - timedelta(days=7)
    users = {}
    for key, (name, role, _) in USERS.items():
        row = User(id=seed_id(User, key), full_name=name, email=address(key), password_hash=hash_password(password),
                   role=role, status="pending" if key == "consultant2" else "active", created_at=origin)
        db.add(row); users[key] = row
    db.flush()
    admin, staff = users["admin"], users["consultant1"]
    for key, row in users.items():
        if row.role in ("consultant", "teacher") and row.status == "active":
            row.approved_by, row.approved_at = admin.id, origin + timedelta(days=1)
    courses, rooms, classes, assignments = {}, {}, {}, {}
    for key, (name, code, description, months, tuition, total, passing, minimum, maximum) in COURSES.items():
        row = Course(id=seed_id(Course, key), name=name, code=code, program=code, description=description,
                     duration_months=months, standard_tuition=tuition, total_sessions=total, passing_score=passing,
                     default_min_students=minimum, default_max_students=maximum, status="active", created_at=origin + timedelta(days=2))
        db.add(row); courses[key] = row
    for key, (name, capacity) in ROOMS.items():
        row = Room(id=seed_id(Room, key), name=name, capacity=capacity, status="active", created_at=origin + timedelta(days=2))
        db.add(row); rooms[key] = row
    db.flush()
    for key in sorted(CLASSES, key=lambda k: class_created(k, anchor)):
        _, course_key, _, _, pattern, shift, _, _ = CLASSES[key]
        course, created = courses[course_key], class_created(key, anchor)
        month = created.date().replace(day=1)
        counter = db.get(ClassCodeCounter, (course.id, pattern, shift, month))
        if counter is None:
            counter = ClassCodeCounter(course_id=course.id, study_pattern=pattern, shift_code=shift, creation_month=month, last_value=1)
            db.add(counter)
        else:
            counter.last_value += 1
        name = f"{course.code}-{pattern}-C{1 if shift == 'evening_1' else 2}-{created:%m/%y}-{counter.last_value:02d}"
        item = EnglishClass(id=seed_id(EnglishClass, key), name=name, course_id=course.id,
                            min_students=course.default_min_students, max_students=course.default_max_students,
                            study_pattern=pattern, shift_code=shift, status="pending", created_at=created)
        db.add(item); classes[key] = item
        db.flush()

    def history(request, actor, action, at, *, to_status=None, related=None, note=None, enrollment=None, **changes):
        row = RegistrationRequestHistory(id=seed_id(RegistrationRequestHistory, f"{request.id}/{action}"),
            request_id=request.id, actor_id=actor.id, action=action,
            from_status=None if action == "submit" else request.status, to_status=to_status or request.status,
            related_class_id=related.id if related else None, enrollment_id=enrollment.id if enrollment else None,
            note=note, created_at=at, **changes)
        db.add(row)
        if to_status:
            request.status = to_status

    def demand(student_key, class_key, at, suffix="initial"):
        item = classes[class_key]
        request = RegistrationRequest(id=seed_id(RegistrationRequest, f"{student_key}/{suffix}"), student_id=users[student_key].id,
            course_id=item.course_id, study_pattern=item.study_pattern, shift_code=item.shift_code,
            status="pending", created_at=at)
        db.add(request); db.flush()
        history(request, users[student_key], "submit", at, note=TAG)
        return request

    def assign(request, key, at, suffix="initial", action="assign"):
        item = classes[key]
        row = Enrollment(id=seed_id(Enrollment, f"{request.student_id}/{suffix}"), request_id=request.id,
                         student_id=request.student_id, class_id=item.id, status="active", enrolled_at=at)
        db.add(row)
        history(request, staff, action, at, to_status="approved", related=item)
        request.requested_class_id, request.reviewed_by, request.reviewed_at = item.id, staff.id, at
        db.flush()
        return row

    enrollments, requests = {}, {}
    for student_key, key in ENROLLMENTS:
        assigned = classes[key].created_at + timedelta(days=1)
        request = demand(student_key, key, assigned - timedelta(hours=12))
        requests[student_key] = request
        enrollments[student_key] = assign(request, key, assigned)

    for key, spec in CLASSES.items():
        item = classes[key]
        if spec[2] is not None:
            assigned = item.created_at + timedelta(days=2)
            teacher = users[spec[2]]
            assignments[key] = TeacherAssignment(id=seed_id(TeacherAssignment, key), teacher_id=teacher.id,
                class_id=item.id, study_pattern=item.study_pattern, shift_code=item.shift_code, status="active", created_at=assigned)
            db.add(assignments[key]); db.flush()
        if spec[7] is not None:
            opened = datetime.combine(anchor + timedelta(days=spec[7] - 7), time(18), LOCAL_TIMEZONE)
            item.start_date = next_teaching_start(opened, item.study_pattern)
            item.end_date = planned_teaching_end(item.start_date, item.course.duration_months, item.course.total_sessions)
            active = db.scalar(select(func.count()).select_from(Enrollment).where(Enrollment.class_id == item.id, Enrollment.status == "active"))
            check_class_start(db, item, item.min_students, active)
            require_teacher_schedule_free(db, assignments[key].teacher_id, item, item.start_date, item.end_date)
            item.status = "ongoing"
    db.flush()

    first_end = datetime.combine(classes["a"].start_date, SHIFT_TIMES["evening_1"][1], LOCAL_TIMEZONE).astimezone(timezone.utc)
    second_end = first_end + timedelta(days=2)
    for student_key, count, ended, state in (("student4", 1, first_end, "resumed"), ("student17", 2, second_end, "active"), ("student12", 2, second_end, "pending")):
        request, old = requests[student_key], enrollments[student_key]
        requested, approved = ended + timedelta(minutes=30), ended + timedelta(hours=1)
        row = CourseReservation(id=seed_id(CourseReservation, student_key), student_id=old.student_id,
            course_id=classes["a"].course_id, request_id=request.id, original_enrollment_id=old.id, original_class_id=old.class_id,
            reason="Tạm nghỉ để sắp xếp công việc và lịch sinh hoạt.", completed_sessions_at_request=count, status="pending", created_at=requested)
        history(request, users[student_key], "reservation_requested", requested, related=classes["a"], note=row.reason)
        if state != "pending":
            row.status, row.reviewed_by, row.reviewed_at = "active", staff.id, approved
            old.status, old.cancelled_by, old.cancelled_at = "cancelled", staff.id, approved
            history(request, staff, "reservation_approved", approved, related=classes["a"], note=row.reason)
        if state == "resumed":
            at = approved + timedelta(minutes=15)
            history(request, staff, "adjust_preferences", at, related=classes["a"], note="Đã trao đổi và thống nhất lịch học lại với học viên.",
                    old_study_pattern=request.study_pattern, new_study_pattern=classes["f"].study_pattern,
                    old_shift_code=request.shift_code, new_shift_code=classes["f"].shift_code)
            request.study_pattern, request.shift_code = classes["f"].study_pattern, classes["f"].shift_code
            new = assign(request, "f", at + timedelta(minutes=15), suffix="resumed", action="reservation_resumed")
            row.status, row.new_enrollment_id, row.resumed_by, row.resumed_at = "resumed", new.id, staff.id, new.enrolled_at
        db.add(row)

    cancelled = classes["g"]
    cancelled.status, cancelled.cancelled_at = "cancelled", cancelled.created_at + timedelta(days=8)
    cancelled.cancelled_by, cancelled.cancellation_reason = admin.id, "Trung tâm chưa tổ chức lớp theo kế hoạch; học viên được đưa lại danh sách chờ xếp lớp."
    assignments["g"].status, assignments["g"].cancelled_at = "cancelled", cancelled.cancelled_at
    for student_key, key in ENROLLMENTS:
        if key == "g":
            row, request = enrollments[student_key], requests[student_key]
            row.status, row.cancelled_by, row.cancelled_at = "cancelled", admin.id, cancelled.cancelled_at
            history(request, admin, "class_cancelled", cancelled.cancelled_at, to_status="pending", related=cancelled, note=cancelled.cancellation_reason)
            request.requested_class_id, request.reviewed_by, request.reviewed_at = None, admin.id, cancelled.cancelled_at
    db.flush()

    sessions = {}
    def lesson(key, day, *, completed=False, makeup_for=None):
        item, assignment = classes[key], assignments[key]
        room = rooms[CLASSES[key][3]]
        shift = "evening_2" if makeup_for is not None else item.shift_code
        check_session_quota(db, item, 1)
        candidate = WeekSession(class_id=item.id, session_date=day, shift_code=shift, room_id=room.id)
        check_candidate(db, candidate, item, assignment, room, 1, regular=makeup_for is None, allow_past=completed)
        row = new_scheduled_session(item, assignment, room, day, shift, makeup_for_session_id=makeup_for.id if makeup_for else None)
        row.id = seed_id(ClassSession, f"{key}/{day}/{shift}")
        row.created_at = datetime.combine(day - timedelta(days=2), time(12), LOCAL_TIMEZONE) if completed else now
        db.add(row); db.flush()
        if completed:
            eligible = db.scalars(eligible_enrollment_statement(row)).unique().all()
            for enrollment in eligible:
                state = "absent" if key == "c" and enrollment.student_id == users["student18"].id and day == item.start_date + timedelta(days=4) else "present"
                attendance = Attendance(id=seed_id(Attendance, f"{row.id}/{enrollment.student_id}"), session_id=row.id,
                    student_id=enrollment.student_id, status=state, marked_by=assignment.teacher_id,
                    marked_at=session_end_utc(row), updated_at=session_end_utc(row))
                db.add(attendance)
            db.flush()
            confirm_session(db, row, users[CLASSES[key][2]])
            row.confirmed_at = session_end_utc(row) + timedelta(minutes=15)
            db.flush()
        sessions[key, day] = row
        return row

    for key, rows in (session_plan(anchor) if SESSIONS is None else SESSIONS).items():
        for offset, completed, _ in rows:
            lesson(key, anchor + timedelta(days=CLASSES[key][7] + offset), completed=completed)
    for key in ("a", "c"):
        future = max(row.session_date for (cohort, _), row in sessions.items() if cohort == key)
        day = future + timedelta(days=1)
        while day.weekday() not in PATTERN_WEEKDAYS[classes[key].study_pattern]:
            day += timedelta(days=1)
        row = lesson(key, day)
        row.status, row.cancelled_by, row.cancelled_at = "cancelled", staff.id, now
        row.cancellation_reason = "Trung tâm điều chỉnh kế hoạch và giữ lịch sử buổi học đã hủy."
        db.flush()
        if key == "a":
            lesson(key, day + timedelta(days=1), makeup_for=row)
    changed = min((row for (key, _), row in sessions.items() if key == "a" and row.status == "scheduled"), key=lambda row: row.session_date)
    target_room = rooms["room2"]
    candidate = WeekSession(class_id=changed.class_id, session_date=changed.session_date, shift_code=changed.shift_code, room_id=target_room.id)
    collision = db.scalar(select(ClassSession.id).where(ClassSession.id != changed.id, ClassSession.room_id == target_room.id,
        ClassSession.session_date == changed.session_date, ClassSession.shift_code == changed.shift_code, ClassSession.status != "cancelled").limit(1))
    require(target_room.is_usable_for(classes["a"].max_students) and collision is None, "Changed room is unavailable.")
    db.add(ClassSessionRoomChange(id=seed_id(ClassSessionRoomChange, "first"), session_id=changed.id, old_room_id=changed.room_id,
        new_room_id=target_room.id, changed_by=staff.id, changed_at=now, reason="Đổi sang phòng có thiết bị nghe phù hợp.", is_exception=False))
    changed.room_id = target_room.id
    db.flush()

    dropped = enrollments["student18"]
    last = max(row.confirmed_at for (key, _), row in sessions.items() if key == "c" and row.confirmed_at)
    dropped.dropped_out_at, dropped.dropped_out_by = last + timedelta(hours=1), assignments["c"].teacher_id
    history(requests["student18"], users["teacher2"], "dropout_marked", dropped.dropped_out_at,
            related=classes["c"], note="Học viên đã trao đổi về việc tạm ngừng theo học.", enrollment=dropped)
    for key, students in (("a", range(11, 17)), ("c", range(18, 24)), ("e", range(24, 28)), ("h", range(30, 34))):
        item = classes[key]
        last = max(row.confirmed_at for (cohort, _), row in sessions.items() if cohort == key and row.confirmed_at)
        for index, number in enumerate(students):
            final = (Decimal("8"), Decimal("0"), None, None)[index] if key == "e" else (Decimal("8"), Decimal("5"), Decimal("0"), Decimal("9"))[index] if key == "h" else None
            result = LearningResult(id=seed_id(LearningResult, f"{key}/{number}"), class_id=item.id, student_id=users[f"student{number}"].id,
                midterm_score=Decimal("7") + Decimal(index % 3) / 2, final_score=final,
                missing_final_reason="Học viên vắng bài kiểm tra cuối kỳ, đã trao đổi lịch bổ sung." if key == "e" and number == 26 else None,
                comment="Chủ động học tập; cần duy trì luyện nghe và mở rộng vốn từ.", updated_by=assignments[key].teacher_id,
                created_at=last + timedelta(hours=2), updated_at=last + timedelta(hours=2))
            db.add(result)
    finished = classes["h"]
    finished.status, finished.passing_score_snapshot = "completed", finished.course.passing_score
    finished.completed_at = max(row.confirmed_at for (key, _), row in sessions.items() if key == "h") + timedelta(days=1)
    finished.completed_by = admin.id
    assignments["h"].status, assignments["h"].cancelled_at = "cancelled", finished.completed_at
    for student_key, key in PENDING:
        demand(student_key, key, now - timedelta(days=1), suffix="waiting")
    sample = db.scalar(select(Attendance).where(Attendance.student_id == users["student11"].id).order_by(Attendance.marked_at))
    sample.updated_at = sample.marked_at + timedelta(minutes=5)
    db.add(AttendanceChange(id=seed_id(AttendanceChange, "correction"), attendance_id=sample.id, changed_by=users["teacher1"].id,
        changed_at=sample.marked_at + timedelta(minutes=5), old_status="absent", new_status=sample.status,
        old_note=None, new_note=None))
    db.flush()


def validate(db: Session, state, password: str, *, strict: bool = False, verify_admin: bool = False) -> None:
    users, courses, rooms, classes = state
    require(users["admin"] is not None and users["admin"].full_name == "Quản trị viên" and users["admin"].email == "admin@pororo.demo",
            "The new demo Admin identity is missing or invalid.")
    for key, user in users.items():
        if user is not None:
            require(user.role == USERS[key][1], f"Unexpected role for {key}.")
            require(verify_password(password, user.password_hash), f"Password for {key} differs; it will not be reset.")
    if strict:
        require(all([*users.values(), *courses.values(), *rooms.values(), *classes.values()]), "The new seed did not create all planned records.")
        for model, expected in ((User, 47), (Course, 5), (Room, 4), (EnglishClass, 8), (RegistrationRequest, 39), (Enrollment, 36), (CourseReservation, 3), (RoomAllocation, 0)):
            require(db.scalar(select(func.count()).select_from(model)) == expected, f"Unexpected {model.__tablename__} count.")
        require({s: sum(item.status == s for item in classes.values()) for s in ("pending", "ongoing", "completed", "cancelled")} == {"pending": 3, "ongoing": 3, "completed": 1, "cancelled": 1}, "Class scenario counts differ.")
    for course in courses.values():
        if course:
            require(course.code and course.default_min_students and course.default_max_students >= course.default_min_students
                    and course.total_sessions and course.passing_score is not None, "Course configuration is incomplete.")
    class_rows = db.scalars(select(EnglishClass)).unique().all()
    enrollments = db.scalars(select(Enrollment)).unique().all()
    requests = db.scalars(select(RegistrationRequest)).unique().all()
    reservations = db.scalars(select(CourseReservation)).unique().all()
    effective = {}
    for request in requests:
        require(request.course_id is not None and request.study_pattern in PATTERN_WEEKDAYS and request.shift_code in SHIFT_TIMES,
                "A registration is not a course demand.")
        history = list(request.history)
        require(history and history[0].action == "submit", "Registration history is missing.")
        require(history[-1].to_status == request.status and all(after.from_status == before.to_status
                for before, after in zip(history, history[1:])), "Registration history status chain is broken.")
        if request.status == "pending":
            require(request.requested_class_id is None, "A waiting demand is still bound to a class.")
            effective.setdefault(request.student_id, set()).add(request.id)
    for row in enrollments:
        require((row.student_id, row.request.course_id) == (row.request.student_id, row.english_class.course_id), "Enrollment and registration disagree.")
        require(row.enrolled_at >= row.english_class.created_at.astimezone(row.enrolled_at.tzinfo), "Enrollment predates class creation.")
        require(any(h.action in ("assign", "reservation_resumed") and h.related_class_id == row.class_id and h.created_at == row.enrolled_at
                    for h in row.request.history), "Enrollment has no assignment history.")
        if row.status == "active":
            require(row.request.status == "approved" and row.request.requested_class_id == row.class_id, "Active enrollment is not the current assignment.")
            if row.english_class.status in ("pending", "ongoing"):
                effective.setdefault(row.student_id, set()).add(row.request_id)
        else:
            require(row.cancelled_at is not None and row.cancelled_at >= row.enrolled_at and row.cancelled_by is not None, "Cancelled enrollment has no audit.")
        if row.dropped_out_at:
            owner = db.scalar(select(TeacherAssignment.id).where(TeacherAssignment.class_id == row.class_id, TeacherAssignment.teacher_id == row.dropped_out_by).limit(1))
            taught = db.scalar(select(func.count()).select_from(ClassSession).where(ClassSession.class_id == row.class_id,
                ClassSession.status == "completed", ClassSession.confirmed_at <= row.dropped_out_at))
            require(row.status == "active" and owner and taught >= 3, "Dropout scope or eligibility differs.")
    for row in reservations:
        old = db.get(Enrollment, row.original_enrollment_id)
        require((old.student_id, old.request_id, old.class_id) == (row.student_id, row.request_id, row.original_class_id)
                and old.english_class.course_id == row.course_id and row.completed_sessions_at_request <= 2,
                "Reservation context or request-time eligibility is inconsistent.")
        at_request = db.scalar(select(func.count()).select_from(ClassSession).where(ClassSession.class_id == row.original_class_id,
            ClassSession.status == "completed", ClassSession.confirmed_at <= row.created_at))
        require(at_request == row.completed_sessions_at_request, "Reservation snapshot differs from the request-time teaching progress.")
        if row.status in ("active", "resumed"):
            require(old.status == "cancelled" and old.cancelled_at == row.reviewed_at, "Approved reservation did not cancel its original enrollment.")
        if row.status == "active":
            require(old.request.status == "approved" and old.request.requested_class_id == old.class_id, "Active reservation lost its original request.")
            effective.setdefault(row.student_id, set()).add(row.request_id)
        if row.status == "pending":
            require(old.status == "active", "Pending reservation ended the enrollment early.")
        if row.status == "resumed":
            new = db.get(Enrollment, row.new_enrollment_id)
            require(new.id != old.id and (new.student_id, new.request_id, new.english_class.course_id) == (row.student_id, row.request_id, row.course_id)
                    and row.resumed_at >= row.reviewed_at and new.enrolled_at >= old.enrolled_at, "Resumed enrollment history was overwritten.")
            if strict:
                require(new.enrolled_at == row.resumed_at and new.enrolled_at > old.cancelled_at, "Seed resumption chronology is inconsistent.")
    require(all(len(ids) <= 1 for ids in effective.values()), "Student has multiple effective courses or assignments.")
    live_slots = (set(), set(), set())
    for item in class_rows:
        if strict:
            created = item.created_at.astimezone(LOCAL_TIMEZONE)
            prefix = f"{item.course.code}-{item.study_pattern}-C{1 if item.shift_code == 'evening_1' else 2}-{created:%m/%y}-"
            suffix = item.name.removeprefix(prefix)
            counter = db.get(ClassCodeCounter, (item.course_id, item.study_pattern, item.shift_code, created.date().replace(day=1)))
            require(item.name.startswith(prefix) and suffix.isdecimal() and counter and 0 < int(suffix) <= counter.last_value,
                    "Class code/counter differs from Phase 2.")
        count = sum(row.class_id == item.id and row.status == "active" for row in enrollments)
        require(count <= item.max_students, "Class exceeds student capacity.")
        lessons = db.scalars(select(ClassSession).where(ClassSession.class_id == item.id)).unique().all()
        if item.status == "pending":
            require(item.start_date is None and item.end_date is None and not lessons, "Pending class has teaching dates or sessions.")
        if item.status in ("ongoing", "completed"):
            require(item.start_date.weekday() == min(PATTERN_WEEKDAYS[item.study_pattern]) and item.end_date >= item.start_date,
                    "Class starts on the wrong first weekday or has invalid dates.")
            if strict:
                expected = next_teaching_start((item.created_at.astimezone(LOCAL_TIMEZONE) + timedelta(days=7)).replace(hour=18), item.study_pattern)
                require(item.start_date == expected and count >= item.min_students, "Seed class did not open in the following week with enough students.")
        if item.status == "ongoing":
            active = db.scalars(select(TeacherAssignment).where(TeacherAssignment.class_id == item.id, TeacherAssignment.status == "active")).unique().all()
            require(len(active) == 1 and active[0].teacher.role == "teacher" and active[0].teacher.status == "active"
                    and (active[0].study_pattern, active[0].shift_code) == (item.study_pattern, item.shift_code), "Ongoing class has no valid teacher.")
        if item.status == "cancelled":
            require(count == 0 and not lessons and item.cancellation_reason and item.cancelled_by and item.cancelled_at, "Cancelled class has active data or missing audit.")
        progress = session_progress(db, item)
        require(progress.total_sessions is not None and progress.completed_sessions + progress.scheduled_sessions <= progress.total_sessions, "Class exceeds its session target.")
        if item.status == "completed":
            require(class_teaching_completion(db, item)["teaching_complete"] and item.completed_at and item.passing_score_snapshot is not None,
                    "Completed class has unfinished teaching.")
        for lesson in lessons:
            assignment = db.get(TeacherAssignment, lesson.teacher_assignment_id)
            require(assignment and (assignment.class_id, assignment.teacher_id) == (item.id, lesson.teacher_id), "Session teacher assignment is inconsistent.")
            require(assignment.created_at <= session_start_utc(lesson), "Lesson predates teacher assignment.")
            if lesson.room_allocation_id:
                require(lesson.room_allocation.class_id == item.id, "Session links to another class's preferred room.")
            if lesson.makeup_for_session_id is None:
                require(lesson.session_date.weekday() in PATTERN_WEEKDAYS[item.study_pattern] and lesson.shift_code == item.shift_code
                        and item.start_date <= lesson.session_date <= item.end_date, "Regular session differs from the class timetable.")
            else:
                parent = db.get(ClassSession, lesson.makeup_for_session_id)
                require(parent and parent.class_id == item.id and parent.status == "cancelled", "Makeup session has an invalid parent.")
            if lesson.status == "scheduled":
                require(lesson.room.is_usable_for(item.max_students), "Scheduled lesson has an unusable room.")
                if strict:
                    require(slot_start(lesson.session_date, lesson.shift_code) > datetime.now(LOCAL_TIMEZONE), "A new scheduled lesson is already past.")
            if lesson.status == "completed":
                require(lesson.confirmed_at and session_end_utc(lesson) <= lesson.confirmed_at and attendance_issue(db, lesson) is None, "Confirmed lesson has incomplete attendance or bad chronology.")
            if lesson.status == "cancelled":
                require(lesson.cancelled_at and not db.scalar(select(Attendance.id).where(Attendance.session_id == lesson.id).limit(1)), "Cancelled session has attendance or no cancellation audit.")
            if lesson.status != "cancelled":
                for slots, identifier in zip(live_slots, (item.id, lesson.teacher_id, lesson.room_id)):
                    slot = (identifier, lesson.session_date, lesson.shift_code)
                    require(slot not in slots, "Live sessions have a room, teacher or class conflict.")
                    slots.add(slot)
            changes = db.scalars(select(ClassSessionRoomChange).where(ClassSessionRoomChange.session_id == lesson.id).order_by(ClassSessionRoomChange.changed_at, ClassSessionRoomChange.id)).unique().all()
            for before, after in zip(changes, changes[1:]):
                require(before.new_room_id == after.old_room_id, "Room change history is broken.")
            if changes:
                require(changes[-1].new_room_id == lesson.room_id, "Current room differs from room change history.")
    if strict:
        require(class_completion_check(db, classes["e"].id)["unexplained_missing_final_count"] == 1, "FIX01 demonstration is not ready for the Teacher.")
        require(not registration_block_reason(db, seed_id(User, "student31")), "Completed learner cannot request another course.")

def main() -> int:
    parser = argparse.ArgumentParser(description="Preview, apply or validate Pororo demo data.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="Preview without writing (default).")
    mode.add_argument("--apply", action="store_true", help="Create demo data once.")
    mode.add_argument("--validate", action="store_true", help="Check demo data and authentication.")
    args = parser.parse_args()
    action = "apply" if args.apply else "validate" if args.validate else "dry-run"
    engine = None
    try:
        password = os.getenv("DEMO_SEED_PASSWORD", "")
        if action != "dry-run":
            require(12 <= len(password) <= 128, "DEMO_SEED_PASSWORD must contain 12-128 characters.")
        engine = database_engine(write=action == "apply")
        revision = check_revision(engine)
        with Session(engine, autoflush=False) as db:
            if action == "apply":
                with db.begin():
                    require_connected_target(db, engine.url)
                    if db.get_bind().dialect.name == "postgresql":
                        db.execute(text("SELECT pg_advisory_xact_lock(hashtext(:key))"), {"key": TAG})
                    state = demo_state(db)
                    if state is None:
                        create_demo(db, password)
                        state = demo_state(db)
                        require(state is not None, "Demo seed did not create all required records.")
                        validate(db, state, password, strict=True, verify_admin=True)
                        result = "Created and validated demo data."
                    else:
                        validate(db, state, password)
                        result = "Demo data already exists and is valid; no changes made."
            else:
                require_connected_target(db, engine.url)
                state = demo_state(db)
                if action == "validate":
                    require(state is not None, "Demo data has not been seeded.")
                    validate(db, state, password)
                    result = "Demo data and account passwords are valid."
                else:
                    result = "Existing demo data detected; no changes made." if state else "Ready to create demo data; no changes made."
                    db.rollback()
        print(f"Alembic revision: {revision}. {result}")
        print(f"Plan: {len(USERS)} new accounts, {len(COURSES)} courses, {len(CLASSES)} classes, {len(ROOMS)} rooms; no existing identity is inherited.")
        return 0
    except SeedError as exc:
        print(f"Seed stopped: {exc}")
        return 1
    except HTTPException as exc:
        print(f"Seed stopped by a scheduling rule: {exc.detail}")
        return 1
    except SQLAlchemyError:
        print("Seed stopped: database error or constraint conflict; transaction rolled back.")
        return 1
    except Exception:
        print("Seed stopped: configuration or validation error; no changes committed.")
        return 1
    finally:
        if engine is not None:
            engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
