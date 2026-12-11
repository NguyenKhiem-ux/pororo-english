import importlib.util
import os
from pathlib import Path
import secrets
import unittest
import uuid
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from unittest.mock import patch

os.environ.setdefault("JWT_SECRET_KEY", secrets.token_urlsafe(64))
if os.getenv("STAFF_TEST_POSTGRES") != "1":
    os.environ.setdefault("DB_PASSWORD", secrets.token_urlsafe(32))

import jwt
from alembic.migration import MigrationContext
from alembic.operations import Operations
from fastapi.testclient import TestClient
from sqlalchemy import Text, create_engine, delete, event, func, inspect, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool
from sqlalchemy.schema import CreateSchema, DropSchema

from postgres_guard import require_test_database_url

from auth_fixture import FIXTURE_PASSWORD_HASH, SessionAuthFixture
from app.core.security import JWT_SECRET_KEY
from app.database import SessionLocal, engine as application_engine, get_db
from app.main import app
from app.models.course import Course
from app.models.english_class import EnglishClass, ClassCodeCounter
from app.models.room import Room
from app.models.room_allocation import RoomAllocation
from app.models.teacher_assignment import TeacherAssignment
from app.models.enrollment import Enrollment
from app.models.registration_request import RegistrationRequest, RegistrationRequestHistory
from app.models.class_session import ClassSession
from app.models.class_session_room_change import ClassSessionRoomChange
from app.models.attendance import Attendance, AttendanceChange
from app.models.learning_result import LearningResult
from app.models.user import User
from app.services.scheduling_rules import PATTERN_WEEKDAYS
from app.services.session_lifecycle import LOCAL_TIMEZONE


MIGRATION_FILES = (
    "a482c7e910bd_create_courses_table.py",
    "b715da809e23_create_english_classes.py",
    "c926e4f310ab_create_rooms_allocations.py",
    "d037f5a421bc_create_teacher_assignments.py",
    "e148a6b532cd_create_registrations_enrollments.py",
    "f259b7c643de_create_class_sessions.py",
    "a36c8e9d104f_create_attendance.py",
    "b47d9f6e205a_create_learning_results.py",
    "d92c4a7b1e63_add_course_outcomes.py",
    "e8a4f1c2b903_flexible_weekly_scheduling.py",
    "f61e2d4c9a70_session_lifecycle.py",
    "b93d8f4c2a61_attendance_changes.py",
    "c04e9a3b7d82_add_course_description.py",
    "a7c3e5f19b24_class_session_room_changes.py",
    "b8d2f6a91c30_auth_sessions.py",
    "c741e8d923af_add_missing_final_reason.py",
    "e62a9c47d105_course_configuration.py",
    "f3a8b6d204ce_remove_course_schedule_options.py",
    "a91d6e3f720b_class_codes.py",
    "b52e7a9c301d_course_registration_demands.py",
    "c63f8b2a410e_demand_assignment_history.py",
    "d74a9c3e520f_class_cancellation.py",
    "e85b0d4f631a_course_reservations.py",
    "f96c1e5a742b_enrollment_dropout.py",
)


