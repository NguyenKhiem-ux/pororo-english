import unittest
import uuid
from datetime import date, datetime, timedelta, timezone
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier, Event
from unittest.mock import patch

from alembic.migration import MigrationContext
from alembic.operations import Operations
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, delete, event, inspect, select
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

from test_courses import CourseTestCase, load_migration

from app.main import app
from app.models.course import Course
from app.models.english_class import EnglishClass
from app.models.enrollment import Enrollment
from app.models.registration_request import RegistrationRequest
from app.models.teacher_assignment import TeacherAssignment
from app.models.user import User


class ClassTests(CourseTestCase):
    def setUp(self):
        super().setUp()
        self.course = self.create()
        self.other_course = self.create(name="General English", program="English")
        self.class_data = {
            "name": "IELTS A1", "course_id": self.course["id"],
            "min_students": 5, "max_students": 20,
            "study_pattern": "246", "shift_code": "evening_1",
        }
        self.class_create_data = {key: self.class_data[key] for key in ("course_id", "study_pattern", "shift_code")}

    def create_class(self, **overrides):
        capacity = {key: overrides.pop(key) for key in ("min_students", "max_students") if key in overrides}
        response = self.client.post("/admin/classes", headers=self.headers, json={**self.class_create_data, **overrides})
        self.assertEqual(response.status_code, 201, response.text)
        item = response.json()
        if capacity:
            response = self.update(item, **capacity)
            self.assertEqual(response.status_code, 200, response.text)
            item = response.json()
        return item

    def update(self, item, *, start=False, **overrides):
        body = {key: item[key] for key in (*self.class_data.keys(), "status")}
        return self.client.put(f"/admin/classes/{item['id']}{'?action=start' if start else ''}", headers=self.headers, json={**body, **overrides})

    def test_crud_pending_with_fixed_class_identity(self):
        item = self.create_class()
        path = f"/admin/classes/{item['id']}"
        self.assertTrue(item["name"].startswith(self.course["code"] + "-246-C1-"))
        self.assertEqual(item["status"], "pending")
        self.assertEqual(item["course_name"], self.course["name"])
        self.assertEqual(self.client.get(path, headers=self.headers).json(), item)
        for changes in ({"name": "English A2"}, {"course_id": self.other_course["id"]}, {"study_pattern": "357"}, {"shift_code": "evening_2"}):
            self.assertEqual(self.update(item, **changes).status_code, 409)
        response = self.update(item, min_students=10, max_students=30)
        self.assertEqual(response.status_code, 200)
        changed = response.json()
        self.assertEqual(changed["course_name"], self.course["name"])
        self.assertEqual(changed["study_pattern"], "246")
        self.assertEqual(changed["shift_code"], "evening_1")
        self.assertEqual(changed["max_students"], 30)
        self.assertEqual(changed["created_at"], item["created_at"])
        self.assertEqual(self.client.delete(path, headers=self.headers).status_code, 409)
        self.assertEqual(self.client.post(path + "/cancel", headers=self.headers, json={"reason": "Class closure"}).status_code, 200)
        self.assertEqual(self.client.get(path, headers=self.headers).json()["status"], "cancelled")
        with Session(self.engine) as db:
            self.assertEqual(db.get(EnglishClass, uuid.UUID(item["id"])).status, "cancelled")

    def test_status_transitions_and_completed_immutable(self):
        item = self.create_class()
        self.assertEqual(self.update(item, status="completed").status_code, 409)
        teacher, _ = self.prepare_start(item)
        with patch("app.api.classes.current_time", return_value=datetime.combine(self.past_class_day("246", 28), datetime.min.time(), timezone.utc)):
            response = self.update(item, status="ongoing")
        self.assertEqual(response.status_code, 200)
        item = response.json()
        self.assertEqual(self.update(item, status="pending").status_code, 409)
        for changes in [{"course_id": self.other_course["id"]}, {"study_pattern": "357"}, {"shift_code": "evening_2"}]:
            self.assertEqual(self.update(item, **changes).status_code, 409)
        self.assertEqual(self.client.delete(f"/admin/classes/{item['id']}", headers=self.headers).status_code, 409)
        response = self.update(item, min_students=6, max_students=25)
        self.assertEqual(response.status_code, 200)
        self.prepare_one_confirmed_session(item["id"], self.course["id"], teacher=teacher)
        response = self.complete_fixture(response.json())
        self.assertEqual(response.status_code, 200)
        item = response.json()
        for status in ("pending", "ongoing", "completed"):
            self.assertEqual(self.update(item, status=status, name="Rejected").status_code, 409)
        self.assertEqual(self.client.delete(f"/admin/classes/{item['id']}", headers=self.headers).status_code, 409)
        self.assertEqual(self.client.get(f"/admin/classes/{item['id']}", headers=self.headers).json(), item)

    def test_inactive_deleted_and_missing_courses(self):
        item = self.create_class()
        missing_id = str(uuid.uuid4())
        self.assertEqual(self.client.post("/admin/classes", headers=self.headers, json={**self.class_create_data, "course_id": missing_id}).status_code, 404)
        self.assertEqual(self.update(item, course_id=missing_id).status_code, 409)
        with Session(self.engine) as db:
            db.get(Course, uuid.UUID(self.other_course["id"])).status = "inactive"
            db.commit()
        for deleted in (False, True):
            if deleted:
                self.assertEqual(self.client.delete(f"/admin/courses/{self.other_course['id']}", headers=self.headers).status_code, 204)
            self.assertEqual(self.client.post("/admin/classes", headers=self.headers, json={**self.class_create_data, "course_id": self.other_course["id"]}).status_code, 409)
            self.assertEqual(self.update(item, course_id=self.other_course["id"]).status_code, 409)
        # Existing classes retain their names/history after course soft deletion.
        self.assertEqual(self.client.delete(f"/admin/courses/{self.course['id']}", headers=self.headers).status_code, 204)
        self.assertEqual(self.client.get(f"/admin/classes/{item['id']}", headers=self.headers).json()["course_name"], self.course["name"])
        self.assertEqual(self.update(item, max_students=25).status_code, 200)

    def test_validation(self):
        item = self.create_class()
        invalid = [
            {"name": " \t"}, {"name": "x" * 151}, {"name": None},
            {"course_id": "invalid"}, {"min_students": 0}, {"min_students": -1},
            {"min_students": True}, {"max_students": False}, {"min_students": 2.5}, {"max_students": "20"},
            {"min_students": 30, "max_students": 20}, {"max_students": 0}, {"max_students": 2147483648},
            {"study_pattern": "247"}, {"study_pattern": 246}, {"shift_code": "morning"},
            {"status": "invalid"}, {"id": str(uuid.uuid4())}, {"created_at": "2026-01-01"},
        ]
        for changes in invalid:
            with self.subTest(changes=changes):
                response = self.client.post("/admin/classes", headers=self.headers, json={**self.class_create_data, **changes})
                self.assertEqual(response.status_code, 422)
                self.assertEqual(self.update(item, **changes).status_code, 422)
        for status in ("ongoing", "completed"):
            self.assertEqual(self.client.post("/admin/classes", headers=self.headers, json={**self.class_data, "status": status}).status_code, 422)
        self.assertEqual(self.client.post("/admin/classes", headers=self.headers, json={}).status_code, 422)
        self.assertEqual(self.client.put(f"/admin/classes/{item['id']}", headers=self.headers, json=self.class_data).status_code, 422)
        self.create_class(min_students=1, max_students=1)

    def test_search_filter_sort_pagination(self):
        first = self.create_class()
        second = self.create_class(course_id=self.other_course["id"])
        self.prepare_start(second)
        self.assertEqual(self.update(second, status="ongoing").status_code, 200)
        with Session(self.engine) as db:
            db.add(EnglishClass(name="100%_English", course_id=uuid.UUID(self.course["id"]), min_students=5,
                               max_students=20, study_pattern="246", shift_code="evening_1"))
            db.commit()
        for params, expected in [
            ({"q": f" {first['name']} "}, [first["id"]]),
            ({"course_id": self.other_course["id"]}, [second["id"]]),
            ({"status": "ongoing"}, [second["id"]]),
            ({"q": first["name"], "status": "ongoing"}, []),
            ({"q": "' OR 1=1 --"}, []),
        ]:
            response = self.client.get("/admin/classes", headers=self.headers, params=params)
            self.assertEqual(response.status_code, 200)
            self.assertEqual([c["id"] for c in response.json()["items"]], expected)
        for term in ("%", "_"):
            self.assertEqual(self.client.get("/admin/classes", headers=self.headers, params={"q": term}).json()["total"], 1)
        for order in ("asc", "desc"):
            data = self.client.get("/admin/classes", headers=self.headers, params={"sort_by": "name", "sort_order": order}).json()
            names = [c["name"] for c in data["items"]]
            self.assertEqual(names, sorted(names, reverse=order == "desc"))
        pages = [self.client.get("/admin/classes", headers=self.headers, params={"limit": 1, "offset": i}).json() for i in range(3)]
        self.assertEqual(len({page["items"][0]["id"] for page in pages}), 3)
        self.assertTrue(all(page["total"] == 3 for page in pages))
        first_row = next(page["items"][0] for page in pages if page["items"][0]["id"] == first["id"])
        self.assertEqual(first_row["active_students"], 0)

    def test_missing_ids_and_invalid_queries(self):
        for class_id, code in [(str(uuid.uuid4()), 404), ("bad-id", 422)]:
            path = f"/admin/classes/{class_id}"
            for method in ("GET", "PUT", "DELETE"):
                response = self.client.request(method, path, headers=self.headers, **({"json": {**self.class_data, "status": "pending"}} if method == "PUT" else {}))
                self.assertEqual(response.status_code, code)
        for params in ({"limit": 101}, {"limit": 0}, {"offset": -1}, {"course_id": "bad"}, {"status": "bad"}, {"sort_by": "password_hash"}, {"sort_order": "bad"}, {"q": "x" * 151}):
            self.assertEqual(self.client.get("/admin/classes", headers=self.headers, params=params).status_code, 422)

    def test_all_endpoints_require_active_admin(self):
        item = self.create_class()
        path = f"/admin/classes/{item['id']}"
        cases = [({}, 401), ({"Authorization": "Bearer invalid"}, 401)]
        for role, status in [("student", "active"), ("teacher", "active"), ("consultant", "active"), ("admin", "pending"), ("admin", "inactive")]:
            cases.append((self.role_headers(role, status), 403))
        for index, (headers, code) in enumerate(cases):
            with self.subTest(case=index):
                for method, url in [("GET", "/admin/classes"), ("GET", path), ("POST", "/admin/classes"), ("PUT", path), ("DELETE", path)]:
                    response = self.client.request(method, url, headers=headers, **({"json": {**self.class_data, "status": "pending"}} if method in ("POST", "PUT") else {}))
                    self.assertEqual(response.status_code, code)
        self.assertEqual(self.client.get(path, headers=self.headers).json(), item)

    def test_database_fk_constraints_and_migration_columns(self):
        columns = inspect(self.engine).get_columns("english_classes", schema=self.schema if self.postgres else None)
        self.assertEqual({c["name"] for c in columns}, set(EnglishClass.__table__.columns.keys()))
        for changes in [{"course_id": uuid.uuid4()}, {"name": " "}, {"min_students": 0}, {"max_students": 2}, {"study_pattern": "bad"}, {"shift_code": "bad"}, {"status": "bad"}]:
            with self.subTest(changes=changes), Session(self.engine) as db:
                data = {**self.class_data, "course_id": uuid.UUID(self.course["id"]), **changes}
                db.add(EnglishClass(**data))
                with self.assertRaises(IntegrityError):
                    db.commit()
        self.create_class()
        with Session(self.engine) as db:
            with self.assertRaises(IntegrityError):
                db.execute(delete(Course).where(Course.id == uuid.UUID(self.course["id"])))
                db.commit()

    def test_database_write_errors_are_sanitized_and_rolled_back(self):
        for error, code in [(IntegrityError("private sql", {}, Exception("private details")), 409), (OperationalError("private sql", {}, Exception("private details")), 503)]:
            with patch.object(Session, "commit", side_effect=error):
                response = self.client.post("/admin/classes", headers=self.headers, json=self.class_create_data)
            self.assertEqual(response.status_code, code)
            self.assertNotIn("private", response.text)
            self.assertEqual(self.client.get("/admin/classes", headers=self.headers).json()["total"], 0)
        self.create_class()

    def test_class_migration_downgrade_upgrade_in_temporary_database(self):
        temporary = create_engine("sqlite://")
        self.addCleanup(temporary.dispose)
        with temporary.begin() as connection, Operations.context(MigrationContext.configure(connection)):
            load_migration().upgrade()
            migration = load_migration("b715da809e23_create_english_classes.py")
            migration.upgrade()
            migration.downgrade()
            self.assertNotIn("english_classes", inspect(connection).get_table_names())
            self.assertIn("courses", inspect(connection).get_table_names())
            migration.upgrade()
            self.assertIn("english_classes", inspect(connection).get_table_names())

    def test_concurrent_start_and_delete_on_postgres(self):
        if not self.postgres:
            self.skipTest("PostgreSQL required for row-lock concurrency")
        item = self.create_class()
        self.prepare_start(item)
        barrier = Barrier(2)
        path = f"/admin/classes/{item['id']}"

        def request(method):
            with TestClient(app) as client:
                barrier.wait(timeout=10)
                return client.request(method, path, headers=self.headers, **({"json": {**{key: item[key] for key in self.class_data}, "status": "ongoing"}} if method == "PUT" else {})).status_code

        with ThreadPoolExecutor(max_workers=2) as executor:
            update_status, delete_status = list(executor.map(request, ["PUT", "DELETE"]))
        self.assertEqual((update_status, delete_status), (200, 409))

    def test_start_rejects_insufficient_active_enrollments_without_mutating_class(self):
        item = self.create_class(min_students=2)
        self.assign_teacher(item)
        enrollment_ids = self.enroll_students(item, 2)
        cancelled = self.client.post(f"/staff/enrollments/{enrollment_ids[0]}/cancel", headers=self.headers)
        # Cancellation route is shared by Admin/Consultant, and cancelled enrollments must not count.
        self.assertEqual(cancelled.status_code, 200, cancelled.text)
        other = self.create_class()
        self.enroll_students(other, 2)
        listing = self.client.get("/admin/classes", headers=self.headers)
        self.assertEqual(listing.status_code, 200, listing.text)
        counts = {row["id"]: row["active_students"] for row in listing.json()["items"]}
        self.assertEqual((counts[item["id"]], counts[other["id"]]), (1, 2))
        for start in (False, True):
            response = self.update(item, start=start, status="ongoing")
            self.assertEqual(response.status_code, 409)
            self.assertEqual(response.json()["detail"], "Lớp chưa đủ sĩ số tối thiểu: hiện có 1/2 học viên.")
            self.assertEqual(self.client.get(f"/admin/classes/{item['id']}", headers=self.headers).json(), item)
        response = self.update(item, start=True, status="ongoing", min_students=1)
        self.assertEqual(response.status_code, 409)
        self.assertEqual(self.client.get(f"/admin/classes/{item['id']}", headers=self.headers).json(), item)

    def test_start_requires_effective_assignment_and_active_teacher(self):
        item = self.create_class(min_students=1)
        self.enroll_students(item, 1)
        response = self.update(item, status="ongoing")
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["detail"], "Lớp chưa được phân công giáo viên hợp lệ.")
        teacher, assignment = self.assign_teacher(item)
        cancelled = self.client.post(f"/admin/teacher-assignments/{assignment['id']}/cancel", headers=self.headers)
        self.assertEqual(cancelled.status_code, 200)
        self.assertEqual(self.update(item, start=True, status="ongoing").status_code, 409)
        teacher, _ = self.assign_teacher(item)
        for attribute, value in (("status", "inactive"), ("role", "student")):
            with Session(self.engine) as db:
                db.execute(select(EnglishClass).where(EnglishClass.id == uuid.UUID(item["id"])).with_for_update(of=EnglishClass))
                actor = db.get(User, teacher.id)
                actor.status, actor.role = "active", "teacher"
                setattr(actor, attribute, value)
                db.commit()
            self.assertEqual(self.update(item, status="ongoing").status_code, 409)
        with Session(self.engine) as db:
            actor = db.get(User, teacher.id)
            actor.status, actor.role = "active", "teacher"
            active_assignment = db.scalar(select(TeacherAssignment).where(TeacherAssignment.class_id == uuid.UUID(item["id"]), TeacherAssignment.status == "active"))
            active_assignment.study_pattern = "357"
            db.commit()
        self.assertEqual(self.update(item, start=True, status="ongoing").status_code, 409)
        self.assertEqual(self.client.get(f"/admin/classes/{item['id']}", headers=self.headers).json(), item)

    def test_start_success_duplicate_rejected_and_normal_ongoing_edit_preserved(self):
        item = self.create_class(min_students=1)
        self.prepare_start(item)
        response = self.update(item, start=True, status="ongoing")
        self.assertEqual(response.status_code, 200, response.text)
        ongoing = response.json()
        self.assertEqual(ongoing["status"], "ongoing")
        self.assertEqual(self.update(ongoing, start=True, status="ongoing").status_code, 409)
        self.assertEqual(self.update(ongoing, start=True, status="pending").status_code, 409)
        response = self.update(ongoing, max_students=25)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["status"], "ongoing")
        self.assertEqual(self.client.get(f"/admin/classes/{item['id']}", headers=self.headers).json()["name"], item["name"])
        completed = self.create_class(min_students=1)
        with Session(self.engine) as db:
            db.get(EnglishClass, uuid.UUID(completed["id"])).status = "completed"
            db.commit()
        response = self.update(completed, start=True, status="ongoing")
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["detail"], "Chỉ lớp đang Chờ mở mới được khai giảng.")

    def test_start_checks_updated_minimum_and_admin_permission(self):
        item = self.create_class(min_students=1)
        self.prepare_start(item)
        self.assertEqual(self.update(item, status="ongoing", min_students=2).status_code, 409)
        for role in ("student", "teacher", "consultant"):
            response = self.client.put(f"/admin/classes/{item['id']}?action=start", headers=self.auth(self.add_user(role, "active")), json={**self.class_data, "min_students": 1, "status": "ongoing"})
            self.assertEqual(response.status_code, 403)
        self.assertEqual(self.client.get(f"/admin/classes/{item['id']}", headers=self.headers).json(), item)
        self.assertEqual(self.update(item, status="ongoing").status_code, 200)

    def test_concurrent_start_requests_on_postgres(self):
        if not self.postgres:
            self.skipTest("PostgreSQL required for row-lock concurrency")
        item = self.create_class(min_students=1)
        self.prepare_start(item)
        barrier = Barrier(2)
        def start():
            with TestClient(app) as client:
                barrier.wait(timeout=10)
                return client.put(f"/admin/classes/{item['id']}?action=start", headers=self.headers, json={**{key: item[key] for key in self.class_data}, "min_students": 1, "status": "ongoing"}).status_code
        with ThreadPoolExecutor(max_workers=2) as executor:
            statuses = list(executor.map(lambda _: start(), range(2)))
        self.assertEqual(sorted(statuses), [200, 409])

    def test_start_waits_for_enrollment_and_assignment_cancellations_on_postgres(self):
        if not self.postgres:
            self.skipTest("PostgreSQL required for row-lock concurrency")
        for kind in ("enrollment", "assignment"):
            item = self.create_class(min_students=1)
            enrollment_id = self.enroll_students(item, 1)[0]
            _, assignment = self.assign_teacher(item)
            attempting_lock = Event()
            def before_execute(connection, cursor, statement, parameters, context, executemany):
                if "FOR UPDATE" in statement and "english_classes" in statement:
                    attempting_lock.set()
            with ThreadPoolExecutor(max_workers=1) as executor, Session(self.engine) as db:
                db.scalar(select(EnglishClass).where(EnglishClass.id == uuid.UUID(item["id"])).with_for_update(of=EnglishClass))
                if kind == "enrollment":
                    row = db.get(Enrollment, enrollment_id)
                    row.status, row.cancelled_at, row.cancelled_by = "cancelled", datetime.now(timezone.utc), self.admin.id
                else:
                    row = db.get(TeacherAssignment, uuid.UUID(assignment["id"]))
                    row.status, row.cancelled_at = "cancelled", datetime.now(timezone.utc)
                db.flush()
                event.listen(self.engine, "before_cursor_execute", before_execute)
                try:
                    future = executor.submit(self.update, item, start=True, status="ongoing")
                    self.assertTrue(attempting_lock.wait(timeout=10))
                    db.commit()
                    self.assertEqual(future.result(timeout=10).status_code, 409)
                finally:
                    db.rollback()
                    event.remove(self.engine, "before_cursor_execute", before_execute)


if __name__ == "__main__":
    unittest.main()
