import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from threading import Barrier
from unittest import skipUnless
from unittest.mock import patch
import os

from alembic.migration import MigrationContext
from alembic.operations import Operations
from fastapi.testclient import TestClient
from sqlalchemy import func, inspect, select
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

from test_courses import CourseTestCase, load_migration
from app.main import app
from app.models.course import Course
from app.models.enrollment import Enrollment
from app.models.english_class import EnglishClass
from app.models.registration_request import RegistrationRequest, RegistrationRequestHistory


class CourseRegistrationTests(CourseTestCase):
    def setUp(self):
        super().setUp()
        self.course = self.create()
        self.student = self.add_user("student", "active")
        self.student_headers = self.auth(self.student)
        self.consultant = self.add_user("consultant", "active")
        self.consultant_headers = self.auth(self.consultant)

    def submit(self, course=None, headers=None, **changes):
        return self.client.post("/student/registration-requests", headers=headers or self.student_headers, json={
            "course_id": (course or self.course)["id"], "study_pattern": "246", "shift_code": "evening_1", **changes,
        })

    def legacy(self, student=None, class_status="pending", request_status="approved", enrollment_status="active", course=None):
        student = student or self.student
        with Session(self.engine, expire_on_commit=False) as db:
            item = EnglishClass(name="Legacy " + uuid.uuid4().hex, course_id=uuid.UUID((course or self.course)["id"]),
                                study_pattern="357", shift_code="evening_2", min_students=1, max_students=20,
                                status=class_status)
            db.add(item)
            db.flush()
            request = RegistrationRequest(student_id=student.id, requested_class_id=item.id, status=request_status)
            if request_status in ("approved", "rejected"):
                request.reviewed_by = self.consultant.id
                request.reviewed_at = datetime.now(timezone.utc)
            if request_status in ("awaiting_student_confirmation", "student_confirmed"):
                request.proposed_class_id = item.id
            db.add(request)
            db.flush()
            db.add(RegistrationRequestHistory(request_id=request.id, actor_id=student.id, action="submit", to_status="pending", related_class_id=item.id))
            enrollment = None
            if enrollment_status:
                enrollment = Enrollment(request_id=request.id, student_id=student.id, class_id=item.id, status=enrollment_status)
                if enrollment_status == "cancelled":
                    enrollment.cancelled_by = self.consultant.id
                    enrollment.cancelled_at = datetime.now(timezone.utc)
                db.add(enrollment)
            db.commit()
            return item, request, enrollment

    def catalog(self, **params):
        response = self.client.get("/student/registration-courses", headers=self.student_headers, params=params)
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def test_active_catalog_independent_of_classes_and_configuration(self):
        inactive = self.create(status="inactive")
        deleted = self.create()
        with Session(self.engine) as db:
            db.get(Course, uuid.UUID(deleted["id"])).deleted_at = datetime.now(timezone.utc)
            legacy = Course(name="Legacy unconfigured", program="Legacy", duration_months=1, standard_tuition=0)
            db.add(legacy)
            db.commit()
            legacy_id = str(legacy.id)
        page = self.catalog()
        self.assertEqual({row["id"] for row in page["items"]}, {self.course["id"], legacy_id})
        self.assertIsNone(page["registration_block_reason"])
        self.assertNotIn("remaining_slots", page["items"][0])
        self.assertNotIn(inactive["id"], {row["id"] for row in page["items"]})
        self.assertEqual(self.catalog(q=self.course["code"], limit=1)["total"], 1)
        self.assertEqual(self.catalog(q="%_")["total"], 0)

    def test_inactive_deleted_and_unknown_course_denied(self):
        inactive = self.create(status="inactive")
        deleted = self.create()
        with Session(self.engine) as db:
            db.get(Course, uuid.UUID(deleted["id"])).deleted_at = datetime.now(timezone.utc)
            db.commit()
        for course in (inactive, deleted, {"id": str(uuid.uuid4())}):
            self.assertEqual(self.submit(course).status_code, 404)
        with Session(self.engine) as db:
            self.assertEqual(db.scalar(select(func.count()).select_from(RegistrationRequest)), 0)

    def test_submit_without_classes_saves_only_demand_and_history(self):
        response = self.submit()
        self.assertEqual(response.status_code, 201, response.text)
        demand = response.json()
        self.assertEqual(demand["student_id"], str(self.student.id))
        self.assertEqual(demand["course_id"], self.course["id"])
        self.assertEqual(demand["requested_course_name"], self.course["name"])
        self.assertEqual((demand["study_pattern"], demand["shift_code"], demand["status"]), ("246", "evening_1", "pending"))
        self.assertIsNone(demand["requested_class_id"])
        self.assertIsNone(demand["proposed_class_id"])
        self.assertIsNone(demand["reviewed_at"])
        self.assertEqual([event["action"] for event in demand["history"]], ["submit"])
        self.assertIsNone(demand["history"][0]["related_class_id"])
        with Session(self.engine) as db:
            self.assertEqual(db.scalar(select(func.count()).select_from(EnglishClass)), 0)
            self.assertEqual(db.scalar(select(func.count()).select_from(Enrollment)), 0)

    def test_all_four_preferences_for_each_active_course(self):
        for course in (self.course, self.create(name="Another")):
            for pattern in ("246", "357"):
                for shift in ("evening_1", "evening_2"):
                    headers = self.auth(self.add_user("student", "active"))
                    response = self.submit(course, headers, study_pattern=pattern, shift_code=shift)
                    self.assertEqual(response.status_code, 201, response.text)
                    self.assertEqual((response.json()["study_pattern"], response.json()["shift_code"]), (pattern, shift))

    def test_required_and_invalid_preferences_rejected(self):
        valid = {"course_id": self.course["id"], "study_pattern": "246", "shift_code": "evening_1"}
        bodies = [{key: value for key, value in valid.items() if key != field} for field in valid]
        bodies += [{**valid, field: value} for field, value in (
            ("study_pattern", "247"), ("study_pattern", ""), ("study_pattern", None),
            ("shift_code", "morning"), ("shift_code", None), ("course_id", "invalid"),
            ("student_id", str(self.admin.id)), ("status", "approved"), ("class_id", str(uuid.uuid4())),
        )]
        for body in bodies:
            self.assertEqual(self.client.post("/student/registration-requests", headers=self.student_headers, json=body).status_code, 422)

    def test_open_demand_blocks_same_and_other_courses_but_allows_browsing(self):
        self.assertEqual(self.submit().status_code, 201)
        other = self.create(name="Second")
        for course in (self.course, other):
            self.assertEqual(self.submit(course).status_code, 409)
        page = self.catalog()
        self.assertEqual(page["total"], 2)
        self.assertIn("chờ xếp lớp", page["registration_block_reason"])

    def test_legacy_open_statuses_also_block_new_demand(self):
        for status in ("pending", "awaiting_student_confirmation", "student_confirmed"):
            student = self.add_user("student", "active")
            self.legacy(student=student, request_status=status, enrollment_status=None)
            self.assertEqual(self.submit(headers=self.auth(student)).status_code, 409)

    def test_active_pending_and_ongoing_enrollments_block_new_demand(self):
        for status in ("pending", "ongoing"):
            student = self.add_user("student", "active")
            self.legacy(student=student, class_status=status)
            self.assertEqual(self.submit(headers=self.auth(student)).status_code, 409)
        self.legacy()
        self.assertIsNotNone(self.catalog()["registration_block_reason"])

    def test_completed_enrollment_allows_same_course_retake_and_preserves_record(self):
        item, old, enrollment = self.legacy(class_status="completed")
        self.assertEqual(self.submit().status_code, 201)
        with Session(self.engine) as db:
            self.assertEqual(db.get(Enrollment, enrollment.id).status, "active")
            self.assertEqual(db.get(RegistrationRequest, old.id).status, "approved")
            self.assertEqual(db.get(EnglishClass, item.id).status, "completed")

    def test_completed_enrollment_allows_different_course(self):
        self.legacy(class_status="completed")
        self.assertEqual(self.submit(self.create(name="Next")).status_code, 201)

    def test_rejected_legacy_request_releases_registration(self):
        self.legacy(request_status="rejected", enrollment_status=None)
        self.assertEqual(self.submit().status_code, 201)

    def test_cancelled_legacy_enrollment_releases_registration(self):
        _, _, enrollment = self.legacy()
        response = self.client.post(f"/staff/enrollments/{enrollment.id}/cancel", headers=self.consultant_headers)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(self.submit().status_code, 201)

    @skipUnless(os.getenv("STAFF_TEST_POSTGRES") == "1", "Row-lock concurrency requires isolated PostgreSQL")
    def test_concurrent_demands_only_one_succeeds(self):
        other = self.create(name="Concurrent course")
        barrier = Barrier(2)
        def send(course):
            with TestClient(app) as client:
                barrier.wait(timeout=10)
                return client.post("/student/registration-requests", headers=self.student_headers, json={
                    "course_id": course["id"], "study_pattern": "246", "shift_code": "evening_2",
                }).status_code
        with ThreadPoolExecutor(max_workers=2) as pool:
            codes = list(pool.map(send, (self.course, other)))
        self.assertEqual(sorted(codes), [201, 409])
        with Session(self.engine) as db:
            self.assertEqual(db.scalar(select(func.count()).select_from(RegistrationRequest)), 1)
            self.assertEqual(db.scalar(select(func.count()).select_from(RegistrationRequestHistory)), 1)

    def test_no_student_edit_cancel_or_old_class_bypass(self):
        request = self.submit().json()
        for method in ("put", "patch", "delete"):
            response = getattr(self.client, method)(f"/student/registration-requests/{request['id']}", headers=self.student_headers)
            self.assertEqual(response.status_code, 405)
        for action in ("cancel", "edit"):
            self.assertEqual(self.client.post(f"/student/registration-requests/{request['id']}/{action}", headers=self.student_headers).status_code, 404)
        for action in ("confirm", "reject-proposal"):
            self.assertEqual(self.client.post(f"/student/registration-requests/{request['id']}/{action}", headers=self.student_headers).status_code, 410)
        self.assertEqual(self.client.get("/student/registration-classes", headers=self.student_headers).status_code, 410)
        self.assertEqual(self.client.post("/student/registration-requests", headers=self.student_headers, json={"class_id": str(uuid.uuid4())}).status_code, 422)
        self.assertEqual(self.client.get("/student/registration-requests", headers=self.student_headers).json()["items"][0], request)

    def test_new_and_legacy_read_endpoints_and_ownership(self):
        self.legacy(class_status="completed")
        request = self.submit().json()
        for path in ("/student/registration-requests", "/student/registration-requests/summary", f"/student/registration-requests/{request['id']}"):
            response = self.client.get(path, headers=self.student_headers)
            self.assertEqual(response.status_code, 200, response.text)
        summary = self.client.get("/student/registration-requests/summary", headers=self.student_headers).json()
        self.assertEqual(summary["total"], 2)
        self.assertEqual(summary["items"][0]["requested_class_id"], None)
        self.assertEqual(summary["items"][0]["study_pattern"], "246")
        other = self.auth(self.add_user("student", "active"))
        self.assertEqual(self.client.get(f"/student/registration-requests/{request['id']}", headers=other).status_code, 404)
        self.assertEqual(self.client.get("/student/registration-requests/summary", headers=other).json()["total"], 0)
        for headers in (self.headers, self.consultant_headers):
            for path in ("/staff/registration-requests", f"/staff/registration-requests?q={self.course['name']}", f"/staff/registration-requests/{request['id']}", "/staff/enrollments", "/staff/registration-classes"):
                response = self.client.get(path, headers=headers)
                self.assertEqual(response.status_code, 200, response.text)
            detail = self.client.get(f"/staff/registration-requests/{request['id']}", headers=headers).json()
            self.assertIsNone(detail["requested_class"])
            self.assertIsNone(detail["enrollment"])
            for action in ("approve", "reject"):
                self.assertEqual(self.client.post(f"/staff/registration-requests/{request['id']}/{action}", headers=headers).status_code, 409 if action == "approve" else 422)

    def test_legacy_approval_preserved_and_cannot_create_second_participation(self):
        _, request, _ = self.legacy(request_status="pending", enrollment_status=None)
        response = self.client.post(f"/staff/registration-requests/{request.id}/approve", headers=self.consultant_headers)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(self.submit().status_code, 409)
        _, second, _ = self.legacy(request_status="pending", enrollment_status=None)
        self.assertEqual(self.client.post(f"/staff/registration-requests/{second.id}/approve", headers=self.headers).status_code, 409)

    def test_permissions_unchanged(self):
        self.assertEqual(self.client.get("/student/registration-courses").status_code, 401)
        for role in ("admin", "consultant", "teacher"):
            headers = self.auth(self.add_user(role, "active"))
            self.assertEqual(self.submit(headers=headers).status_code, 403)
            self.assertEqual(self.client.get("/student/registration-courses", headers=headers).status_code, 403)
        for path in ("/admin/courses", "/admin/classes", "/staff/registration-requests", "/staff/enrollments"):
            self.assertEqual(self.client.get(path, headers=self.student_headers).status_code, 403)
        self.assertEqual(self.submit(headers=self.role_headers("student", "inactive")).status_code, 403)

    def test_failed_commit_rolls_back_demand_and_history(self):
        with patch.object(Session, "commit", side_effect=OperationalError("private", {}, Exception("private"))):
            response = self.submit()
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("private", response.text)
        with Session(self.engine) as db:
            self.assertEqual(db.scalar(select(func.count()).select_from(RegistrationRequest)), 0)
            self.assertEqual(db.scalar(select(func.count()).select_from(RegistrationRequestHistory)), 0)

    def test_database_constraint_rejects_partial_and_invalid_demand(self):
        for fields in ({}, {"study_pattern": "246"}, {"study_pattern": "invalid", "shift_code": "evening_1"}):
            with Session(self.engine) as db:
                db.add(RegistrationRequest(student_id=self.student.id, course_id=uuid.UUID(self.course["id"]), **fields))
                with self.assertRaises(IntegrityError):
                    db.commit()

    def test_migration_downgrade_upgrade_preserves_legacy_rows_and_refuses_demand_loss(self):
        item, request, enrollment = self.legacy()
        tables = ("registration_requests", "registration_request_history", "enrollments", "english_classes", "courses")
        with self.engine.begin() as connection:
            before = {table: connection.exec_driver_sql(f"SELECT * FROM {table} ORDER BY id").mappings().all() for table in tables}
            with Operations.context(MigrationContext.configure(connection)):
                migration = load_migration("b52e7a9c301d_course_registration_demands.py")
                migration.downgrade()
                self.assertFalse(next(c for c in inspect(connection).get_columns("registration_requests") if c["name"] == "requested_class_id")["nullable"])
                migration.upgrade()
            after = {table: connection.exec_driver_sql(f"SELECT * FROM {table} ORDER BY id").mappings().all() for table in tables}
            self.assertEqual(before, after)
        self.assertEqual(self.client.get(f"/student/registration-requests/{request.id}", headers=self.student_headers).status_code, 200)
        other = self.auth(self.add_user("student", "active"))
        self.assertEqual(self.submit(headers=other).status_code, 201)
        with self.engine.begin() as connection:
            with Operations.context(MigrationContext.configure(connection)):
                with self.assertRaises(RuntimeError):
                    migration.downgrade()
