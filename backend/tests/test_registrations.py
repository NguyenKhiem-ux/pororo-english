import unittest
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from threading import Barrier
from unittest.mock import patch

from test_courses import CourseTestCase, load_migration

from alembic.migration import MigrationContext
from alembic.operations import Operations
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, delete, inspect
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

from app.main import app
from app.models.enrollment import Enrollment
from app.models.registration_request import RegistrationRequest, RegistrationRequestHistory
from app.models.user import User


class RegistrationTests(CourseTestCase):
    def setUp(self):
        super().setUp()
        self.course = self.create()
        self.class_data = {
            "name": "IELTS Pending", "course_id": self.course["id"],
            "min_students": 1, "max_students": 2,
            "study_pattern": "246", "shift_code": "evening_1",
        }
        self.requested_class = self.new_class()
        self.alternative_class = self.new_class(name="IELTS Alternative", study_pattern="357")
        other_course = self.create(name="General English", program="English")
        self.other_course_class = self.new_class(name="Other Course", course_id=other_course["id"])
        self.student = self.add_user("student", "active")
        self.other_student = self.add_user("student", "active")
        self.consultant = self.add_user("consultant", "active")
        self.student_headers = self.auth(self.student)
        self.other_student_headers = self.auth(self.other_student)
        self.consultant_headers = self.auth(self.consultant)

    def new_class(self, **changes):
        data = {**self.class_data, **changes}
        return self.class_fixture({"id": data["course_id"]}, min_students=data["min_students"], max_students=data["max_students"], study_pattern=data["study_pattern"], shift_code=data["shift_code"])

    def submit(self, item=None, headers=None):
        target = item or self.requested_class
        response = self.client.post(
            "/student/registration-requests", headers=self.student_headers if headers is None else headers,
            json={"course_id": target["course_id"], "study_pattern": target["study_pattern"], "shift_code": target["shift_code"]},
        )
        if response.status_code == 201:
            self.request_targets = {**getattr(self, "request_targets", {}), response.json()["id"]: target["id"]}
        return response

    def approve(self, request, headers=None):
        return self.client.post(
            "/staff/registration-requests/assign",
            headers=self.consultant_headers if headers is None else headers,
            json={"class_id": self.request_targets[request["id"]], "request_ids": [request["id"]]},
        )

    def propose(self, request, item=None, headers=None, note="Phù hợp lịch học"):
        return self.client.post(
            f"/staff/registration-requests/{request['id']}/propose",
            headers=headers or self.consultant_headers,
            json={"class_id": (item or self.alternative_class)["id"], "note": note},
        )

    def update_class(self, item, **changes):
        body = {key: item[key] for key in (*self.class_data.keys(), "status")}
        return self.client.put(f"/admin/classes/{item['id']}", headers=self.headers, json={**body, **changes})

    def test_available_classes_and_submit_uses_jwt_student(self):
        ongoing = self.new_class(name="Ongoing")
        self.prepare_start(ongoing)
        self.assertEqual(self.update_class(ongoing, status="ongoing").status_code, 200)
        self.assertEqual(self.client.get("/student/registration-classes", headers=self.student_headers).status_code, 410)
        response = self.client.get("/student/registration-courses", headers=self.student_headers)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertIn(self.course["id"], {row["id"] for row in response.json()["items"]})
        filtered = self.client.get("/student/registration-courses", headers=self.student_headers, params={"q": self.course["code"], "limit": 1}).json()
        self.assertEqual(filtered["total"], 1)
        request = self.submit().json()
        self.assertEqual(request["student_id"], str(self.student.id))
        self.assertEqual(request["course_id"], self.course["id"])
        self.assertIsNone(request["requested_class_id"])
        self.assertEqual(request["status"], "pending")
        own = self.client.get("/student/registration-requests", headers=self.student_headers).json()
        self.assertEqual(own["items"][0]["id"], request["id"])
        self.assertEqual(self.client.get("/student/registration-requests", headers=self.other_student_headers).json()["total"], 0)
        self.assertNotIn("password", response.text)

    def test_submit_validation_open_request_and_active_enrollment(self):
        request = self.submit().json()
        self.assertEqual(self.submit(self.alternative_class).status_code, 409)
        self.assertEqual(self.approve(request).status_code, 200)
        self.assertEqual(self.submit().status_code, 409)
        self.assertEqual(self.submit(self.alternative_class).status_code, 409)
        self.assertEqual(self.submit(self.other_course_class).status_code, 409)
        for body in ({"class_id": self.requested_class["id"]}, {}, {"course_id": "bad", "study_pattern": "246", "shift_code": "evening_1"},
                     {"course_id": self.course["id"], "study_pattern": "246", "shift_code": "evening_1", "student_id": str(self.student.id)}):
            self.assertEqual(self.client.post("/student/registration-requests", headers=self.other_student_headers, json=body).status_code, 422)
        self.assertEqual(self.client.post("/student/registration-requests", headers=self.other_student_headers,
                                         json={"course_id": str(uuid.uuid4()), "study_pattern": "246", "shift_code": "evening_1"}).status_code, 404)

    def test_direct_approval_is_atomic_and_records_reviewer_history(self):
        request = self.submit().json()
        with patch.object(Session, "commit", side_effect=OperationalError("private", {}, Exception("private"))):
            response = self.approve(request)
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("private", response.text)
        self.assertEqual(self.client.get("/staff/enrollments", headers=self.consultant_headers).json()["total"], 0)
        current = self.client.get(f"/staff/registration-requests/{request['id']}", headers=self.consultant_headers).json()
        self.assertEqual(current["status"], "pending")
        response = self.approve(request)
        self.assertEqual(response.status_code, 200, response.text)
        enrollment = response.json()["items"][0]
        self.assertEqual(enrollment["student_id"], str(self.student.id))
        self.assertEqual(enrollment["class_id"], self.requested_class["id"])
        current = self.client.get(f"/staff/registration-requests/{request['id']}", headers=self.consultant_headers).json()
        self.assertEqual(current["status"], "approved")
        self.assertEqual(current["reviewed_by"], str(self.consultant.id))
        self.assertEqual([event["action"] for event in current["history"]], ["submit", "assign"])
        self.assertEqual(self.approve(request).status_code, 409)

    def test_alternative_endpoints_are_gone_without_changing_request(self):
        request = self.submit().json()
        responses = [self.propose(request, headers=headers) for headers in (self.headers, self.consultant_headers)]
        for action in ("confirm", "reject-proposal"):
            responses.append(self.client.post(
                f"/student/registration-requests/{request['id']}/{action}", headers=self.student_headers,
            ))
        for response in responses:
            self.assertEqual(response.status_code, 410)
            self.assertEqual(response.json()["detail"], "Chức năng đề xuất lớp thay thế hiện đang tạm ngừng.")
        current = self.client.get("/student/registration-requests", headers=self.student_headers).json()["items"][0]
        self.assertEqual(current, request)
        self.assertEqual(self.client.get("/staff/enrollments", headers=self.consultant_headers).json()["total"], 0)

    def test_approval_cannot_select_another_class_or_use_legacy_status(self):
        request = self.submit().json()
        path = f"/staff/registration-requests/{request['id']}/approve"
        for field in ("class_id", "requested_class_id", "proposed_class_id"):
            self.assertEqual(self.client.post(path, headers=self.consultant_headers, json={field: self.alternative_class["id"]}).status_code, 422)
        self.assertEqual(self.client.post(path, headers=self.consultant_headers).status_code, 409)
        self.assertEqual(self.propose(request).status_code, 410)
        self.assertEqual(self.client.get(f"/staff/registration-requests/{request['id']}", headers=self.consultant_headers).json()["status"], "pending")
        assigned = self.approve(request, self.headers)
        self.assertEqual(assigned.status_code, 200, assigned.text)
        self.assertEqual(assigned.json()["items"][0]["class_id"], self.requested_class["id"])

    def test_staff_rejects_request_with_note_and_student_can_register_again(self):
        request = self.submit().json()
        response = self.client.post(
            f"/staff/registration-requests/{request['id']}/reject",
            headers=self.consultant_headers, json={"note": "Không phù hợp"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "rejected")
        self.assertEqual(response.json()["history"][-1]["note"], "Không phù hợp")
        self.assertEqual(self.client.post(f"/staff/registration-requests/{request['id']}/reject", headers=self.consultant_headers).status_code, 409)
        self.assertEqual(self.client.get("/staff/enrollments", headers=self.consultant_headers).json()["total"], 0)
        self.assertEqual(self.submit(self.alternative_class).status_code, 201)

    def test_capacity_full_at_submit_and_approve(self):
        one_seat = self.new_class(max_students=1)
        first = self.submit(one_seat).json()
        second = self.submit(one_seat, self.other_student_headers).json()
        self.assertEqual(self.approve(first).status_code, 200)
        self.assertEqual(self.approve(second).status_code, 409)
        current = self.client.get(f"/staff/registration-requests/{second['id']}", headers=self.consultant_headers).json()
        self.assertEqual(current["status"], "pending")
        self.assertEqual([h["action"] for h in current["history"]], ["submit"])
        another = self.add_user("student", "active")
        demand = self.submit(one_seat, self.auth(another))
        self.assertEqual(demand.status_code, 201, demand.text)
        self.assertEqual(self.approve(demand.json()).status_code, 409)
        self.assertEqual(self.client.get("/staff/enrollments", headers=self.headers).json()["total"], 1)

    def test_staff_search_filter_pagination_and_enrollment_cancel(self):
        first = self.submit().json()
        enrollment = self.approve(first).json()["items"][0]
        second_student = self.add_user("student", "active")
        second = self.submit(self.alternative_class, self.auth(second_student)).json()
        for params, expected in [
            ({"q": self.student.email.upper()}, first["id"]),
            ({"study_pattern": "357"}, second["id"]),
            ({"student_id": str(second_student.id)}, second["id"]),
            ({"status": "approved"}, first["id"]),
        ]:
            data = self.client.get("/staff/registration-requests", headers=self.consultant_headers, params=params).json()
            self.assertEqual(data["total"], 1)
            self.assertEqual(data["items"][0]["id"], expected)
        pages = [self.client.get("/staff/registration-requests", headers=self.consultant_headers, params={"limit": 1, "offset": offset}).json() for offset in range(2)]
        self.assertEqual(len({page["items"][0]["id"] for page in pages}), 2)
        enrollments = self.client.get("/staff/enrollments", headers=self.consultant_headers, params={"class_id": self.requested_class["id"], "q": self.student.full_name}).json()
        self.assertEqual(enrollments["total"], 1)
        cancelled = self.client.post(f"/staff/enrollments/{enrollment['id']}/cancel", headers=self.consultant_headers).json()
        self.assertEqual(cancelled["status"], "cancelled")
        self.assertEqual(cancelled["cancelled_by"], str(self.consultant.id))
        self.assertEqual(self.client.post(f"/staff/enrollments/{enrollment['id']}/cancel", headers=self.consultant_headers).status_code, 409)
        self.assertEqual(self.submit().status_code, 201)

    def test_capacity_reduction_and_class_delete_preserve_history(self):
        request = self.submit().json()
        assigned = self.approve(request)
        self.assertEqual(assigned.status_code, 200, assigned.text)
        self.assertEqual(self.update_class(self.requested_class, max_students=0).status_code, 422)
        self.assertEqual(self.update_class(self.requested_class, max_students=1).status_code, 200)
        another = self.add_user("student", "active")
        demand = self.submit(self.requested_class, self.auth(another))
        self.assertEqual(demand.status_code, 201, demand.text)
        self.assertEqual(self.approve(demand.json()).status_code, 409)
        self.assertEqual(self.client.delete(f"/admin/classes/{self.requested_class['id']}", headers=self.headers).status_code, 409)
        self.assertEqual(self.client.get("/staff/enrollments", headers=self.headers).json()["items"][0]["id"], assigned.json()["items"][0]["id"])

    def test_rbac_ownership_and_validation(self):
        request = self.submit().json()
        inactive_headers = self.role_headers("student", "inactive")
        self.assertEqual(self.submit(headers=inactive_headers).status_code, 403)
        for headers in ({}, self.headers, self.consultant_headers, self.auth(self.add_user("teacher", "active"))):
            expected = 401 if not headers else 403
            self.assertEqual(self.client.get("/student/registration-requests", headers=headers).status_code, expected)
            self.assertEqual(self.submit(headers=headers).status_code, expected)
        for headers in ({}, self.student_headers, self.auth(self.add_user("teacher", "active"))):
            expected = 401 if not headers else 403
            self.assertEqual(self.client.get("/staff/registration-requests", headers=headers).status_code, expected)
            self.assertEqual(self.approve(request, headers).status_code, expected)
        self.assertEqual(self.client.get("/staff/registration-requests", headers=self.headers).status_code, 200)
        for params in ({"limit": 0}, {"limit": 101}, {"offset": -1}, {"status": "bad"}, {"class_id": "bad"}, {"q": "x" * 151}):
            self.assertEqual(self.client.get("/staff/registration-requests", headers=self.consultant_headers, params=params).status_code, 422)
        for value, code in [(str(uuid.uuid4()), 404), ("bad", 422)]:
            self.assertEqual(self.client.post(f"/staff/registration-requests/{value}/approve", headers=self.consultant_headers).status_code, code)
            self.assertEqual(self.client.post(f"/student/registration-requests/{value}/confirm", headers=self.student_headers).status_code, 422 if value == "bad" else 410)

    def test_database_constraints_and_migration(self):
        for model in (RegistrationRequest, RegistrationRequestHistory, Enrollment):
            columns = inspect(self.engine).get_columns(model.__tablename__, schema=self.schema if self.postgres else None)
            self.assertEqual({column["name"] for column in columns}, set(model.__table__.columns.keys()))
        request = self.submit().json()
        with Session(self.engine) as db:
            db.add(RegistrationRequest(student_id=self.student.id, requested_class_id=uuid.UUID(self.alternative_class["id"]), status="pending"))
            with self.assertRaises(IntegrityError): db.commit()
        self.approve(request)
        with Session(self.engine) as db:
            db.add(Enrollment(request_id=uuid.UUID(request["id"]), student_id=self.student.id, class_id=uuid.UUID(self.requested_class["id"]), status="active"))
            with self.assertRaises(IntegrityError): db.commit()
        temporary = create_engine("sqlite://")
        self.addCleanup(temporary.dispose)
        with temporary.begin() as connection, Operations.context(MigrationContext.configure(connection)):
            User.__table__.create(connection)
            load_migration().upgrade()
            load_migration("b715da809e23_create_english_classes.py").upgrade()
            migration = load_migration("e148a6b532cd_create_registrations_enrollments.py")
            migration.upgrade(); migration.downgrade()
            self.assertNotIn("registration_requests", inspect(connection).get_table_names())
            migration.upgrade()

    def parallel(self, callbacks):
        barrier = Barrier(len(callbacks))
        def run(callback):
            with TestClient(app) as client:
                barrier.wait(timeout=10)
                return callback(client).status_code
        with ThreadPoolExecutor(max_workers=len(callbacks)) as executor:
            return list(executor.map(run, callbacks))

    def test_concurrent_open_requests_postgres(self):
        if not self.postgres: self.skipTest("PostgreSQL required")
        results = self.parallel([
            lambda client: client.post("/student/registration-requests", headers=self.student_headers, json={"course_id": self.course["id"], "study_pattern": "246", "shift_code": "evening_1"}),
            lambda client: client.post("/student/registration-requests", headers=self.student_headers, json={"course_id": self.course["id"], "study_pattern": "357", "shift_code": "evening_1"}),
        ])
        self.assertEqual(sorted(results), [201, 409])
        self.assertEqual(self.client.get("/student/registration-requests", headers=self.student_headers).json()["total"], 1)

    def test_concurrent_review_same_request_postgres(self):
        if not self.postgres: self.skipTest("PostgreSQL required")
        request = self.submit().json()
        body = {"class_id": self.requested_class["id"], "request_ids": [request["id"]]}
        results = self.parallel([lambda client: client.post("/staff/registration-requests/assign", headers=self.consultant_headers, json=body),
                                 lambda client: client.post("/staff/registration-requests/assign", headers=self.headers, json=body)])
        self.assertEqual(sorted(results), [200, 409])
        self.assertEqual(self.client.get("/staff/enrollments", headers=self.headers).json()["total"], 1)

    def test_concurrent_last_seat_postgres(self):
        if not self.postgres: self.skipTest("PostgreSQL required")
        item = self.new_class(max_students=1)
        first, second = self.submit(item).json(), self.submit(item, self.other_student_headers).json()
        results = self.parallel([
            lambda client: client.post("/staff/registration-requests/assign", headers=self.consultant_headers, json={"class_id": item["id"], "request_ids": [first["id"]]}),
            lambda client: client.post("/staff/registration-requests/assign", headers=self.headers, json={"class_id": item["id"], "request_ids": [second["id"]]}),
        ])
        self.assertEqual(sorted(results), [200, 409])
        self.assertEqual(self.client.get("/staff/enrollments", headers=self.headers, params={"class_id": item["id"], "status": "active"}).json()["total"], 1)

    def test_direct_concurrent_unique_indexes_postgres(self):
        if not self.postgres: self.skipTest("PostgreSQL required")
        barrier = Barrier(2)
        def insert(index):
            with Session(self.engine) as db:
                db.add(RegistrationRequest(
                    student_id=self.student.id,
                    requested_class_id=uuid.UUID((self.requested_class if index == 0 else self.alternative_class)["id"]),
                    status="pending",
                ))
                barrier.wait(timeout=10)
                try:
                    db.commit(); return "ok"
                except IntegrityError as exc:
                    db.rollback(); return exc.orig.sqlstate
        with ThreadPoolExecutor(max_workers=2) as executor:
            self.assertEqual(sorted(executor.map(insert, [0, 1])), ["23505", "ok"])


if __name__ == "__main__":
    unittest.main()