def load_migration(filename="a482c7e910bd_create_courses_table.py"):
    path = Path(__file__).resolve().parents[1] / "alembic/versions" / filename
    spec = importlib.util.spec_from_file_location("test_migration", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class CourseTestCase(SessionAuthFixture, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.postgres = os.getenv("STAFF_TEST_POSTGRES") == "1"
        if cls.postgres:
            test_url = require_test_database_url(application_engine.url)
            cls.schema = "test_courses_" + uuid.uuid4().hex
            cls.engine = create_engine(
                test_url,
                connect_args={
                    "connect_timeout": 5,
                    "options": f"-c statement_timeout=10000 -c lock_timeout=5000 -c search_path={cls.schema},public",
                },
            ).execution_options(schema_translate_map={None: cls.schema})
            with cls.engine.begin() as connection:
                connection.execute(CreateSchema(cls.schema))
        else:
            cls.engine = create_engine(
                "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool,
            )

            @event.listens_for(cls.engine, "connect")
            def enable_foreign_keys(connection, _):
                connection.execute("PRAGMA foreign_keys=ON")

        cls.addClassCleanup(cls.engine.dispose)
        if cls.postgres:
            cls.addClassCleanup(cls.drop_test_schema)
        # Run the actual course migration rather than creating its table from the model.
        with cls.engine.begin() as connection:
            User.__table__.create(connection)
            with Operations.context(MigrationContext.configure(connection)):
                for filename in MIGRATION_FILES:
                    load_migration(filename).upgrade()
        cls.classes = EnglishClass.__table__

    @classmethod
    def drop_test_schema(cls):
        with cls.engine.begin() as connection:
            connection.execute(DropSchema(cls.schema, cascade=True))

    def setUp(self):
        with self.engine.begin() as connection:
            if not self.postgres:
                connection.exec_driver_sql("PRAGMA defer_foreign_keys=ON")
            from app.models.course_reservation import CourseReservation
            connection.execute(delete(CourseReservation))
            connection.execute(delete(LearningResult))
            connection.execute(delete(AttendanceChange))
            connection.execute(delete(Attendance))
            connection.execute(delete(ClassSessionRoomChange))
            connection.execute(delete(ClassSession))
            connection.execute(delete(RegistrationRequestHistory))
            connection.execute(delete(Enrollment))
            connection.execute(delete(RegistrationRequest))
            connection.execute(delete(TeacherAssignment))
            connection.execute(delete(RoomAllocation))
            connection.execute(delete(Room))
            connection.execute(delete(self.classes))
            connection.execute(delete(ClassCodeCounter))
            connection.execute(delete(Course))
            connection.execute(delete(User))

        def test_db():
            # Same session options as production; only the database differs.
            with SessionLocal(bind=self.engine) as db:
                yield db

        app.dependency_overrides[get_db] = test_db
        self.addCleanup(app.dependency_overrides.clear)
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        self.admin = self.add_user("admin", "active")
        self.headers = self.auth(self.admin)
        self.data = {
            "code": "TEST" + uuid.uuid4().hex.upper(), "default_min_students": 5,
            "default_max_students": 20,
            "name": "IELTS Foundation", "program": "IELTS", "duration_months": 3,
            "standard_tuition": "2500000.50", "total_sessions": 24,
            "passing_score": "7.00", "status": "active",
        }

    def add_user(self, role, status):
        with Session(self.engine, expire_on_commit=False) as db:
            user = User(full_name="Course Test", email=f"{uuid.uuid4().hex}@example.com", password_hash=FIXTURE_PASSWORD_HASH, role=role, status=status)
            db.add(user)
            db.commit()
            return user

    def scheduling_clock(self, moment):
        """Control only the clock used by the scheduling rules."""
        return patch("app.services.scheduling_rules.current_time", return_value=moment)

    def clock_before(self, day):
        """Create a session for a past day as if it was scheduled the day before."""
        return self.scheduling_clock(datetime.combine(day - timedelta(days=1), time(12), LOCAL_TIMEZONE))

    def past_class_day(self, study_pattern, days_ago):
        day = date.today() - timedelta(days=days_ago)
        while day.weekday() not in PATTERN_WEEKDAYS[study_pattern]:
            day -= timedelta(days=1)
        return day

    def enroll_students(self, item, count):
        enrollments = []
        for _ in range(count):
            student = self.add_user("student", "active")
            with Session(self.engine) as db:
                now = datetime.now(timezone.utc)
                request = RegistrationRequest(student_id=student.id, requested_class_id=uuid.UUID(item["id"]), status="approved", reviewed_by=self.admin.id, reviewed_at=now)
                db.add(request)
                db.flush()
                enrollment = Enrollment(request_id=request.id, student_id=student.id, class_id=uuid.UUID(item["id"]), status="active", enrolled_at=now - timedelta(days=30))
                db.add(enrollment)
                db.flush()
                enrollments.append(enrollment.id)
                db.commit()
        return enrollments

    def assign_teacher(self, item):
        teacher = self.add_user("teacher", "active")
        response = self.client.post("/admin/teacher-assignments", headers=self.headers, json={"class_id": item["id"], "teacher_id": str(teacher.id)})
        self.assertEqual(response.status_code, 201, response.text)
        return teacher, response.json()

    def prepare_start(self, item):
        with Session(self.engine) as db:
            active = db.scalar(select(func.count()).select_from(Enrollment).where(Enrollment.class_id == uuid.UUID(item["id"]), Enrollment.status == "active")) or 0
        self.enroll_students(item, max(0, item["min_students"] - active))
        response = self.client.get("/admin/teacher-assignments", headers=self.headers, params={"class_id": item["id"], "status": "active"})
        self.assertEqual(response.status_code, 200, response.text)
        if response.json()["items"]:
            assignment = response.json()["items"][0]
            with Session(self.engine) as db:
                return db.get(User, uuid.UUID(assignment["teacher_id"])), assignment
        return self.assign_teacher(item)

    def create(self, **overrides):
        response = self.client.post("/admin/courses", headers=self.headers, json={
            **self.data, "code": "TEST" + uuid.uuid4().hex.upper(), **overrides,
        })
        self.assertEqual(response.status_code, 201)
        return response.json()

    def class_fixture(self, course, *, min_students=1, max_students=20, study_pattern="246", shift_code="evening_1"):
        with Session(self.engine) as db:
            configured = db.get(Course, uuid.UUID(course["id"]))
            configured.default_min_students, configured.default_max_students = min_students, max_students
            db.commit()
        response = self.client.post("/admin/classes", headers=self.headers, json={
            "course_id": course["id"], "study_pattern": study_pattern, "shift_code": shift_code,
        })
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()

    def start_class_fixture(self, item, start):
        self.prepare_start(item)
        fields = ("name", "course_id", "min_students", "max_students", "study_pattern", "shift_code", "status")
        before = datetime.combine(start - timedelta(days=7), time(12), LOCAL_TIMEZONE)
        with patch("app.api.classes.current_time", return_value=before):
            response = self.client.put(f"/admin/classes/{item['id']}", headers=self.headers,
                                       json={**{key: item[key] for key in fields}, "status": "ongoing"})
        self.assertEqual(response.status_code, 200, response.text)
        expected = next(start + timedelta(days=i) for i in range(7) if (start + timedelta(days=i)).weekday() in PATTERN_WEEKDAYS[item["study_pattern"]])
        self.assertEqual(response.json()["start_date"], expected.isoformat())
        return response.json()

    def schedule_fixture(self, item, room, day, *, headers=None):
        if headers is None:
            headers = self.auth(self.add_user("consultant", "active"))
        with self.clock_before(day):
            return self.client.post("/scheduling/week", headers=headers, json={
                "week_start": (day - timedelta(days=day.weekday())).isoformat(), "items": [{
                    "class_id": item["id"], "session_date": day.isoformat(),
                    "shift_code": item["shift_code"], "room_id": room["id"],
                }],
            })

    def completion_token_fixture(self, item):
        with Session(self.engine) as db:
            teacher = db.scalar(select(TeacherAssignment).where(TeacherAssignment.class_id == uuid.UUID(item["id"]), TeacherAssignment.status == "active")).teacher
        headers = self.auth(teacher)
        roster = self.client.get(f"/classes/{item['id']}/learning-results", headers=headers)
        self.assertEqual(roster.status_code, 200, roster.text)
        for row in roster.json()["items"]:
            if row["enrollment_status"] == "active" and (row["result"] is None or (row["result"]["final_score"] is None and not row["result"]["missing_final_reason"])):
                reason = self.client.patch(f"/classes/{item['id']}/learning-results/{row['student_id']}", headers=headers, json={"missing_final_reason": "Fixture: học viên chưa có điểm cuối kỳ"})
                self.assertEqual(reason.status_code, 200, reason.text)
        check = self.client.get(f"/admin/classes/{item['id']}/completion-check", headers=self.headers).json()
        self.assertTrue(check["can_complete_class"], check)
        return check.get("missing_final_scores_token")

    def complete_fixture(self, item):
        token = self.completion_token_fixture(item)
        fields = ("name", "course_id", "min_students", "max_students", "study_pattern", "shift_code")
        return self.client.put(f"/admin/classes/{item['id']}" + (f"?missing_final_scores_token={token}" if token else ""), headers=self.headers,
                               json={**{key: item[key] for key in fields}, "status": "completed"})

    def historical_allocation(self, item, room):
        from app.schemas.room import AllocationResponse
        with Session(self.engine, expire_on_commit=False) as db:
            row = RoomAllocation(class_id=uuid.UUID(item["id"]), room_id=uuid.UUID(room["id"]),
                                 study_pattern=item["study_pattern"], shift_code=item["shift_code"])
            db.add(row); db.commit()
            return AllocationResponse.model_validate(row).model_dump(mode="json")

    def prepare_one_confirmed_session(self, class_id, course_id, teacher=None, room=None):
        """Give an ongoing class one real taught session before testing completion."""
        with Session(self.engine) as db:
            db.get(Course, uuid.UUID(course_id)).total_sessions = 1
            db.get(EnglishClass, uuid.UUID(class_id)).total_sessions_snapshot = 1
            db.commit()
        if teacher is None:
            with Session(self.engine) as db:
                assignment = db.scalar(select(TeacherAssignment).where(TeacherAssignment.class_id == uuid.UUID(class_id), TeacherAssignment.status == "active"))
                if assignment is not None:
                    teacher = assignment.teacher
        if teacher is None:
            teacher = self.add_user("teacher", "active")
            assignment = self.client.post("/admin/teacher-assignments", headers=self.headers, json={
                "class_id": class_id, "teacher_id": str(teacher.id),
            })
            self.assertEqual(assignment.status_code, 201, assignment.text)
        if room is None:
            room = self.client.post("/admin/rooms", headers=self.headers, json={
                "name": "Completion room " + uuid.uuid4().hex[:8], "capacity": 50,
            }).json()
        consultant = self.add_user("consultant", "active")
        with Session(self.engine) as db:
            english_class = db.get(EnglishClass, uuid.UUID(class_id))
            study_pattern, shift_code = english_class.study_pattern, english_class.shift_code
        session_day = self.past_class_day(study_pattern, 14)
        week_start = session_day - timedelta(days=session_day.weekday())
        with self.clock_before(session_day):
            planned = self.client.post("/scheduling/week", headers=self.auth(consultant), json={
                "week_start": week_start.isoformat(), "items": [{
                    "class_id": class_id, "session_date": session_day.isoformat(),
                    "shift_code": shift_code, "room_id": room["id"],
                }],
            })
        self.assertEqual(planned.status_code, 201, planned.text)
        session_id = planned.json()["items"][0]["id"]
        roster = self.client.get(f"/class-sessions/{session_id}/attendance", headers=self.auth(teacher))
        self.assertEqual(roster.status_code, 200, roster.text)
        for student in roster.json()["items"]:
            marked = self.client.put(f"/class-sessions/{session_id}/attendance/{student['student_id']}", headers=self.auth(teacher), json={"status": "present"})
            self.assertEqual(marked.status_code, 200, marked.text)
        confirmed = self.client.post(f"/class-sessions/{session_id}/confirm", headers=self.auth(teacher))
        self.assertEqual(confirmed.status_code, 200, confirmed.text)


class CourseTests(CourseTestCase):
    def test_description_create_read_update_clear_and_old_client_compatibility(self):
        description = "  Tieng Anh thieu nhi\nDong thu hai.\n  "
        course = self.create(description=description)
        path = f"/admin/courses/{course['id']}"
        self.assertEqual(course["description"], description)
        self.assertEqual(self.client.get(path, headers=self.headers).json()["description"], description)
        listing = self.client.get("/admin/courses", headers=self.headers).json()
        self.assertEqual(listing["items"][0]["description"], description)

        omitted = self.client.put(path, headers=self.headers, json=self.data)
        self.assertEqual(omitted.status_code, 200, omitted.text)
        self.assertEqual(omitted.json()["description"], description)
        updated = self.client.put(path, headers=self.headers, json={**self.data, "description": "<b>Plain text</b>\n**Not rendered**"})
        self.assertEqual(updated.status_code, 200, updated.text)
        self.assertEqual(updated.json()["description"], "<b>Plain text</b>\n**Not rendered**")
        with Session(self.engine) as db:
            self.assertEqual(db.get(Course, uuid.UUID(course["id"])).description, updated.json()["description"])
        for empty in (None, "", " \t\r\n "):
            with self.subTest(empty=empty):
                self.assertIsNone(self.create(description=empty)["description"])
                self.client.put(path, headers=self.headers, json={**self.data, "description": "Has content"})
                cleared = self.client.put(path, headers=self.headers, json={**self.data, "description": empty})
                self.assertEqual(cleared.status_code, 200, cleared.text)
                self.assertIsNone(cleared.json()["description"])
                self.assertIsNone(self.client.get(path, headers=self.headers).json()["description"])

    def test_description_limits_unicode_types_and_no_silent_truncation(self):
        description = "\u1ebf" * 999 + "\n"
        course = self.create(description=description)
        self.assertEqual(course["description"], description)
        path = f"/admin/courses/{course['id']}"
        for value in ("x" * 1001, "x" * 1000 + " ", " " * 1001, 123, True, [], {}, "null\x00character"):
            with self.subTest(value_type=type(value).__name__, length=len(value) if isinstance(value, str) else None):
                for method, url in (("POST", "/admin/courses"), ("PUT", path)):
                    response = self.client.request(method, url, headers=self.headers, json={**self.data, "description": value})
                    self.assertEqual(response.status_code, 422, response.text)
                    self.assertTrue(any(error["loc"][-1] == "description" for error in response.json()["detail"]))
        self.assertEqual(self.client.get(path, headers=self.headers).json()["description"], description)

    def test_description_update_preserves_course_fields_and_linked_class_snapshots(self):
        course = self.create()
        class_id = uuid.uuid4()
        with self.engine.begin() as connection:
            connection.execute(self.classes.insert().values(
                id=class_id, course_id=uuid.UUID(course["id"]), name="Linked historical class",
                min_students=5, max_students=15, study_pattern="246", shift_code="evening_1",
                status="ongoing", total_sessions_snapshot=24, passing_score_snapshot=Decimal("7.00"),
            ))
            class_before = dict(connection.execute(select(self.classes).where(self.classes.c.id == class_id)).mappings().one())
        updated = self.client.put(f"/admin/courses/{course['id']}", headers=self.headers,
                                  json={**self.data, "description": "Description only"})
        self.assertEqual(updated.status_code, 200, updated.text)
        for field in ("id", "name", "program", "duration_months", "standard_tuition", "total_sessions", "passing_score", "status", "created_at"):
            self.assertEqual(updated.json()[field], course[field], field)
        with self.engine.connect() as connection:
            self.assertEqual(dict(connection.execute(select(self.classes).where(self.classes.c.id == class_id)).mappings().one()), class_before)

    def test_description_migration_preserves_legacy_data_and_rejects_lossy_downgrade(self):
        course = self.create(status="inactive")
        class_id = uuid.uuid4()
        with self.engine.begin() as connection:
            connection.execute(self.classes.insert().values(
                id=class_id, course_id=uuid.UUID(course["id"]), name="Legacy linked class",
                min_students=5, max_students=15, study_pattern="246", shift_code="evening_1",
                total_sessions_snapshot=24, passing_score_snapshot=Decimal("7.00"),
            ))
            before = dict(connection.execute(select(self.classes).where(self.classes.c.id == class_id)).mappings().one())
        migration = load_migration("c04e9a3b7d82_add_course_description.py")
        with self.engine.begin() as connection, Operations.context(MigrationContext.configure(connection)):
            # Only the disposable test schema/database is downgraded and upgraded.
            migration.downgrade()
            self.assertNotIn("description", {col["name"] for col in inspect(connection).get_columns("courses")})
            migration.upgrade()
            columns = {col["name"]: col for col in inspect(connection).get_columns("courses")}
            self.assertIsInstance(columns["description"]["type"], Text)
            self.assertTrue(columns["description"]["nullable"])
            self.assertIsNone(columns["description"]["default"])
            self.assertEqual(dict(connection.execute(select(self.classes).where(self.classes.c.id == class_id)).mappings().one()), before)
        restored = self.client.get(f"/admin/courses/{course['id']}", headers=self.headers)
        self.assertEqual(restored.status_code, 200, restored.text)
        self.assertEqual(restored.json(), course)
        with self.engine.begin() as connection:
            connection.execute(Course.__table__.update().values(description="Keep this description"))
        with self.engine.begin() as connection, Operations.context(MigrationContext.configure(connection)):
            with self.assertRaisesRegex(RuntimeError, "descriptions exist"):
                migration.downgrade()
        self.assertEqual(self.client.get(f"/admin/courses/{course['id']}", headers=self.headers).json()["description"], "Keep this description")

    def test_crud_and_soft_delete_preserves_class_reference(self):
        course = self.create(name="  IELTS Foundation  ")
        path = f"/admin/courses/{course['id']}"
        self.assertEqual(course["name"], "IELTS Foundation")
        self.assertEqual(course["standard_tuition"], "2500000.50")
        self.assertEqual(course["total_sessions"], 24)
        self.assertEqual(Decimal(course["passing_score"]), Decimal("7.00"))
        self.assertNotIn("deleted_at", course)
        self.assertEqual(self.client.get(path, headers=self.headers).json(), course)
        response = self.client.put(path, headers=self.headers, json={
            **self.data, "status": "inactive", "duration_months": 6,
            "total_sessions": 30, "passing_score": "7.50",
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["duration_months"], 6)
        self.assertEqual(response.json()["total_sessions"], 30)
        self.assertEqual(Decimal(response.json()["passing_score"]), Decimal("7.50"))
        with self.engine.begin() as connection:
            connection.execute(self.classes.insert().values(
                id=uuid.uuid4(), course_id=uuid.UUID(course["id"]), name="Referenced class",
                min_students=5, max_students=15, study_pattern="246", shift_code="evening_1",
            ))
        response = self.client.delete(path, headers=self.headers)
        self.assertEqual(response.status_code, 204)
        self.assertEqual(response.content, b"")
        self.assertEqual(self.client.get("/admin/courses", headers=self.headers).json(), {"items": [], "total": 0})
        for method in ("get", "put", "delete"):
            response = self.client.request(method, path, headers=self.headers, **({"json": self.data} if method == "put" else {}))
            self.assertEqual(response.status_code, 404)
        with Session(self.engine) as db:
            saved = db.get(Course, uuid.UUID(course["id"]))
            self.assertIsNotNone(saved.deleted_at)
            self.assertEqual(saved.status, "inactive")
            self.assertEqual(db.scalar(select(self.classes.c.course_id)), saved.id)

    def test_search_status_pagination_and_literal_wildcards(self):
        first = self.create()
        second = self.create(name="Conversation", program="General English", status="inactive")
        third = self.create(name="100% English_A")
        for params, expected in [
            ({"q": "foundation"}, [first["id"]]),
            ({"q": " GENERAL "}, [second["id"]]),
            ({"status": "inactive"}, [second["id"]]),
            ({"q": "foundation", "status": "inactive"}, []),
            ({"q": "' OR 1=1 --"}, []),
        ]:
            response = self.client.get("/admin/courses", headers=self.headers, params=params)
            self.assertEqual(response.status_code, 200)
            self.assertEqual([c["id"] for c in response.json()["items"]], expected)
        for term in ("%", "_"):
            response = self.client.get("/admin/courses", headers=self.headers, params={"q": term})
            self.assertEqual(response.json()["total"], 1)
        pages = [self.client.get("/admin/courses", headers=self.headers, params={"limit": 1, "offset": i}).json() for i in range(3)]
        self.assertEqual(len({page["items"][0]["id"] for page in pages}), 3)
        self.assertTrue(all(page["total"] == 3 for page in pages))

        # Reuse these same rows to exercise ties and ordering before LIMIT/OFFSET.
        with Session(self.engine) as db:
            for course, name, day in ((first, "Same name", 1), (second, "Other name", 1), (third, "Same name", 2)):
                row = db.get(Course, uuid.UUID(course["id"]))
                row.name = name
                row.created_at = datetime(2020, 1, day, tzinfo=timezone.utc)
            db.commit()
        time_ties = sorted([first["id"], second["id"]])
        name_ties = sorted([first["id"], third["id"]])
        for sort_by, sort_order, expected in (
            ("created_at", "desc", [third["id"], *time_ties]),
            ("created_at", "asc", [*time_ties, third["id"]]),
            ("name", "asc", [second["id"], *name_ties]),
            ("name", "desc", [*name_ties, second["id"]]),
        ):
            with self.subTest(sort_by=sort_by, sort_order=sort_order):
                sorted_pages = [self.client.get("/admin/courses", headers=self.headers, params={
                    "sort_by": sort_by, "sort_order": sort_order, "limit": 1, "offset": offset,
                }) for offset in range(3)]
                self.assertTrue(all(page.status_code == 200 for page in sorted_pages))
                self.assertEqual([page.json()["items"][0]["id"] for page in sorted_pages], expected)
                self.assertTrue(all(page.json()["total"] == 3 for page in sorted_pages))
        filtered = self.client.get("/admin/courses", headers=self.headers, params={
            "q": "Same name", "status": "active", "sort_by": "created_at", "sort_order": "desc", "limit": 1, "offset": 1,
        })
        self.assertEqual(filtered.status_code, 200)
        self.assertEqual((filtered.json()["total"], filtered.json()["items"][0]["id"]), (2, first["id"]))

    def test_validation_for_create_and_update(self):
        course = self.create()
        invalid = [
            {"name": "   "}, {"name": "x" * 151}, {"program": "\t"}, {"program": "x" * 101},
            {"duration_months": 0}, {"duration_months": 121}, {"duration_months": 1.5}, {"duration_months": True},
            {"standard_tuition": "-1"}, {"standard_tuition": "NaN"}, {"standard_tuition": "Infinity"},
            {"standard_tuition": "1000000000000"}, {"standard_tuition": "1.001"},
            {"total_sessions": 0}, {"total_sessions": -1}, {"total_sessions": 1.5}, {"total_sessions": True},
            {"passing_score": -0.01}, {"passing_score": 10.01}, {"passing_score": "NaN"},
            {"passing_score": "Infinity"}, {"passing_score": "1.001"},
            {"status": "pending"}, {"status": None}, {"name": None},
            {"id": str(uuid.uuid4())}, {"deleted_at": "2026-01-01"},
        ]
        for values in invalid:
            with self.subTest(values=values):
                body = {**self.data, **values}
                for method, path in [("POST", "/admin/courses"), ("PUT", f"/admin/courses/{course['id']}")]:
                    self.assertEqual(self.client.request(method, path, headers=self.headers, json=body).status_code, 422)
        self.assertEqual(self.client.post("/admin/courses", headers=self.headers, json={}).status_code, 422)
        self.assertEqual(self.client.get(f"/admin/courses/{course['id']}", headers=self.headers).json()["name"], self.data["name"])
        self.create(standard_tuition="0", duration_months=120, total_sessions=1, passing_score="0")

    def test_legacy_course_without_outcome_configuration_remains_readable(self):
        with Session(self.engine, expire_on_commit=False) as db:
            course = Course(
                name="Legacy course", program="Legacy", duration_months=2,
                standard_tuition=Decimal("100000"), status="active",
            )
            db.add(course)
            db.commit()
            course_id = course.id
        response = self.client.get(f"/admin/courses/{course_id}", headers=self.headers)
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.json()["total_sessions"])
        self.assertIsNone(response.json()["passing_score"])
        self.assertIsNone(response.json()["description"])

    def test_query_validation_and_missing_ids(self):
        for params in ({"limit": 0}, {"limit": 101}, {"offset": -1}, {"status": "pending"}, {"q": "x" * 151},
                       {"sort_by": "duration_months"}, {"sort_order": "up"}):
            self.assertEqual(self.client.get("/admin/courses", params=params, headers=self.headers).status_code, 422)
        for course_id, expected in [(str(uuid.uuid4()), 404), ("invalid", 422)]:
            for method in ("GET", "PUT", "DELETE"):
                response = self.client.request(method, f"/admin/courses/{course_id}", headers=self.headers, **({"json": self.data} if method == "PUT" else {}))
                self.assertEqual(response.status_code, expected)

    def test_every_endpoint_requires_active_admin(self):
        course = self.create()
        path = f"/admin/courses/{course['id']}"
        expired = jwt.encode({"sub": str(self.admin.id), "type": "access", "iat": datetime.now(timezone.utc) - timedelta(hours=2), "exp": datetime.now(timezone.utc) - timedelta(hours=1)}, JWT_SECRET_KEY, algorithm="HS256")
        cases = [({}, 401), ({"Authorization": "Bearer invalid"}, 401), ({"Authorization": f"Bearer {expired}"}, 401)]
        for role, status in [("teacher", "active"), ("consultant", "active"), ("student", "active"), ("admin", "pending"), ("admin", "inactive")]:
            cases.append((self.role_headers(role, status), 403))
        for index, (headers, expected) in enumerate(cases):
            with self.subTest(case=index):
                for method, url in [("GET", "/admin/courses"), ("GET", path), ("POST", "/admin/courses"), ("PUT", path), ("DELETE", path)]:
                    response = self.client.request(method, url, headers=headers, **({"json": self.data} if method in ("POST", "PUT") else {}))
                    self.assertEqual(response.status_code, expected)
        self.assertEqual(self.client.get(path, headers=self.headers).status_code, 200)

    def test_migration_columns_and_database_constraints(self):
        inspector = inspect(self.engine)
        columns = inspector.get_columns("courses", schema=self.schema if self.postgres else None)
        self.assertEqual({c["name"] for c in columns}, set(Course.__table__.columns.keys()))
        for values in (
            {"name": " "}, {"program": " "}, {"duration_months": 0},
            {"standard_tuition": -1}, {"total_sessions": 0},
            {"passing_score": Decimal("10.01")}, {"status": "pending"},
            {"description": "x" * 1001},
        ):
            with self.subTest(values=values), Session(self.engine) as db:
                db.add(Course(**{**self.data, **values}))
                with self.assertRaises(IntegrityError):
                    db.commit()

    def test_migration_downgrade_and_upgrade_on_empty_temporary_database(self):
        temporary = create_engine("sqlite://")
        self.addCleanup(temporary.dispose)
        with temporary.begin() as connection:
            with Operations.context(MigrationContext.configure(connection)):
                migration = load_migration()
                migration.upgrade()
                self.assertIn("courses", inspect(connection).get_table_names())
                migration.downgrade()
                self.assertNotIn("courses", inspect(connection).get_table_names())
                migration.upgrade()
                self.assertIn("courses", inspect(connection).get_table_names())

    def test_outcome_migration_preserves_legacy_nulls_and_downgrades(self):
        temporary = create_engine("sqlite://")
        self.addCleanup(temporary.dispose)
        chain = (
            "a482c7e910bd_create_courses_table.py",
            "b715da809e23_create_english_classes.py",
            "c926e4f310ab_create_rooms_allocations.py",
            "d037f5a421bc_create_teacher_assignments.py",
            "e148a6b532cd_create_registrations_enrollments.py",
            "f259b7c643de_create_class_sessions.py",
            "a36c8e9d104f_create_attendance.py",
            "b47d9f6e205a_create_learning_results.py",
        )
        with temporary.begin() as connection, Operations.context(MigrationContext.configure(connection)):
            User.__table__.create(connection)
            for filename in chain:
                load_migration(filename).upgrade()
            course_id = uuid.uuid4()
            connection.exec_driver_sql(
                "INSERT INTO courses (id, name, program, duration_months, standard_tuition, status) VALUES (?, ?, ?, ?, ?, ?)",
                (course_id.hex, "Legacy", "Legacy", 1, 1000, "active"),
            )
            migration = load_migration("d92c4a7b1e63_add_course_outcomes.py")
            migration.upgrade()
            row = connection.exec_driver_sql(
                "SELECT total_sessions, passing_score FROM courses WHERE id = ?", (course_id.hex,),
            ).one()
            self.assertIsNone(row.total_sessions)
            self.assertIsNone(row.passing_score)
            self.assertIn("passing_score_snapshot", {
                column["name"] for column in inspect(connection).get_columns("english_classes")
            })
            migration.downgrade()
            self.assertNotIn("passing_score", {
                column["name"] for column in inspect(connection).get_columns("courses")
            })


class CourseConfigurationTests(CourseTestCase):
    def test_admin_creates_normalized_code_and_capacity_without_schedule(self):
        course = self.create(code="  i e l t s\t ", default_min_students=8, default_max_students=25)
        self.assertEqual(course["code"], "IELTS")
        self.assertNotIn("schedule_options", course)
        self.assertEqual(course["default_min_students"], 8)
        self.assertEqual(course["default_max_students"], 25)
        self.assertEqual(self.client.get(f"/admin/courses/{course['id']}", headers=self.headers).json(), course)
        self.assertEqual(self.client.get("/admin/courses", headers=self.headers, params={"q": "IELTS"}).json()["items"], [course])

    def test_removed_schedule_options_is_rejected_on_create_and_update(self):
        course = self.create()
        for value in (None, [], [{"study_pattern": "246", "shift_code": "evening_1"}]):
            for method, path in (("POST", "/admin/courses"), ("PUT", f"/admin/courses/{course['id']}")):
                with self.subTest(value=value, method=method):
                    response = self.client.request(method, path, headers=self.headers,
                                                   json={**self.data, "schedule_options": value})
                    self.assertEqual(response.status_code, 422, response.text)
        self.assertEqual(self.client.get(f"/admin/courses/{course['id']}", headers=self.headers).json(), course)
        self.assertNotIn("schedule_options", self.client.get("/admin/courses", headers=self.headers).json()["items"][0])
        schemas = self.client.get("/openapi.json").json()["components"]["schemas"]
        for name in ("CourseInput", "CourseUpdate", "CourseResponse"):
            self.assertNotIn("schedule_options", schemas[name]["properties"])

    def test_duplicate_codes_conflict_on_create_update_and_after_soft_delete(self):
        first = self.create(code="IELTS")
        second = self.create(code="TOEIC")
        duplicate = {**self.data, "code": "  i e l t s "}
        self.assertEqual(self.client.post("/admin/courses", headers=self.headers, json=duplicate).status_code, 409)
        updated = self.client.put(f"/admin/courses/{second['id']}", headers=self.headers, json=duplicate)
        self.assertEqual(updated.status_code, 409, updated.text)
        self.assertEqual(self.client.get(f"/admin/courses/{second['id']}", headers=self.headers).json(), second)
        self.assertEqual(self.client.delete(f"/admin/courses/{first['id']}", headers=self.headers).status_code, 204)
        self.assertEqual(self.client.post("/admin/courses", headers=self.headers, json=duplicate).status_code, 409)

    def test_create_requires_code_and_positive_integer_capacity(self):
        for field in ("code", "default_min_students", "default_max_students"):
            body = {key: value for key, value in self.data.items() if key != field}
            with self.subTest(missing=field):
                self.assertEqual(self.client.post("/admin/courses", headers=self.headers, json=body).status_code, 422)
        invalid = [{"code": value} for value in (None, " ", "x" * 51, "ABC!", "TIẾNGVIỆT", 123)]
        invalid += [{field: value} for field in ("default_min_students", "default_max_students")
                    for value in (None, 0, -1, True, 1.5, "10", 2147483648)]
        invalid.append({"default_min_students": 21, "default_max_students": 20})
        for values in invalid:
            with self.subTest(values=values):
                self.assertEqual(self.client.post("/admin/courses", headers=self.headers, json={**self.data, **values}).status_code, 422)

    def test_update_configuration_preserves_existing_class(self):
        course = self.create()
        with self.engine.begin() as c:
            c.execute(self.classes.insert().values(id=uuid.uuid4(), course_id=uuid.UUID(course["id"]), name="Existing class",
                      min_students=5, max_students=15, study_pattern="357", shift_code="evening_2"))
            before = dict(c.execute(select(self.classes)).mappings().one())
        response = self.client.put(f"/admin/courses/{course['id']}", headers=self.headers, json={
            **self.data, "code": " giaotiep ", "default_min_students": 10, "default_max_students": 30,
        })
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["code"], "GIAOTIEP")
        self.assertEqual(response.json()["default_max_students"], 30)
        with self.engine.connect() as c:
            self.assertEqual(dict(c.execute(select(self.classes)).mappings().one()), before)

    def test_old_update_preserves_configuration_and_partial_capacity_uses_current_value(self):
        course = self.create(code="IELTS")
        path = f"/admin/courses/{course['id']}"
        old = {k: v for k, v in self.data.items() if k not in {
            "code", "default_min_students", "default_max_students"}}
        self.assertEqual(self.client.put(path, headers=self.headers, json=old).json(), course)
        self.assertEqual(self.client.put(path, headers=self.headers, json={**old, "default_min_students": 21}).status_code, 422)
        self.assertEqual(self.client.get(path, headers=self.headers).json(), course)
        for field in ("code", "default_min_students", "default_max_students"):
            with self.subTest(field=field):
                self.assertEqual(self.client.put(path, headers=self.headers, json={**old, field: None}).status_code, 422)

    def test_only_admin_can_create_or_update_configuration(self):
        course = self.create()
        for role in ("consultant", "teacher", "student"):
            headers = self.role_headers(role, "active")
            for method, path in (("POST", "/admin/courses"), ("PUT", f"/admin/courses/{course['id']}")):
                with self.subTest(role=role, method=method):
                    self.assertEqual(self.client.request(method, path, headers=headers, json=self.data).status_code, 403)
        self.assertEqual(self.client.get(f"/admin/courses/{course['id']}", headers=self.headers).json(), course)

    def test_legacy_configuration_remains_null_and_old_updates_still_work(self):
        old = {k: v for k, v in self.data.items() if k not in {
            "code", "default_min_students", "default_max_students"}}
        with Session(self.engine, expire_on_commit=False) as db:
            course = Course(**old)
            db.add(course)
            db.commit()
            course_id = str(course.id)
        path = f"/admin/courses/{course_id}"
        for response in (self.client.get(path, headers=self.headers), self.client.put(path, headers=self.headers, json=old)):
            self.assertEqual(response.status_code, 200, response.text)
            for field in ("code", "default_min_students", "default_max_students"):
                self.assertIsNone(response.json()[field])
        self.assertEqual(self.client.get("/admin/courses", headers=self.headers).json()["total"], 1)

    @unittest.skipUnless(os.getenv("STAFF_TEST_POSTGRES") == "1", "PostgreSQL migration/constraints")
    def test_postgres_removal_preserves_legacy_and_configured_courses_and_class(self):
        migration = load_migration("f3a8b6d204ce_remove_course_schedule_options.py")
        course = self.create(code="IELTS", default_min_students=8, default_max_students=25)
        old = {k: v for k, v in self.data.items() if k not in {"code", "default_min_students", "default_max_students"}}
        with self.engine.begin() as c:
            c.execute(Course.__table__.insert().values(**old))
            c.execute(self.classes.insert().values(id=uuid.uuid4(), course_id=uuid.UUID(course["id"]), name="Keep class",
                      min_students=5, max_students=20, study_pattern="246", shift_code="evening_1"))
        with self.engine.begin() as c, Operations.context(MigrationContext.configure(c)):
            before = [dict(row) for row in c.execute(select(Course.__table__).order_by(Course.id)).mappings()]
            class_before = dict(c.execute(select(self.classes)).mappings().one())
            migration.downgrade()
            column = next(col for col in inspect(c).get_columns("courses") if col["name"] == "schedule_options")
            self.assertTrue(column["nullable"])
            self.assertIsNone(column["default"])
            # Exercise both permitted old states: SQL NULL and an empty JSON list.
            c.execute(text("UPDATE courses SET schedule_options='[]' WHERE code IS NOT NULL"))
            migration.upgrade()
            self.assertNotIn("schedule_options", {col["name"] for col in inspect(c).get_columns("courses")})
            self.assertEqual([dict(row) for row in c.execute(select(Course.__table__).order_by(Course.id)).mappings()], before)
            self.assertEqual(dict(c.execute(select(self.classes)).mappings().one()), class_before)
        self.assertEqual(self.client.get(f"/admin/courses/{course['id']}", headers=self.headers).status_code, 200)

    @unittest.skipUnless(os.getenv("STAFF_TEST_POSTGRES") == "1", "PostgreSQL migration guard")
    def test_postgres_removal_stops_before_discarding_saved_selections(self):
        migration = load_migration("f3a8b6d204ce_remove_course_schedule_options.py")
        self.create()
        with self.engine.begin() as c, Operations.context(MigrationContext.configure(c)):
            migration.downgrade()
            c.execute(text("UPDATE courses SET schedule_options='[{\"study_pattern\":\"246\",\"shift_code\":\"evening_1\"}]'"))
            before = c.execute(text("SELECT schedule_options FROM courses")).scalar_one()
            with self.assertRaisesRegex(RuntimeError, "saved selections exist"):
                migration.upgrade()
            self.assertIn("schedule_options", {col["name"] for col in inspect(c).get_columns("courses")})
            self.assertEqual(c.execute(text("SELECT schedule_options FROM courses")).scalar_one(), before)
            c.execute(text("UPDATE courses SET schedule_options=NULL"))
            migration.upgrade()

    @unittest.skipUnless(os.getenv("STAFF_TEST_POSTGRES") == "1", "PostgreSQL database constraints")
    def test_postgres_constraints_reject_invalid_direct_writes(self):
        invalid = [{"code": "lower"}, {"code": "ABC!"}, {"default_min_students": 0},
                   {"default_min_students": None}, {"default_max_students": 4}]
        for values in invalid:
            with self.subTest(values=values), Session(self.engine) as db:
                db.add(Course(**{**self.data, **values}))
                with self.assertRaises(IntegrityError):
                    db.commit()


if __name__ == "__main__":
    unittest.main()
