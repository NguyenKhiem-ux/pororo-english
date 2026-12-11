import os
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from threading import Barrier
from unittest import skipUnless
from unittest.mock import patch

from alembic.migration import MigrationContext
from alembic.operations import Operations
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from test_courses import CourseTestCase, load_migration
import test_course_reservations_phase6 as phase6
from app.main import app
from app.models.attendance import Attendance
from app.models.class_session import ClassSession
from app.models.course_reservation import CourseReservation
from app.models.enrollment import Enrollment
from app.models.english_class import EnglishClass
from app.models.learning_result import LearningResult
from app.models.registration_request import RegistrationRequest, RegistrationRequestHistory


class StudentDropoutTests(CourseTestCase):
    demand = phase6.CourseReservationTests.demand
    new_class = phase6.CourseReservationTests.new_class
    assign = phase6.CourseReservationTests.assign
    assigned = phase6.CourseReservationTests.assigned
    sessions = phase6.CourseReservationTests.sessions
    class_input = phase6.CourseReservationTests.class_input
    submit = phase6.CourseReservationTests.submit
    decision = phase6.CourseReservationTests.decision
    resume = phase6.CourseReservationTests.resume

    def setUp(self):
        super().setUp()
        self.course = self.create(default_min_students=2, default_max_students=4)
        self.consultant = self.add_user("consultant", "active")
        self.staff = self.auth(self.consultant)
        self.student = self.add_user("student", "active")
        self.student_headers = self.auth(self.student)
        self.first = self.demand(self.student_headers)
        self.item, self.enrollment = self.assigned()
        self.sessions(3)
        with Session(self.engine) as db:
            db.add(LearningResult(class_id=uuid.UUID(self.item["id"]), student_id=self.student.id,
                                 midterm_score=7, comment="Keep original comment", updated_by=self.teacher_id))
            db.commit()

    def path(self, enrollment=None, item=None):
        return f"/teacher/classes/{(item or self.item)['id']}/enrollments/{(enrollment or self.enrollment)['id']}/dropout"

    def mark(self, value=True, headers=None):
        return self.client.patch(self.path(), headers=headers or self.teacher_headers, json={"is_dropped_out": value})

    def completion(self, token=None):
        current = self.client.get(f"/admin/classes/{self.item['id']}", headers=self.headers).json()
        path = f"/admin/classes/{self.item['id']}" + (f"?missing_final_scores_token={token}" if token else "")
        return self.client.put(path, headers=self.headers, json=self.class_input(current, "completed"))

    def reduce_to_two(self):
        with Session(self.engine) as db:
            third = db.get(ClassSession, self.session_ids[-1])
            third.status, third.confirmed_at, third.confirmed_by = "scheduled", None, None
            db.commit()

    def reason(self):
        response = self.client.patch(f"/classes/{self.item['id']}/learning-results/{self.student.id}", headers=self.teacher_headers,
                                     json={"missing_final_reason": "Học viên bỏ học"})
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def test_assigned_teacher_marks_from_third_confirmed_session(self):
        response = self.mark()
        self.assertEqual(response.status_code, 200, response.text)
        data = response.json()
        self.assertTrue(data["is_dropped_out"])
        self.assertEqual(data["dropped_out_by"], str(self.teacher_id))
        self.assertIsNotNone(data["dropped_out_at"])
        self.assertEqual((data["id"], data["status"]), (self.enrollment["id"], "active"))
        self.assertEqual(self.mark().status_code, 409)

    def test_fewer_than_three_confirmed_sessions_rejected(self):
        self.reduce_to_two()
        self.assertEqual(self.mark().status_code, 409)
        with Session(self.engine) as db:
            self.assertFalse(db.get(Enrollment, uuid.UUID(self.enrollment["id"])).is_dropped_out)
            self.assertEqual(db.scalar(select(func.count()).select_from(RegistrationRequestHistory).where(RegistrationRequestHistory.action == "dropout_marked")), 0)

    def test_pending_cancelled_completed_rejected(self):
        for status in ("pending", "cancelled", "completed"):
            with self.subTest(status=status), Session(self.engine) as db:
                item = db.get(EnglishClass, uuid.UUID(self.item["id"]))
                item.status = status
                item.cancelled_by = self.admin.id if status == "cancelled" else None
                item.cancelled_at = datetime.now(timezone.utc) if status == "cancelled" else None
                item.cancellation_reason = "Fixture cancelled" if status == "cancelled" else None
                db.commit()
                self.assertEqual(self.mark().status_code, 409)

    def test_roles_scope_ownership_and_payload(self):
        for role in ("admin", "consultant", "student", "teacher"):
            with self.subTest(role=role):
                self.assertEqual(self.mark(headers=self.auth(self.add_user(role, "active"))).status_code, 403)
        self.assertEqual(self.client.patch(self.path(), json={"is_dropped_out": True}).status_code, 401)
        for value in (None, "true", 1):
            self.assertEqual(self.client.patch(self.path(), headers=self.teacher_headers, json={"is_dropped_out": value}).status_code, 422)
        self.assertEqual(self.client.patch(self.path(item=self.new_class()), headers=self.teacher_headers, json={"is_dropped_out": True}).status_code, 404)
        self.assertEqual(self.client.patch(self.path(), headers=self.teacher_headers, json={"is_dropped_out": True, "student_id": str(self.student.id)}).status_code, 422)

    def test_mark_preserves_enrollment_request_capacity_and_learning_rows(self):
        with self.engine.connect() as c:
            request_before = c.exec_driver_sql("SELECT * FROM registration_requests ORDER BY id").mappings().all()
            attendance_before = c.exec_driver_sql(f"SELECT * FROM {Attendance.__tablename__} ORDER BY id").mappings().all()
            result_before = c.exec_driver_sql("SELECT * FROM learning_results ORDER BY id").mappings().all()
        self.assertEqual(self.mark().status_code, 200)
        with self.engine.connect() as c:
            self.assertEqual(request_before, c.exec_driver_sql("SELECT * FROM registration_requests ORDER BY id").mappings().all())
            self.assertEqual(attendance_before, c.exec_driver_sql(f"SELECT * FROM {Attendance.__tablename__} ORDER BY id").mappings().all())
            self.assertEqual(result_before, c.exec_driver_sql("SELECT * FROM learning_results ORDER BY id").mappings().all())
            self.assertEqual(c.exec_driver_sql("SELECT count(*) FROM course_reservations").scalar_one(), 0)
        listing = self.client.get("/admin/classes", headers=self.headers).json()
        self.assertEqual(listing["items"][0]["active_students"], 1)
        summary = self.client.get("/staff/registration-requests/demand-summary", headers=self.staff).json()
        self.assertEqual(summary["total_waiting_students"], 0)

    def test_dropout_still_in_roster_and_attendance_recorded_manually(self):
        self.assertEqual(self.mark().status_code, 200)
        session_id = self.session_ids[-1]
        roster = self.client.get(f"/class-sessions/{session_id}/attendance", headers=self.teacher_headers)
        self.assertEqual(roster.status_code, 200, roster.text)
        self.assertTrue(roster.json()["items"][0]["is_dropped_out"])
        marked = self.client.put(f"/class-sessions/{session_id}/attendance/{self.student.id}", headers=self.teacher_headers,
                                 json={"status": "absent", "note": "Recorded by teacher"})
        self.assertEqual(marked.status_code, 200, marked.text)
        with Session(self.engine) as db:
            self.assertEqual(db.scalar(select(func.count()).select_from(Attendance)), 3)
            self.assertEqual(db.scalar(select(func.count()).select_from(Attendance).where(Attendance.status == "absent")), 1)

    def test_registration_blocked_until_class_completed(self):
        self.assertEqual(self.mark().status_code, 200)
        other = self.create()
        body = {"course_id": other["id"], "study_pattern": "246", "shift_code": "evening_1"}
        self.assertEqual(self.client.post("/student/registration-requests", headers=self.student_headers, json=body).status_code, 409)
        self.reason()
        check = self.client.get(f"/admin/classes/{self.item['id']}/completion-check", headers=self.headers).json()
        self.assertEqual(self.completion(check["missing_final_scores_token"]).status_code, 200)
        self.assertEqual(self.client.post("/student/registration-requests", headers=self.student_headers, json=body).status_code, 201)

    def test_reverse_keeps_same_enrollment_and_both_audit_events(self):
        first = self.mark(); self.assertEqual(first.status_code, 200)
        response = self.mark(False)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["id"], self.enrollment["id"])
        self.assertFalse(response.json()["is_dropped_out"])
        self.assertIsNone(response.json()["dropped_out_at"])
        self.assertIsNone(response.json()["dropped_out_by"])
        self.assertEqual(self.mark(False).status_code, 409)
        with Session(self.engine) as db:
            history = db.scalars(select(RegistrationRequestHistory).where(RegistrationRequestHistory.enrollment_id == uuid.UUID(self.enrollment["id"]))).all()
            self.assertEqual({row.action for row in history}, {"dropout_marked", "dropout_reversed"})
            self.assertTrue(all(row.actor_id == self.teacher_id and row.created_at is not None for row in history))
            self.assertEqual(db.scalar(select(func.count()).select_from(Enrollment)), 1)

    def test_no_mark_or_reverse_after_real_completion(self):
        self.assertEqual(self.mark().status_code, 200)
        self.reason()
        check = self.client.get(f"/admin/classes/{self.item['id']}/completion-check", headers=self.headers).json()
        completed = self.completion(check["missing_final_scores_token"])
        self.assertEqual(completed.status_code, 200, completed.text)
        self.assertIn(self.mark(False).status_code, (403, 409))
        self.assertIn(self.mark().status_code, (403, 409))
        with Session(self.engine) as db:
            self.assertTrue(db.get(Enrollment, uuid.UUID(self.enrollment["id"])).is_dropped_out)

    def test_fix01_keeps_dropout_in_evaluation_requires_reason_and_admin_confirmation(self):
        self.assertEqual(self.mark().status_code, 200)
        check = self.client.get(f"/admin/classes/{self.item['id']}/completion-check", headers=self.headers).json()
        self.assertEqual(check["class_summary"]["evaluation_students"], 1)
        self.assertEqual(check["unexplained_missing_final_count"], 1)
        self.assertEqual(self.completion().status_code, 409)
        result = self.reason()
        self.assertIsNone(result["final_score"])
        self.assertEqual(result["missing_final_reason"], "Học viên bỏ học")
        self.assertEqual(self.completion().status_code, 409)
        check = self.client.get(f"/admin/classes/{self.item['id']}/completion-check", headers=self.headers).json()
        self.assertEqual(check["missing_final_students"][0]["missing_final_reason"], "Học viên bỏ học")
        self.assertTrue(check["requires_missing_final_confirmation"])
        response = self.completion(check["missing_final_scores_token"])
        self.assertEqual(response.status_code, 200, response.text)

    def test_zero_and_existing_scores_are_not_overwritten(self):
        result = self.client.patch(f"/classes/{self.item['id']}/learning-results/{self.student.id}", headers=self.teacher_headers,
                                   json={"final_score": 0})
        self.assertEqual(result.status_code, 200, result.text)
        before = result.json()
        self.assertEqual(self.mark().status_code, 200)
        self.assertEqual(self.mark(False).status_code, 200)
        with Session(self.engine) as db:
            saved = db.get(LearningResult, uuid.UUID(before["id"]))
            self.assertEqual(saved.final_score, 0)
            self.assertEqual(saved.midterm_score, 7)
            self.assertEqual(saved.comment, "Keep original comment")
            self.assertIsNone(saved.missing_final_reason)

    def test_fix01_stale_missing_final_confirmation_rejected_after_teacher_changes_reason(self):
        self.assertEqual(self.mark().status_code, 200)
        self.reason()
        path = f"/admin/classes/{self.item['id']}/completion-check"
        old = self.client.get(path, headers=self.headers).json()["missing_final_scores_token"]
        changed = self.client.patch(f"/classes/{self.item['id']}/learning-results/{self.student.id}", headers=self.teacher_headers,
                                    json={"missing_final_reason": "Học viên bỏ học; giáo viên đã xác minh lại"})
        self.assertEqual(changed.status_code, 200, changed.text)
        current = self.client.get(path, headers=self.headers).json()["missing_final_scores_token"]
        self.assertNotEqual(old, current)
        self.assertEqual(self.completion(old).status_code, 409)
        self.assertEqual(self.client.get(f"/admin/classes/{self.item['id']}", headers=self.headers).json()["status"], "ongoing")
        self.assertEqual(self.completion(current).status_code, 200)

    def test_valid_reservation_snapshot_survives_dropout_and_resume_is_new_state(self):
        self.reduce_to_two(); reservation = self.submit()
        response = self.client.post(f"/class-sessions/{self.session_ids[-1]}/confirm", headers=self.teacher_headers)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(self.mark().status_code, 200)
        approved = self.decision(reservation)
        self.assertEqual(approved.status_code, 200, approved.text)
        self.assertEqual(approved.json()["completed_sessions_at_request"], 2)
        with Session(self.engine) as db:
            old = db.get(Enrollment, uuid.UUID(self.enrollment["id"]))
            self.assertEqual(old.status, "cancelled"); self.assertTrue(old.is_dropped_out)
        self.assertEqual(self.mark(False).status_code, 409)
        target = self.new_class()
        response = self.resume(reservation, target)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertFalse(response.json()["items"][0]["is_dropped_out"])
        self.assertIsNone(response.json()["items"][0]["dropped_out_at"])

    def test_read_models_show_per_enrollment_state_for_all_roles(self):
        self.assertEqual(self.mark().status_code, 200)
        routes = [
            (self.teacher_headers, f"/teacher/classes/{self.item['id']}/students", "items"),
            (self.teacher_headers, f"/classes/{self.item['id']}/learning-results", "items"),
            (self.staff, "/staff/enrollments", "items"),
            (self.headers, "/staff/enrollments", "items"),
            (self.student_headers, "/learning-progress/me/classes", "items"),
            (self.student_headers, "/learning-progress/me", "items"),
        ]
        for headers, route, key in routes:
            with self.subTest(route=route):
                response = self.client.get(route, headers=headers)
                self.assertEqual(response.status_code, 200, response.text)
                self.assertTrue(response.json()[key][0]["is_dropped_out"])

    def test_migration_roundtrip_preserves_legacy_then_refuses_history_loss(self):
        migration = load_migration("f96c1e5a742b_enrollment_dropout.py")
        with self.engine.begin() as c:
            before = c.exec_driver_sql("SELECT id,request_id,student_id,class_id,status,enrolled_at,cancelled_at FROM enrollments ORDER BY id").mappings().all()
            with Operations.context(MigrationContext.configure(c)):
                migration.downgrade(); migration.upgrade()
            self.assertEqual(before, c.exec_driver_sql("SELECT id,request_id,student_id,class_id,status,enrolled_at,cancelled_at FROM enrollments ORDER BY id").mappings().all())
        self.assertEqual(self.mark().status_code, 200)
        self.assertEqual(self.mark(False).status_code, 200)
        with self.engine.begin() as c, Operations.context(MigrationContext.configure(c)):
            with self.assertRaises(RuntimeError): migration.downgrade()

    def test_commit_failure_rolls_back_mark_and_reverse_with_audit(self):
        error = OperationalError("commit", {}, Exception("unavailable"))
        with patch("sqlalchemy.orm.Session.commit", side_effect=error): self.assertEqual(self.mark().status_code, 503)
        with Session(self.engine) as db:
            self.assertFalse(db.get(Enrollment, uuid.UUID(self.enrollment["id"])).is_dropped_out)
            self.assertEqual(db.scalar(select(func.count()).select_from(RegistrationRequestHistory).where(RegistrationRequestHistory.enrollment_id.is_not(None))), 0)
        self.assertEqual(self.mark().status_code, 200)
        with patch("sqlalchemy.orm.Session.commit", side_effect=error): self.assertEqual(self.mark(False).status_code, 503)
        with Session(self.engine) as db:
            self.assertTrue(db.get(Enrollment, uuid.UUID(self.enrollment["id"])).is_dropped_out)
            self.assertEqual(db.scalar(select(func.count()).select_from(RegistrationRequestHistory).where(RegistrationRequestHistory.enrollment_id.is_not(None))), 1)

    @skipUnless(os.getenv("STAFF_TEST_POSTGRES") == "1", "Real PostgreSQL locks")
    def test_concurrent_mark_reverse_completion_and_reservation(self):
        for race in ("mark_mark", "reverse_reverse", "mark_complete", "mark_reserve"):
            with self.subTest(race=race):
                self.setUp(); reservation = None
                if race == "reverse_reverse": self.assertEqual(self.mark().status_code, 200)
                if race == "mark_complete": self.reason()
                if race == "mark_reserve":
                    self.reduce_to_two(); reservation = self.submit()
                    self.assertEqual(self.client.post(f"/class-sessions/{self.session_ids[-1]}/confirm", headers=self.teacher_headers).status_code, 200)
                check = self.client.get(f"/admin/classes/{self.item['id']}/completion-check", headers=self.headers).json()
                current = self.client.get(f"/admin/classes/{self.item['id']}", headers=self.headers).json()
                barrier = Barrier(2)
                def execute(action):
                    with TestClient(app) as client:
                        barrier.wait(timeout=10)
                        if action == "complete":
                            return client.put(f"/admin/classes/{self.item['id']}?missing_final_scores_token={check['missing_final_scores_token']}", headers=self.headers, json=self.class_input(current, "completed")).status_code
                        if action == "reserve":
                            return client.post(f"/staff/course-reservations/{reservation['id']}/approve", headers=self.staff).status_code
                        return client.patch(self.path(), headers=self.teacher_headers, json={"is_dropped_out": action == "mark"}).status_code
                operations = {"mark_mark": ["mark", "mark"], "reverse_reverse": ["reverse", "reverse"], "mark_complete": ["mark", "complete"], "mark_reserve": ["mark", "reserve"]}[race]
                with ThreadPoolExecutor(max_workers=2) as pool: statuses = list(pool.map(execute, operations))
                self.assertTrue(all(s in (200, 403, 409) for s in statuses), statuses)
                self.assertIn(200, statuses)
                if race in ("mark_mark", "reverse_reverse"): self.assertEqual(sorted(statuses), [200, 409])
                with Session(self.engine) as db:
                    saved = db.get(Enrollment, uuid.UUID(self.enrollment["id"]))
                    events = db.scalars(select(RegistrationRequestHistory).where(RegistrationRequestHistory.enrollment_id == saved.id)).all()
                    marked = 200 in statuses if race == "mark_mark" else statuses[0] == 200
                    if race == "reverse_reverse":
                        self.assertFalse(saved.is_dropped_out); self.assertEqual(len(events), 2)
                    else:
                        self.assertEqual(saved.is_dropped_out, marked)
                        self.assertEqual(len(events), int(marked))
                    if race == "mark_complete":
                        self.assertEqual(db.get(EnglishClass, saved.class_id).status, "completed" if statuses[1] == 200 else "ongoing")
                        self.assertEqual(saved.status, "active")
                        self.assertIsNone(db.scalar(select(LearningResult).where(LearningResult.class_id == saved.class_id)).final_score)
                if race == "mark_reserve":
                    with Session(self.engine) as db:
                        self.assertEqual(db.get(CourseReservation, uuid.UUID(reservation["id"])).status, "active")
                        self.assertEqual(db.get(Enrollment, uuid.UUID(self.enrollment["id"])).status, "cancelled")
