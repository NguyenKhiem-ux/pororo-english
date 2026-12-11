import os
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from threading import Barrier
from unittest import skipUnless
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import func, inspect, select
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

from test_courses import CourseTestCase, load_migration
from alembic.migration import MigrationContext
from alembic.operations import Operations
import test_demand_management_phase4 as phase4
from app.main import app
from app.models.course import Course
from app.models.english_class import EnglishClass
from app.models.enrollment import Enrollment
from app.models.registration_request import RegistrationRequest, RegistrationRequestHistory
from app.models.teacher_assignment import TeacherAssignment
from app.models.room import Room
from app.models.class_session import ClassSession
from app.services.session_lifecycle import LOCAL_TIMEZONE


class CourseClassLifecycleTests(CourseTestCase):
    demand = phase4.DemandManagementTests.demand
    new_class = phase4.DemandManagementTests.new_class
    assign = phase4.DemandManagementTests.assign
    detail = phase4.DemandManagementTests.detail
    change = phase4.DemandManagementTests.change

    def setUp(self):
        super().setUp()
        self.course = self.create(default_min_students=2, default_max_students=4)
        self.consultant = self.add_user("consultant", "active")
        self.staff = self.auth(self.consultant)
        self.student = self.add_user("student", "active")
        self.student_headers = self.auth(self.student)
        self.first = self.demand(self.student_headers)

    def course_input(self, status="inactive", reason="Course closure"):
        return {key: self.course[key] for key in self.data} | {"status": status, "deactivation_reason": reason}

    def deactivate(self):
        return self.client.put(f"/admin/courses/{self.course['id']}", headers=self.headers, json=self.course_input())

    def cancel(self, item, headers=None, reason="Class cancelled"):
        return self.client.post(f"/admin/classes/{item['id']}/cancel", headers=headers or self.headers, json={"reason": reason})

    def assigned(self):
        item = self.new_class()
        response = self.assign(item)
        self.assertEqual(response.status_code, 200, response.text)
        return item, response.json()["items"][0]

    def class_input(self, item, status):
        return {key: item[key] for key in ("name", "course_id", "min_students", "max_students", "study_pattern", "shift_code", "start_date", "end_date")} | {"status": status}

    def test_deactivation_cancels_waiting_and_blocks_new_writes(self):
        item = self.new_class()
        self.assertEqual(self.client.get(f"/admin/courses/{self.course['id']}/deactivation-check", headers=self.headers).json()["waiting_requests"], 1)
        self.assertEqual(self.deactivate().status_code, 200)
        detail = self.detail()
        self.assertEqual(detail["status"], "cancelled")
        self.assertEqual((detail["history"][-1]["action"], detail["history"][-1]["note"]), ("course_deactivated", "Course closure"))
        self.assertEqual(detail["reviewed_by"], str(self.admin.id))
        self.assertEqual(self.assign(item).status_code, 409)
        self.assertEqual(self.client.post("/staff/classes", headers=self.staff, json={"course_id": self.course["id"], "study_pattern": "246", "shift_code": "evening_1"}).status_code, 409)
        self.assertEqual(self.client.post("/student/registration-requests", headers=self.student_headers, json={"course_id": self.course["id"], "study_pattern": "246", "shift_code": "evening_1"}).status_code, 404)
        self.demand(self.student_headers, self.create())
        self.assertEqual(self.client.get(f"/admin/classes/{item['id']}", headers=self.headers).json()["status"], "pending")

    def test_reason_and_admin_required_for_deactivation_and_delete(self):
        path = f"/admin/courses/{self.course['id']}"
        data = self.course_input(); data.pop("deactivation_reason")
        self.assertEqual(self.client.put(path, headers=self.headers, json=data).status_code, 422)
        self.assertEqual(self.client.delete(path, headers=self.headers).status_code, 422)
        self.assertEqual(self.client.put(path, headers=self.staff, json=self.course_input()).status_code, 403)
        self.assertEqual(self.detail()["status"], "pending")
        self.assertEqual(self.client.get(path, headers=self.headers).json()["status"], "active")

    def test_reactivation_does_not_restore_cancelled_demands(self):
        self.assertEqual(self.deactivate().status_code, 200)
        self.assertEqual(self.client.put(f"/admin/courses/{self.course['id']}", headers=self.headers, json=self.course_input("active")).status_code, 200)
        self.assertEqual(self.detail()["status"], "cancelled")
        self.demand(self.student_headers)

    def test_soft_delete_closes_waiting_and_preserves_classes(self):
        item = self.new_class()
        response = self.client.request("DELETE", f"/admin/courses/{self.course['id']}", headers=self.headers, json={"reason": "Hidden course"})
        self.assertEqual(response.status_code, 204, response.text)
        self.assertEqual(self.detail()["status"], "cancelled")
        self.assertEqual(self.client.get(f"/admin/classes/{item['id']}", headers=self.headers).status_code, 200)
        self.demand(self.student_headers, self.create())

    def test_cancel_and_reassign_preserves_identity_time_wishes_and_enrollment_history(self):
        item, old = self.assigned()
        response = self.cancel(item)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual((response.json()["status"], response.json()["cancelled_by"], response.json()["cancellation_reason"]), ("cancelled", str(self.admin.id), "Class cancelled"))
        self.assertIsNotNone(response.json()["cancelled_at"])
        detail = self.detail()
        self.assertEqual(detail["status"], "pending")
        self.assertIsNone(detail["requested_class_id"])
        for key in ("id", "created_at", "course_id", "study_pattern", "shift_code"):
            self.assertEqual(detail[key], self.first[key])
        self.assertEqual(detail["history"][-1]["related_class_id"], item["id"])
        self.assertEqual(self.client.post("/student/registration-requests", headers=self.student_headers, json={"course_id": self.create()["id"], "study_pattern": "246", "shift_code": "evening_1"}).status_code, 409)
        target = self.new_class()
        assigned = self.assign(target)
        self.assertEqual(assigned.status_code, 200, assigned.text)
        self.assertNotEqual(assigned.json()["items"][0]["id"], old["id"])
        with Session(self.engine) as db:
            rows = db.scalars(select(Enrollment).where(Enrollment.request_id == uuid.UUID(self.first["id"]))).all()
            self.assertEqual(len(rows), 2)
            previous = db.get(Enrollment, uuid.UUID(old["id"]))
            self.assertEqual((previous.status, previous.cancelled_by), ("cancelled", self.admin.id))
            self.assertEqual(sum(row.status == "active" for row in rows), 1)
        self.assertEqual(self.detail()["enrollment"]["class_id"], target["id"])
        student = self.client.get(f"/student/registration-requests/{self.first['id']}", headers=self.student_headers).json()
        self.assertEqual(student["enrollment_class_id"], target["id"])
        classes = self.client.get("/learning-progress/me/classes", headers=self.student_headers)
        self.assertEqual(classes.status_code, 200, classes.text)
        self.assertEqual({row["class_status"] for row in classes.json()["items"]}, {"pending", "cancelled"})
        self.assertEqual(self.client.get("/staff/enrollments", headers=self.staff).json()["total"], 2)

    def test_cancel_full_pending_class_and_preserve_code(self):
        item = self.new_class()
        requests = [self.first] + [self.demand() for _ in range(3)]
        self.assertEqual(self.assign(item, requests).status_code, 200)
        self.assertEqual(self.cancel(item).status_code, 200)
        following = self.new_class()
        self.assertNotEqual(following["name"], item["name"])
        self.assertEqual(self.client.delete(f"/admin/classes/{item['id']}", headers=self.headers).status_code, 409)
        listing = self.client.get("/admin/classes", headers=self.headers, params={"status": "cancelled"}).json()
        self.assertEqual((listing["total"], listing["items"][0]["active_students"]), (1, 0))

    def test_cancel_inactive_course_releases_student(self):
        item, _ = self.assigned()
        self.assertEqual(self.deactivate().status_code, 200)
        self.assertEqual(self.detail()["status"], "approved")
        self.assertEqual(self.cancel(item).status_code, 200)
        self.assertEqual(self.detail()["status"], "cancelled")
        student = self.client.get(f"/student/registration-requests/{self.first['id']}", headers=self.student_headers).json()
        self.assertEqual(student["history"][-1]["note"], "Class cancelled")
        self.demand(self.student_headers, self.create())

    def test_returned_demand_can_adjust_cancel_or_reject(self):
        for action in ("cancel", "reject"):
            with self.subTest(action=action):
                if action == "reject":
                    self.first = self.demand()
                item, _ = self.assigned()
                self.assertEqual(self.cancel(item).status_code, 200)
                changed = self.change("preferences", study_pattern="357", shift_code="evening_2", student_agreed=True, note="Different wishes")
                self.assertEqual(changed.status_code, 200, changed.text)
                response = self.change(action, **({"student_agreed": True, "note": "Student decision"} if action == "cancel" else {"note": "Student decision"}))
                self.assertEqual(response.status_code, 200, response.text)

    def test_admin_only_and_reason_required(self):
        item = self.new_class()
        for role in ("consultant", "teacher", "student"):
            self.assertEqual(self.cancel(item, self.auth(self.add_user(role, "active"))).status_code, 403)
        for reason in ("", "   ", "x" * 501):
            self.assertEqual(self.cancel(item, reason=reason).status_code, 422)
        self.assertEqual(self.cancel(item).status_code, 200)
        self.assertEqual(self.cancel(item).status_code, 409)

    def test_ongoing_and_completed_cannot_cancel(self):
        item = self.new_class()
        for status in ("ongoing", "completed"):
            with Session(self.engine) as db:
                db.get(EnglishClass, uuid.UUID(item["id"])).status = status
                db.commit()
            self.assertEqual(self.cancel(item).status_code, 409)

    def test_direct_put_or_delete_cannot_bypass_cancellation(self):
        item = self.new_class()
        self.assertEqual(self.client.put(f"/admin/classes/{item['id']}", headers=self.headers, json=self.class_input(item, "cancelled")).status_code, 409)
        self.assertEqual(self.client.delete(f"/admin/classes/{item['id']}", headers=self.headers).status_code, 409)
        self.assertEqual(self.client.get(f"/admin/classes/{item['id']}", headers=self.headers).json()["status"], "pending")

    def test_cancelled_class_excluded_and_read_only(self):
        item = self.new_class()
        self.assertEqual(self.cancel(item).status_code, 200)
        self.assertEqual(self.assign(item).status_code, 409)
        self.assertEqual(self.client.put(f"/admin/classes/{item['id']}?action=start", headers=self.headers, json=self.class_input(item, "ongoing")).status_code, 409)
        teacher = self.add_user("teacher", "active")
        self.assertEqual(self.client.post("/admin/teacher-assignments", headers=self.headers, json={"class_id": item["id"], "teacher_id": str(teacher.id)}).status_code, 409)
        rows = self.client.get("/scheduling/classes", headers=self.headers).json()["items"]
        self.assertNotIn(item["id"], {row["id"] for row in rows})
        suitable = self.client.get("/staff/registration-classes", headers=self.staff)
        self.assertEqual(suitable.status_code, 200, suitable.text)
        self.assertNotIn(item["id"], {row["id"] for row in suitable.json()["items"]})

    def test_inactive_course_pending_can_start_and_ongoing_continues(self):
        item, _ = self.assigned()
        second = self.demand()
        self.assertEqual(self.assign(item, [second]).status_code, 200)
        teacher, _ = self.assign_teacher(item)
        self.assertEqual(self.deactivate().status_code, 200)
        response = self.client.put(f"/admin/classes/{item['id']}?action=start", headers=self.headers, json=self.class_input(item, "ongoing"))
        self.assertEqual(response.status_code, 200, response.text)
        today = datetime.now(LOCAL_TIMEZONE).date()
        monday = today + timedelta(days=7 - today.weekday())
        self.assertEqual(response.json()["start_date"], str(monday))
        self.assertEqual(self.client.get("/scheduling/classes", headers=self.headers).status_code, 200)
        with Session(self.engine) as db:
            room = Room(name="Phase 5 room", capacity=20)
            db.add(room); db.commit(); room_id = str(room.id)
        plan = {"week_start": str(monday), "items": [{"class_id": item["id"], "session_date": str(monday), "shift_code": "evening_1", "room_id": room_id}]}
        scheduled = self.client.post("/scheduling/week", headers=self.headers, json=plan)
        self.assertEqual(scheduled.status_code, 201, scheduled.text)
        self.assertEqual(self.client.get("/learning-progress/me/classes", headers=self.student_headers).json()["items"][0]["class_status"], "ongoing")
        self.assertEqual(self.cancel(item).status_code, 409)

    def test_cancelled_class_rejects_schedule_and_learning_writes(self):
        item, _ = self.assigned()
        teacher, _ = self.assign_teacher(item)
        teacher_headers = self.auth(teacher)
        with Session(self.engine) as db:
            room = Room(name="Closed class room", capacity=20)
            db.add(room); db.commit(); room_id = str(room.id)
        self.assertEqual(self.cancel(item).status_code, 200)
        today = datetime.now(LOCAL_TIMEZONE).date()
        monday = today + timedelta(days=7 - today.weekday())
        response = self.client.post("/scheduling/week", headers=self.headers, json={"week_start": str(monday), "items": [{"class_id": item["id"], "session_date": str(monday), "shift_code": "evening_1", "room_id": room_id}]})
        self.assertEqual(response.status_code, 409, response.text)
        response = self.client.patch(f"/classes/{item['id']}/learning-results/{self.student.id}", headers=teacher_headers, json={"comment": "Must not write"})
        self.assertIn(response.status_code, (403, 409), response.text)
        with Session(self.engine) as db:
            self.assertEqual(db.scalar(select(func.count()).select_from(ClassSession)), 0)

    def test_phase5_migration_roundtrip_preserves_rows_and_downgrade_guard(self):
        item, old = self.assigned()
        tables = ("english_classes", "enrollments", "registration_requests", "registration_request_history")
        with self.engine.begin() as connection:
            original_columns = {table: [c["name"] for c in inspect(connection).get_columns(table) if c["name"] not in ("cancelled_by", "cancelled_at", "cancellation_reason") or table != "english_classes"] for table in tables}
            def rows():
                return {table: connection.exec_driver_sql(f"SELECT {','.join(original_columns[table])} FROM {table} ORDER BY id").mappings().all() for table in tables}
            before = rows()
            migration = load_migration("d74a9c3e520f_class_cancellation.py")
            with Operations.context(MigrationContext.configure(connection)):
                migration.downgrade(); migration.upgrade()
            self.assertEqual(before, rows())
        self.assertEqual(self.cancel(item).status_code, 200)
        with self.engine.begin() as connection, Operations.context(MigrationContext.configure(connection)):
            with self.assertRaises(RuntimeError):
                migration.downgrade()

    def test_deactivation_rollback_does_not_cancel_waiting(self):
        error = OperationalError("commit", {}, Exception("unavailable"))
        with patch("sqlalchemy.orm.Session.commit", side_effect=error):
            response = self.deactivate()
        self.assertEqual(response.status_code, 503, response.text)
        self.assertEqual(self.detail()["status"], "pending")
        with Session(self.engine) as db:
            self.assertEqual(db.get(Course, uuid.UUID(self.course["id"])).status, "active")
            self.assertEqual(db.scalar(select(func.count()).select_from(RegistrationRequestHistory).where(RegistrationRequestHistory.action == "course_deactivated")), 0)

    def test_teacher_assignment_history_retained(self):
        item = self.new_class()
        _, assignment = self.assign_teacher(item)
        self.assertEqual(self.cancel(item).status_code, 200)
        with Session(self.engine) as db:
            row = db.get(TeacherAssignment, uuid.UUID(assignment["id"]))
            self.assertEqual(row.status, "cancelled")
            self.assertIsNotNone(row.cancelled_at)

    def test_active_request_index_preserves_history(self):
        item, old = self.assigned()
        with Session(self.engine) as db:
            db.add(Enrollment(request_id=uuid.UUID(self.first["id"]), student_id=self.student.id, class_id=uuid.UUID(self.new_class()["id"]), status="active"))
            with self.assertRaises(IntegrityError):
                db.commit()
            db.rollback()
            indexes = inspect(db.connection()).get_indexes("enrollments")
            self.assertTrue(any(i["name"] == "uq_enrollments_active_request" and i["unique"] for i in indexes))
        self.assertEqual(self.cancel(item).status_code, 200)
        self.assertEqual(self.assign(self.new_class()).status_code, 200)
        with Session(self.engine) as db:
            self.assertEqual(db.get(Enrollment, uuid.UUID(old["id"])).status, "cancelled")

    def test_legacy_mismatch_rejected_without_partial_changes(self):
        item, old = self.assigned()
        with Session(self.engine) as db:
            db.get(RegistrationRequest, uuid.UUID(self.first["id"])).course_id = uuid.UUID(self.create()["id"])
            db.commit()
        self.assertEqual(self.cancel(item).status_code, 409)
        with Session(self.engine) as db:
            self.assertEqual(db.get(EnglishClass, uuid.UUID(item["id"])).status, "pending")
            self.assertEqual(db.get(Enrollment, uuid.UUID(old["id"])).status, "active")
            self.assertEqual(db.scalar(select(func.count()).select_from(RegistrationRequestHistory).where(RegistrationRequestHistory.action == "class_cancelled")), 0)

    def test_rollback_on_commit_failure(self):
        item, old = self.assigned()
        error = OperationalError("commit", {}, Exception("unavailable"))
        with patch("sqlalchemy.orm.Session.commit", side_effect=error):
            response = self.cancel(item)
        self.assertEqual(response.status_code, 503, response.text)
        with Session(self.engine) as db:
            self.assertEqual(db.get(EnglishClass, uuid.UUID(item["id"])).status, "pending")
            self.assertEqual(db.get(Enrollment, uuid.UUID(old["id"])).status, "active")
            self.assertEqual(db.get(RegistrationRequest, uuid.UUID(self.first["id"])).status, "approved")

    @skipUnless(os.getenv("STAFF_TEST_POSTGRES") == "1", "Real PostgreSQL row locks")
    def test_concurrent_deactivate_assign_cancel_start_create(self):
        for race in ("assign_deactivate", "create_deactivate", "cancel_assign", "cancel_start", "cancel_deactivate", "two_assignments"):
            with self.subTest(race=race):
                self.setUp()
                item = self.new_class()
                if race == "cancel_start":
                    self.prepare_start(item)
                barrier = Barrier(2)
                def request(operation):
                    with TestClient(app) as client:
                        barrier.wait(timeout=10)
                        if operation == "deactivate":
                            return client.put(f"/admin/courses/{self.course['id']}", headers=self.headers, json=self.course_input()).status_code
                        if operation == "cancel":
                            return client.post(f"/admin/classes/{item['id']}/cancel", headers=self.headers, json={"reason": "Race cancellation"}).status_code
                        if operation == "start":
                            return client.put(f"/admin/classes/{item['id']}?action=start", headers=self.headers, json=self.class_input(item, "ongoing")).status_code
                        if operation == "create":
                            return client.post("/staff/classes", headers=self.staff, json={"course_id": self.course["id"], "study_pattern": "246", "shift_code": "evening_1"}).status_code
                        return client.post("/staff/registration-requests/assign", headers=self.staff, json={"class_id": item["id"], "request_ids": [self.first["id"]]}).status_code
                operations = {"assign_deactivate": ["assign", "deactivate"], "create_deactivate": ["create", "deactivate"], "cancel_assign": ["cancel", "assign"], "cancel_start": ["cancel", "start"], "cancel_deactivate": ["cancel", "deactivate"], "two_assignments": ["assign", "assign"]}[race]
                with ThreadPoolExecutor(max_workers=2) as pool:
                    statuses = list(pool.map(request, operations))
                self.assertTrue(all(s in (200, 201, 409) for s in statuses), statuses)
                if race in ("cancel_start", "two_assignments"):
                    self.assertEqual(sorted(statuses), [200, 409])
                with Session(self.engine) as db:
                    current = db.get(EnglishClass, uuid.UUID(item["id"]))
                    if current.status == "cancelled":
                        self.assertEqual(db.scalar(select(func.count()).select_from(Enrollment).where(Enrollment.class_id == current.id, Enrollment.status == "active")), 0)
                    if db.get(Course, uuid.UUID(self.course["id"])).status == "inactive":
                        self.assertEqual(db.scalar(select(func.count()).select_from(RegistrationRequest).where(RegistrationRequest.course_id == uuid.UUID(self.course["id"]), RegistrationRequest.status == "pending")), 0)
