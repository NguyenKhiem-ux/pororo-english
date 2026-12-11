import unittest
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from threading import Barrier
from unittest.mock import patch

from test_courses import CourseTestCase, load_migration

import jwt
from alembic.migration import MigrationContext
from alembic.operations import Operations
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, delete, inspect
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

from app.core.security import JWT_SECRET_KEY
from app.main import app
from app.models.teacher_assignment import TeacherAssignment
from app.models.user import User


class TeacherAssignmentTests(CourseTestCase):
    def setUp(self):
        super().setUp()
        self.course = self.create()
        self.class_data = {"name": "IELTS Alpha", "course_id": self.course["id"], "min_students": 5, "max_students": 20, "study_pattern": "246", "shift_code": "evening_1"}
        self.first_class = self.new_class()
        self.second_class = self.new_class(name="IELTS Beta")
        self.teacher = self.add_user("teacher", "active")
        self.other_teacher = self.add_user("teacher", "active")

    def new_class(self, **changes):
        data = {**self.class_data, **changes}
        return self.class_fixture({"id": data["course_id"]}, min_students=data["min_students"], max_students=data["max_students"], study_pattern=data["study_pattern"], shift_code=data["shift_code"])

    def assign(self, item=None, teacher=None):
        return self.client.post("/admin/teacher-assignments", headers=self.headers, json={"class_id": (item or self.first_class)["id"], "teacher_id": str((teacher or self.teacher).id)})

    def change_class(self, item=None, *, confirmation_token=None, **changes):
        item = item or self.first_class
        body = {key: item[key] for key in (*self.class_data.keys(), "status")}
        token = confirmation_token or (self.completion_token_fixture(item) if changes.get("status") == "completed" else None)
        with patch("app.api.classes.current_time", return_value=datetime.combine(self.past_class_day("246", 28), datetime.min.time(), timezone.utc)):
            return self.client.put(f"/admin/classes/{item['id']}" + (f"?missing_final_scores_token={token}" if token else ""), headers=self.headers, json={**body, **changes})

    def cancel(self, assignment):
        return self.client.post(f"/admin/teacher-assignments/{assignment['id']}/cancel", headers=self.headers)

    def test_assign_conflicts_and_disjoint_schedules(self):
        response = self.assign()
        self.assertEqual(response.status_code, 201)
        data = response.json()
        self.assertEqual((data["study_pattern"], data["shift_code"]), ("246", "evening_1"))
        self.assertEqual(data["teacher_email"], self.teacher.email)
        self.assertEqual(data["class_name"], self.first_class["name"])
        self.assertNotIn("password_hash", response.text)
        self.assertEqual(self.assign(teacher=self.other_teacher).status_code, 409)
        # D-04: two classes with one timetable and unknown dates may overlap, so the teacher is refused.
        self.assertEqual(self.assign(self.second_class).status_code, 409)
        self.assertEqual(self.assign(self.new_class(study_pattern="357")).status_code, 201)
        self.assertEqual(self.assign(self.new_class(shift_code="evening_2")).status_code, 201)

    def test_only_active_teachers_and_unfinished_classes(self):
        assignment = self.assign().json()
        for role, status in [("teacher", "pending"), ("teacher", "inactive"), ("student", "active"), ("consultant", "active"), ("admin", "active")]:
            with self.subTest(role=role, status=status):
                user = self.add_user(role, status)
                self.assertEqual(self.assign(self.second_class, user).status_code, 409)
                self.assertEqual(self.client.put(f"/admin/teacher-assignments/{assignment['id']}", headers=self.headers, json={"teacher_id": str(user.id)}).status_code, 409)
        self.assertEqual(self.cancel(assignment).status_code, 200)
        self.prepare_start(self.first_class)
        ongoing = self.change_class(status="ongoing").json()
        self.prepare_one_confirmed_session(self.first_class["id"], self.course["id"])
        self.assertEqual(self.change_class(ongoing, status="completed").status_code, 200)
        self.assertEqual(self.assign().status_code, 409)

    def test_teacher_options_are_paginated_active_only_and_safe(self):
        self.add_user("teacher", "pending")
        self.add_user("teacher", "inactive")
        self.add_user("student", "active")
        response = self.client.get("/admin/teacher-assignments/teachers", headers=self.headers)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["total"], 2)
        self.assertEqual({item["id"] for item in data["items"]}, {str(self.teacher.id), str(self.other_teacher.id)})
        self.assertTrue(all(set(item) == {"id", "full_name", "email"} for item in data["items"]))
        self.assertNotIn("password", response.text)
        filtered = self.client.get("/admin/teacher-assignments/teachers", headers=self.headers, params={"q": self.teacher.email.upper()}).json()
        self.assertEqual(filtered["total"], 1)
        pages = [self.client.get("/admin/teacher-assignments/teachers", headers=self.headers, params={"limit": 1, "offset": i}).json()["items"][0]["id"] for i in range(2)]
        self.assertEqual(len(set(pages)), 2)

    def test_change_teacher_cancel_and_history(self):
        assignment = self.assign().json()
        occupied = self.assign(self.second_class, self.other_teacher).json()
        path = f"/admin/teacher-assignments/{assignment['id']}"
        # D-04: the other teacher already owns a class with the same timetable.
        self.assertEqual(self.client.put(path, headers=self.headers, json={"teacher_id": str(self.other_teacher.id)}).status_code, 409)
        self.assertEqual(self.client.get("/admin/teacher-assignments", headers=self.headers, params={"status": "active"}).json()["total"], 2)
        self.assertEqual(self.cancel(occupied).status_code, 200)
        self.assertEqual(self.client.put(path, headers=self.headers, json={"teacher_id": str(self.other_teacher.id)}).status_code, 200)
        active = self.client.get("/admin/teacher-assignments", headers=self.headers, params={"class_id": self.first_class["id"], "status": "active"}).json()["items"][0]
        path = f"/admin/teacher-assignments/{active['id']}"
        response = self.client.put(path, headers=self.headers, json={"teacher_id": str(self.teacher.id)})
        self.assertEqual(response.status_code, 200)
        replacement = response.json()
        self.assertEqual(replacement["teacher_id"], str(self.teacher.id))
        self.assertEqual(self.cancel(replacement).status_code, 200)
        self.assertEqual(self.cancel(replacement).status_code, 409)
        self.assertEqual(self.assign().status_code, 201)

    def test_search_filters_pagination_and_literal_wildcards(self):
        first = self.assign().json()
        wildcard = self.new_class()
        with Session(self.engine) as db:
            from app.models.english_class import EnglishClass
            db.get(EnglishClass, uuid.UUID(wildcard["id"])).name = "100%_English"
            db.commit()
        second = self.assign(wildcard, self.other_teacher).json()
        self.cancel(second)
        for params, expected in [
            ({"q": self.first_class["name"].upper()}, first["id"]), ({"q": self.teacher.email}, first["id"]),
            ({"teacher_id": str(self.teacher.id)}, first["id"]), ({"class_id": self.first_class["id"]}, first["id"]),
            ({"status": "cancelled"}, second["id"]), ({"q": "%"}, second["id"]), ({"q": "_"}, second["id"]),
        ]:
            data = self.client.get("/admin/teacher-assignments", headers=self.headers, params=params).json()
            self.assertEqual(data["total"], 1)
            self.assertEqual(data["items"][0]["id"], expected)
        for params in ({"q": "' OR 1=1 --"}, {"q": self.first_class["name"], "status": "cancelled"}):
            self.assertEqual(self.client.get("/admin/teacher-assignments", headers=self.headers, params=params).json()["total"], 0)
        pages = [self.client.get("/admin/teacher-assignments", headers=self.headers, params={"limit": 1, "offset": i}).json() for i in range(2)]
        self.assertEqual(len({page["items"][0]["id"] for page in pages}), 2)
        self.assertTrue(all(page["total"] == 2 for page in pages))

    def test_schedule_changes_and_history_deletion_protected(self):
        assignment = self.assign().json()
        for changes in [{"study_pattern": "357"}, {"shift_code": "evening_2"}]:
            self.assertEqual(self.change_class(**changes).status_code, 409)
        self.assertEqual(self.change_class(max_students=25).status_code, 200)
        self.assertEqual(self.change_class(name="Allowed").status_code, 409)
        path = f"/admin/classes/{self.first_class['id']}"
        self.assertEqual(self.client.delete(path, headers=self.headers).status_code, 409)
        self.cancel(assignment)
        self.assertEqual(self.change_class(study_pattern="357").status_code, 409)
        self.assertEqual(self.client.delete(path, headers=self.headers).status_code, 409)
        history = self.client.get("/admin/teacher-assignments", headers=self.headers).json()["items"][0]
        self.assertEqual(history["study_pattern"], "246")

    def test_completion_releases_teacher_and_room_atomically(self):
        self.assign()
        room = self.client.post("/admin/rooms", headers=self.headers, json={"name": "Teacher test room", "capacity": 30}).json()
        self.historical_allocation(self.first_class, room)
        self.prepare_start(self.first_class)
        ongoing = self.change_class(status="ongoing").json()
        self.prepare_one_confirmed_session(self.first_class["id"], self.course["id"], teacher=self.teacher, room=room)
        confirmation = self.completion_token_fixture(ongoing)
        with patch.object(Session, "commit", side_effect=OperationalError("private", {}, Exception("private"))):
            response = self.change_class(ongoing, status="completed", confirmation_token=confirmation)
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("private", response.text)
        for resource in ("teacher-assignments", "room-allocations"):
            self.assertEqual(self.client.get(f"/admin/{resource}", headers=self.headers, params={"status": "active"}).json()["total"], 1)
        self.assertEqual(self.change_class(ongoing, status="completed").status_code, 200)
        for resource in ("teacher-assignments", "room-allocations"):
            history = self.client.get(f"/admin/{resource}", headers=self.headers).json()["items"][0]
            self.assertEqual(history["status"], "cancelled" if resource == "teacher-assignments" else "active")
            if resource == "teacher-assignments":
                self.assertIsNotNone(history["cancelled_at"])
        self.assertEqual(self.assign(self.second_class).status_code, 201)

    def test_validation_and_not_found(self):
        assignment = self.assign().json()
        base = {"class_id": self.first_class["id"], "teacher_id": str(self.teacher.id)}
        for changes in [{"class_id": "bad"}, {"teacher_id": "bad"}, {"status": "active"}, {"study_pattern": "357"}, {"shift_code": "evening_2"}, {"id": str(uuid.uuid4())}]:
            self.assertEqual(self.client.post("/admin/teacher-assignments", headers=self.headers, json={**base, **changes}).status_code, 422)
        self.assertEqual(self.client.put(f"/admin/teacher-assignments/{assignment['id']}", headers=self.headers, json=base).status_code, 422)
        for changes in [{"teacher_id": str(uuid.uuid4())}, {"class_id": str(uuid.uuid4())}]:
            self.assertEqual(self.client.post("/admin/teacher-assignments", headers=self.headers, json={**base, **changes}).status_code, 404)
        for value, code in [(str(uuid.uuid4()), 404), ("bad", 422)]:
            self.assertEqual(self.client.put(f"/admin/teacher-assignments/{value}", headers=self.headers, json={"teacher_id": str(self.teacher.id)}).status_code, code)
            self.assertEqual(self.client.post(f"/admin/teacher-assignments/{value}/cancel", headers=self.headers).status_code, code)
        for params in ({"q": "x" * 151}, {"limit": 0}, {"limit": 101}, {"offset": -1}, {"teacher_id": "bad"}, {"status": "bad"}, {"class_id": "bad"}):
            self.assertEqual(self.client.get("/admin/teacher-assignments", headers=self.headers, params=params).status_code, 422)

    def test_jwt_and_rbac_on_every_endpoint(self):
        assignment = self.assign().json()
        now = datetime.now(timezone.utc)
        invalid_tokens = ["bad", jwt.encode({"sub": str(self.admin.id), "type": "access", "iat": now - timedelta(hours=2), "exp": now - timedelta(hours=1)}, JWT_SECRET_KEY, algorithm="HS256")]
        cases = [({}, 401)] + [({"Authorization": f"Bearer {token}"}, 401) for token in invalid_tokens]
        for role, status in [("teacher", "active"), ("student", "active"), ("consultant", "active"), ("admin", "inactive"), ("admin", "pending")]:
            cases.append((self.role_headers(role, status), 403))
        for index, (headers, code) in enumerate(cases):
            with self.subTest(case=index):
                for method, path, body in [
                    ("GET", "", None), ("GET", "/teachers", None),
                    ("POST", "", {"class_id": self.first_class["id"], "teacher_id": str(self.teacher.id)}),
                    ("PUT", f"/{assignment['id']}", {"teacher_id": str(self.other_teacher.id)}),
                    ("POST", f"/{assignment['id']}/cancel", None),
                ]:
                    response = self.client.request(method, "/admin/teacher-assignments" + path, headers=headers, **({"json": body} if body else {}))
                    self.assertEqual(response.status_code, code)
                    if code == 401: self.assertEqual(response.headers["www-authenticate"], "Bearer")

    def test_database_constraints_and_write_rollback(self):
        columns = inspect(self.engine).get_columns("teacher_assignments", schema=self.schema if self.postgres else None)
        self.assertEqual({column["name"] for column in columns}, set(TeacherAssignment.__table__.columns.keys()))
        self.assign()
        base = {"teacher_id": self.teacher.id, "class_id": uuid.UUID(self.first_class["id"]), "study_pattern": "246", "shift_code": "evening_1", "status": "active"}
        for changes in [{"teacher_id": self.other_teacher.id}, {"teacher_id": uuid.uuid4()}, {"class_id": uuid.uuid4()}, {"status": "cancelled"}, {"study_pattern": "bad"}]:
            with Session(self.engine) as db:
                db.add(TeacherAssignment(**{**base, **changes}))
                with self.assertRaises(IntegrityError): db.commit()
        with Session(self.engine) as db:
            with self.assertRaises(IntegrityError):
                db.execute(delete(User).where(User.id == self.teacher.id)); db.commit()
        for error, expected in [(IntegrityError("private", {}, Exception("private")), 409), (OperationalError("private", {}, Exception("private")), 503)]:
            with patch.object(Session, "commit", side_effect=error):
                response = self.assign(self.second_class, self.other_teacher)
            self.assertEqual(response.status_code, expected)
            self.assertNotIn("private", response.text)
        self.assertEqual(self.client.get("/admin/teacher-assignments", headers=self.headers).json()["total"], 1)

    def parallel_requests(self, callbacks):
        barrier = Barrier(len(callbacks))
        def run(callback):
            with TestClient(app) as client:
                barrier.wait(timeout=10)
                return callback(client).status_code
        with ThreadPoolExecutor(max_workers=len(callbacks)) as executor:
            return list(executor.map(run, callbacks))

    def test_concurrent_same_teacher_or_class_postgres(self):
        if not self.postgres: self.skipTest("PostgreSQL required")
        for same_class in (False, True):
            with Session(self.engine) as db:
                db.execute(delete(TeacherAssignment)); db.commit()
            bodies = [
                {"class_id": self.first_class["id"], "teacher_id": str(self.teacher.id)},
                {"class_id": (self.first_class if same_class else self.second_class)["id"], "teacher_id": str((self.other_teacher if same_class else self.teacher).id)},
            ]
            results = self.parallel_requests([lambda client, body=body: client.post("/admin/teacher-assignments", headers=self.headers, json=body) for body in bodies])
            # Either one class gets two teachers or one teacher gets two classes with the same timetable.
            self.assertEqual(sorted(results), [201, 409])

    def test_unique_indexes_reject_concurrent_direct_inserts_postgres(self):
        if not self.postgres: self.skipTest("PostgreSQL required")
        for same_class in (False, True):
            with Session(self.engine) as db:
                db.execute(delete(TeacherAssignment)); db.commit()
            barrier = Barrier(2)
            def insert(index):
                with Session(self.engine) as db:
                    db.add(TeacherAssignment(
                        teacher_id=(self.other_teacher if same_class and index == 1 else self.teacher).id,
                        class_id=uuid.UUID((self.first_class if index == 0 or same_class else self.second_class)["id"]),
                        study_pattern="246", shift_code="evening_1", status="active",
                    ))
                    barrier.wait(timeout=10)
                    try:
                        db.commit(); return "ok"
                    except IntegrityError as exc:
                        db.rollback(); return exc.orig.sqlstate
            with ThreadPoolExecutor(max_workers=2) as executor:
                self.assertEqual(sorted(executor.map(insert, [0, 1])), ["23505", "ok"] if same_class else ["ok", "ok"])

    def test_concurrent_assignment_schedule_edit_and_completion_postgres(self):
        if not self.postgres: self.skipTest("PostgreSQL required")
        results = self.parallel_requests([
            lambda client: client.post("/admin/teacher-assignments", headers=self.headers, json={"class_id": self.first_class["id"], "teacher_id": str(self.teacher.id)}),
            lambda client: client.put(f"/admin/classes/{self.first_class['id']}", headers=self.headers, json={**self.class_data, "study_pattern": "357", "status": "pending"}),
        ])
        self.assertEqual(results[0], 201)
        self.assertIn(results[1], [200, 409])
        current = self.client.get(f"/admin/classes/{self.first_class['id']}", headers=self.headers).json()
        assignment = self.client.get("/admin/teacher-assignments", headers=self.headers).json()["items"][0]
        self.assertEqual(assignment["study_pattern"], current["study_pattern"])
        self.prepare_start(current)
        ongoing = self.change_class(current, status="ongoing").json()
        self.prepare_one_confirmed_session(self.first_class["id"], self.course["id"], teacher=self.teacher)
        confirmation = self.completion_token_fixture(ongoing)
        body = {key: ongoing[key] for key in (*self.class_data.keys(), "status")}
        results = self.parallel_requests([
            lambda client: client.put(f"/admin/teacher-assignments/{assignment['id']}", headers=self.headers, json={"teacher_id": str(self.other_teacher.id)}),
            lambda client: client.put(f"/admin/classes/{self.first_class['id']}?missing_final_scores_token={confirmation}", headers=self.headers, json={**body, "status": "completed"}),
        ])
        self.assertIn(results[0], [200, 409])
        self.assertEqual(results[1], 200)
        self.assertEqual(self.client.get("/admin/teacher-assignments", headers=self.headers, params={"status": "active"}).json()["total"], 0)

    def test_migration_upgrade_downgrade_on_temporary_database(self):
        temporary = create_engine("sqlite://")
        self.addCleanup(temporary.dispose)
        with temporary.begin() as connection, Operations.context(MigrationContext.configure(connection)):
            User.__table__.create(connection)
            load_migration().upgrade()
            load_migration("b715da809e23_create_english_classes.py").upgrade()
            migration = load_migration("d037f5a421bc_create_teacher_assignments.py")
            migration.upgrade(); migration.downgrade()
            self.assertNotIn("teacher_assignments", inspect(connection).get_table_names())
            self.assertIn("english_classes", inspect(connection).get_table_names())
            migration.upgrade()


if __name__ == "__main__":
    unittest.main()
