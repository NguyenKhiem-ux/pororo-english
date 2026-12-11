import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, time, timedelta, timezone
from threading import Barrier

from alembic.migration import MigrationContext
from alembic.operations import Operations
from fastapi.testclient import TestClient
from sqlalchemy import delete, inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from test_courses import CourseTestCase, load_migration

from app.main import app
from app.models.class_session import ClassSession
from app.models.enrollment import Enrollment
from app.models.registration_request import RegistrationRequest
from app.models.user import User


class ClassSessionTests(CourseTestCase):
    def setUp(self):
        super().setUp()
        course = self.create()
        self.class_data = {
            "name": "IELTS Session A", "course_id": course["id"],
            "min_students": 1, "max_students": 20,
            "study_pattern": "246", "shift_code": "evening_1",
            "start_date": "2026-11-02", "end_date": "2026-11-14", "status": "pending",
        }
        self.english_class = self.class_fixture(course)
        self.teacher = self.add_user("teacher", "active")
        response = self.client.post("/admin/teacher-assignments", headers=self.headers, json={
            "class_id": self.english_class["id"], "teacher_id": str(self.teacher.id),
        })
        self.assertEqual(response.status_code, 201, response.text)
        self.assignment = response.json()
        response = self.client.post("/admin/rooms", headers=self.headers, json={
            "name": "Session Room " + uuid.uuid4().hex[:8], "capacity": 20, "status": "active",
        })
        self.assertEqual(response.status_code, 201, response.text)
        self.room = response.json()
        self.english_class = self.start_class_fixture(self.english_class, date(2026, 11, 2))
        self.class_data = {key: self.english_class[key] for key in self.class_data}

    def create_session(self, session_date="2026-11-02"):
        return self.schedule_fixture(self.english_class, self.room, date.fromisoformat(session_date))

    def enroll(self, student):
        with Session(self.engine) as db:
            request = RegistrationRequest(
                student_id=student.id,
                requested_class_id=uuid.UUID(self.english_class["id"]),
                status="approved",
                reviewed_by=self.admin.id,
                reviewed_at=datetime.now(timezone.utc),
            )
            db.add(request)
            db.flush()
            db.add(Enrollment(
                request_id=request.id,
                student_id=student.id,
                class_id=uuid.UUID(self.english_class["id"]),
                status="active",
            ))
            db.commit()

    def test_create_validate_status_and_preserve_history(self):
        response = self.create_session()
        self.assertEqual(response.status_code, 201, response.text)
        item = response.json()["items"][0]
        self.assertEqual((item["class_id"], item["room_id"], item["status"]), (self.english_class["id"], self.room["id"], "scheduled"))
        self.assertIsNone(item["room_allocation_id"])
        self.assertEqual(self.create_session().status_code, 409)
        cancelled = self.client.patch(f"/admin/class-sessions/{item['id']}/status", headers=self.headers,
                                      json={"status": "cancelled", "reason": "Fixture lesson not held", "confirm_not_held": True})
        self.assertEqual(cancelled.status_code, 200, cancelled.text)
        replacement = self.create_session()
        self.assertEqual(replacement.status_code, 201, replacement.text)
        self.assertNotEqual(replacement.json()["items"][0]["id"], item["id"])
        self.assertEqual(self.client.get(f"/class-sessions/{item['id']}", headers=self.headers).json()["status"], "cancelled")

    def test_generate_is_idempotent_and_uses_class_pattern(self):
        for monday in (date(2026,11,2), date(2026,11,9)):
            with self.clock_before(monday):
                body = {"week_start": monday.isoformat(), "items": [{"class_id": self.english_class["id"], "room_id": self.room["id"], "session_date": (monday+timedelta(days=i)).isoformat(), "shift_code": "evening_1"} for i in (0,2,4)]}
                headers = self.role_headers("consultant", "active")
                response = self.client.post("/scheduling/week", headers=headers, json=body)
                self.assertEqual(response.status_code, 201, response.text)
                self.assertEqual(len(response.json()["items"]), 3)
                self.assertEqual(self.client.post("/scheduling/week", headers=headers, json=body).status_code, 409)
        rows = self.client.get("/class-sessions", headers=self.headers).json()
        self.assertEqual(rows["total"], 6)
        self.assertTrue(all(date.fromisoformat(row["session_date"]).weekday() in (0,2,4) for row in rows["items"]))
        self.assertEqual(self.client.post("/admin/class-sessions/generate", headers=self.headers, json={"class_id": self.english_class["id"]}).status_code, 410)

    def test_requires_dates_active_assignment_room_and_valid_input(self):
        pending = self.class_fixture({"id": self.english_class["course_id"]})
        self.assertEqual(self.schedule_fixture(pending, self.room, date(2026,11,2)).status_code, 409)
        headers = self.role_headers("consultant", "active")
        for body in ({}, {"week_start":"bad","items":[]}, {"week_start":"2026-11-02","items":[{"class_id":"bad","room_id":self.room["id"],"session_date":"2026-11-02","shift_code":"evening_1"}]},
                     {"week_start":"2026-11-02","items":[{"class_id":self.english_class["id"],"session_date":"2026-11-02","shift_code":"evening_1"}]}):
            self.assertEqual(self.client.post("/scheduling/week", headers=headers, json=body).status_code, 422)
        self.assertEqual(self.client.post(f"/admin/teacher-assignments/{self.assignment['id']}/cancel", headers=self.headers).status_code, 200)
        self.assertEqual(self.create_session().status_code, 409)
        self.assertEqual(self.client.get("/class-sessions", headers=self.headers).json()["total"], 0)

    def test_admin_teacher_student_visibility_and_rbac(self):
        item = self.create_session().json()["items"][0]
        student = self.add_user("student", "active")
        self.enroll(student)
        other_teacher = self.add_user("teacher", "active")
        other_student = self.add_user("student", "active")
        consultant = self.add_user("consultant", "active")

        self.assertEqual(self.client.get("/class-sessions").status_code, 401)
        self.assertEqual(self.client.get("/class-sessions", headers=self.auth(consultant)).status_code, 200)
        self.assertEqual(self.client.get("/class-sessions", headers=self.auth(self.teacher)).json()["total"], 1)
        self.assertEqual(self.client.get("/class-sessions", headers=self.auth(other_teacher)).json()["total"], 0)
        self.assertEqual(self.client.get("/class-sessions", headers=self.auth(student)).json()["total"], 1)
        self.assertEqual(self.client.get("/class-sessions", headers=self.auth(other_student)).json()["total"], 0)
        self.assertEqual(self.client.get(f"/class-sessions/{item['id']}", headers=self.auth(other_teacher)).status_code, 403)
        self.assertEqual(self.client.get(f"/class-sessions/{item['id']}", headers=self.auth(other_student)).status_code, 403)
        for user in (self.teacher, student, consultant):
            self.assertEqual(self.client.post("/admin/class-sessions", headers=self.auth(user), json={
                "class_id": self.english_class["id"], "session_date": "2026-11-04",
            }).status_code, 403)
            self.assertEqual(self.client.patch(
                f"/admin/class-sessions/{item['id']}/status",
                headers=self.auth(user), json={"status": "cancelled"},
            ).status_code, 403)

        filters = self.client.get("/class-sessions", headers=self.headers, params={
            "class_id": self.english_class["id"], "teacher_id": str(self.teacher.id),
            "student_id": str(student.id), "status": "scheduled",
            "date_from": "2026-11-01", "date_to": "2026-11-03", "limit": 1,
        }).json()
        self.assertEqual(filters["total"], 1)
        self.assertEqual(self.client.get("/class-sessions", headers=self.auth(self.teacher), params={
            "teacher_id": str(other_teacher.id),
        }).status_code, 403)
        self.assertEqual(self.client.get("/class-sessions", headers=self.headers, params={
            "date_from": "2026-11-03", "date_to": "2026-11-02",
        }).status_code, 422)

    def test_scheduled_sessions_protect_source_schedule(self):
        session = self.create_session().json()["items"][0]
        fields = ("name", "course_id", "min_students", "max_students", "study_pattern", "shift_code", "status")
        for change in ({"name":"Not allowed"}, {"study_pattern":"357"}, {"shift_code":"evening_2"}):
            self.assertEqual(self.client.put(f"/admin/classes/{self.english_class['id']}", headers=self.headers,
                                             json={**{k:self.english_class[k] for k in fields}, **change}).status_code, 409)
        self.assertEqual(self.client.post(f"/admin/teacher-assignments/{self.assignment['id']}/cancel", headers=self.headers).status_code, 409)
        other = self.client.post("/admin/rooms", headers=self.headers, json={"name":"Explicit replacement", "capacity":20}).json()
        allocation = self.historical_allocation(self.english_class, self.room)
        with Session(self.engine) as db:
            db.get(ClassSession, uuid.UUID(session["id"])).room_allocation_id = uuid.UUID(allocation["id"])
            db.commit()
        self.assertEqual(self.client.put(f"/admin/room-allocations/{allocation['id']}", headers=self.headers, json={"room_id":other["id"]}).status_code, 410)
        changed = self.client.patch(f"/admin/class-sessions/{session['id']}/room", headers=self.headers,
                                    json={"room_id":other["id"],"expected_room_id":self.room["id"],"reason":"Fixture room change"})
        self.assertEqual(changed.status_code, 200, changed.text)
        kept = self.client.get(f"/class-sessions/{session['id']}", headers=self.headers).json()
        self.assertEqual((kept["room_id"], kept["room_allocation_id"]), (other["id"], allocation["id"]))

    def test_database_constraints_and_migration_shape(self):
        item = self.create_session().json()["items"][0]
        columns = inspect(self.engine).get_columns("class_sessions", schema=self.schema if self.postgres else None)
        self.assertEqual({column["name"] for column in columns}, set(ClassSession.__table__.columns.keys()))
        class_columns = inspect(self.engine).get_columns("english_classes", schema=self.schema if self.postgres else None)
        self.assertTrue({"start_date", "end_date"}.issubset({column["name"] for column in class_columns}))
        with Session(self.engine) as db:
            duplicate = ClassSession(
                class_id=uuid.UUID(item["class_id"]),
                teacher_assignment_id=uuid.UUID(item["teacher_assignment_id"]),
                room_allocation_id=None,
                teacher_id=uuid.UUID(item["teacher_id"]),
                room_id=uuid.UUID(item["room_id"]),
                session_date=date.fromisoformat(item["session_date"]),
                shift_code="evening_1", start_time=time(18), end_time=time(19, 45), status="scheduled",
            )
            db.add(duplicate)
            with self.assertRaises(IntegrityError):
                db.commit()

    def test_concurrent_create_same_slot_postgres(self):
        if not self.postgres: self.skipTest("PostgreSQL required")
        barrier = Barrier(2)
        headers = self.role_headers("consultant", "active")
        body = {"week_start":"2026-11-02","items":[{"class_id":self.english_class["id"],"room_id":self.room["id"],"session_date":"2026-11-02","shift_code":"evening_1"}]}
        def create():
            with TestClient(app) as client:
                barrier.wait(timeout=10)
                return client.post("/scheduling/week", headers=headers, json=body).status_code
        with self.clock_before(date(2026,11,2)), ThreadPoolExecutor(max_workers=2) as executor:
            self.assertEqual(sorted(executor.map(lambda _:create(),range(2))), [201,409])
        self.assertEqual(self.client.get("/class-sessions", headers=self.headers).json()["total"], 1)

    def test_migration_upgrade_downgrade_on_empty_temporary_database(self):
        from sqlalchemy import create_engine

        temporary = create_engine("sqlite://")
        self.addCleanup(temporary.dispose)
        with temporary.begin() as connection, Operations.context(MigrationContext.configure(connection)):
            User.__table__.create(connection)
            for filename in (
                "a482c7e910bd_create_courses_table.py",
                "b715da809e23_create_english_classes.py",
                "c926e4f310ab_create_rooms_allocations.py",
                "d037f5a421bc_create_teacher_assignments.py",
                "e148a6b532cd_create_registrations_enrollments.py",
            ):
                load_migration(filename).upgrade()
            migration = load_migration("f259b7c643de_create_class_sessions.py")
            migration.upgrade()
            self.assertIn("class_sessions", inspect(connection).get_table_names())
            migration.downgrade()
            self.assertNotIn("class_sessions", inspect(connection).get_table_names())


if __name__ == "__main__":
    import unittest
    unittest.main()
