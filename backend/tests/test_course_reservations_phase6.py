import os
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, time, timedelta, timezone
from threading import Barrier
from unittest import skipUnless
from unittest.mock import patch

from alembic.migration import MigrationContext
from alembic.operations import Operations
from fastapi.testclient import TestClient
from sqlalchemy import func, inspect, select
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

from test_courses import CourseTestCase, load_migration
import test_demand_management_phase4 as phase4
import test_course_class_lifecycle_phase5 as phase5
from app.main import app
from app.models.attendance import Attendance
from app.models.class_session import ClassSession
from app.models.course_reservation import CourseReservation
from app.models.enrollment import Enrollment
from app.models.english_class import EnglishClass
from app.models.learning_result import LearningResult
from app.models.registration_request import RegistrationRequest, RegistrationRequestHistory
from app.models.room import Room


class CourseReservationTests(CourseTestCase):
    demand = phase4.DemandManagementTests.demand
    new_class = phase4.DemandManagementTests.new_class
    assign = phase4.DemandManagementTests.assign
    assigned = phase5.CourseClassLifecycleTests.assigned
    class_input = phase5.CourseClassLifecycleTests.class_input
    deactivate = phase5.CourseClassLifecycleTests.deactivate
    course_input = phase5.CourseClassLifecycleTests.course_input
    cancel = phase5.CourseClassLifecycleTests.cancel

    def setUp(self):
        super().setUp()
        self.course = self.create(default_min_students=2, default_max_students=4)
        self.consultant = self.add_user("consultant", "active")
        self.staff = self.auth(self.consultant)
        self.student = self.add_user("student", "active")
        self.student_headers = self.auth(self.student)
        self.first = self.demand(self.student_headers)
        self.item, self.enrollment = self.assigned()

    def submit(self, expected=201, headers=None, enrollment=None):
        response = self.client.post("/student/course-reservations", headers=headers or self.student_headers,
                                    json={"enrollment_id": (enrollment or self.enrollment)["id"], "reason": "Personal circumstances"})
        self.assertEqual(response.status_code, expected, response.text)
        return response.json()

    def decision(self, row, action="approve", body=None, headers=None):
        return self.client.post(f"/staff/course-reservations/{row['id']}/{action}", headers=headers or self.staff,
                                **({"json": body} if body is not None else {}))

    def reserved(self):
        row = self.submit()
        response = self.decision(row)
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def resume(self, row, target=None, headers=None):
        return self.client.post("/staff/registration-requests/assign", headers=headers or self.staff,
                                json={"request_ids": [self.first["id"]], "class_id": (target or self.new_class())["id"], "reservation_id": row["id"]})

    def sessions(self, count):
        teacher, assignment = self.assign_teacher(self.item)
        self.teacher_headers = self.auth(teacher)
        with Session(self.engine) as db:
            item = db.get(EnglishClass, uuid.UUID(self.item["id"]))
            item.status = "ongoing"
            day = datetime.now(timezone.utc).date() - timedelta(days=21)
            while day.weekday() != 0:
                day -= timedelta(days=1)
            item.start_date, item.end_date, item.total_sessions_snapshot = day, day + timedelta(days=60), max(count, 1)
            db.get(Enrollment, uuid.UUID(self.enrollment["id"])).enrolled_at = datetime.combine(day - timedelta(days=1), time(0), timezone.utc)
            room = Room(name="Reservation history room", capacity=20)
            db.add(room); db.flush()
            self.session_ids = []
            for index in range(count):
                session = ClassSession(class_id=item.id, teacher_assignment_id=uuid.UUID(assignment["id"]), teacher_id=teacher.id,
                                       room_id=room.id, session_date=day + timedelta(days=index * 2), shift_code="evening_1",
                                       start_time=time(18), end_time=time(19, 45), status="completed", confirmed_by=teacher.id,
                                       confirmed_at=datetime.combine(day + timedelta(days=index * 2), time(14), timezone.utc))
                db.add(session); db.flush()
                db.add(Attendance(session_id=session.id, student_id=self.student.id, status="present", marked_by=teacher.id))
                self.session_ids.append(session.id)
            db.commit()
            self.room_id, self.assignment_id, self.teacher_id = room.id, uuid.UUID(assignment["id"]), teacher.id
        return teacher

    def test_pending_request_retains_enrollment_capacity_and_audit(self):
        row = self.submit()
        self.assertEqual((row["status"], row["original_enrollment_id"], row["completed_sessions_at_request"]), ("pending", self.enrollment["id"], 0))
        self.submit(409)
        with Session(self.engine) as db:
            db.add(CourseReservation(student_id=self.student.id, course_id=uuid.UUID(self.course["id"]), request_id=uuid.UUID(self.first["id"]),
                                    original_enrollment_id=uuid.UUID(self.enrollment["id"]), original_class_id=uuid.UUID(self.item["id"]),
                                    status="pending", reason="Duplicate direct insert", completed_sessions_at_request=0))
            with self.assertRaises(IntegrityError): db.commit()
            db.rollback()
        with Session(self.engine) as db:
            self.assertEqual(db.get(Enrollment, uuid.UUID(self.enrollment["id"])).status, "active")
            self.assertEqual(db.get(RegistrationRequest, uuid.UUID(self.first["id"])).status, "approved")
        listing = self.client.get("/admin/classes", headers=self.headers).json()
        self.assertEqual(listing["items"][0]["active_students"], 1)
        self.assertEqual(self.client.get("/staff/registration-requests/demand-summary", headers=self.staff).json()["total_waiting_students"], 0)

    def test_approved_pending_class_keeps_minimum_and_class_status(self):
        self.reserved()
        self.assertEqual(self.client.get(f"/admin/classes/{self.item['id']}", headers=self.headers).json()["status"], "pending")
        teacher, _ = self.assign_teacher(self.item)
        check = self.client.get(f"/admin/classes/{self.item['id']}/start-check", headers=self.headers).json()
        self.assertEqual(check["active_students"], 0)
        self.assertEqual(check["min_students"], 2)
        self.assertFalse(check["can_start"])

    def test_count_uses_confirmed_class_sessions_not_student_attendance(self):
        self.sessions(2)
        with Session(self.engine) as db:
            for row in db.scalars(select(Attendance)):
                row.status = "absent"
            db.commit()
        row = self.submit()
        self.assertEqual(row["completed_sessions_at_request"], 2)

    def test_legacy_enrollment_keeps_known_course_and_preferences_on_explicit_approval(self):
        with Session(self.engine) as db:
            request = db.get(RegistrationRequest, uuid.UUID(self.first["id"]))
            request.course_id = request.study_pattern = request.shift_code = None
            db.commit()
        row = self.reserved()
        with Session(self.engine) as db:
            request = db.get(RegistrationRequest, uuid.UUID(self.first["id"]))
            self.assertEqual((str(request.course_id), request.study_pattern, request.shift_code), (self.course["id"], "246", "evening_1"))
        self.assertEqual(self.resume(row).status_code, 200)

    def test_confirmed_counts_zero_one_two_allowed_three_refused(self):
        for count in (0, 1, 2, 3):
            with self.subTest(count=count):
                self.setUp(); self.sessions(count)
                self.submit(201 if count <= 2 else 409)

    def test_submission_snapshot_is_not_rechecked_after_third_session(self):
        self.sessions(2)
        row = self.submit()
        with Session(self.engine) as db:
            original = db.get(ClassSession, self.session_ids[-1])
            third = ClassSession(class_id=original.class_id, teacher_assignment_id=original.teacher_assignment_id,
                                 teacher_id=original.teacher_id, room_id=original.room_id, session_date=original.session_date + timedelta(days=2),
                                 shift_code="evening_1", start_time=time(18), end_time=time(19, 45), status="completed", confirmed_by=original.teacher_id,
                                 confirmed_at=datetime.now(timezone.utc))
            db.add(third); db.commit()
        response = self.decision(row)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["completed_sessions_at_request"], 2)

    def test_rejection_reason_and_no_enrollment_change(self):
        row = self.submit()
        response = self.decision(row, "reject", {"reason": "Discussed with student"})
        self.assertEqual(response.status_code, 200, response.text)
        result = response.json()
        self.assertEqual((result["status"], result["reviewed_by"], result["review_note"]), ("rejected", str(self.consultant.id), "Discussed with student"))
        self.assertIsNotNone(result["reviewed_at"])
        with Session(self.engine) as db:
            self.assertEqual(db.get(Enrollment, uuid.UUID(self.enrollment["id"])).status, "active")
        self.submit()

    def test_approval_preserves_learning_history_excludes_future_roster_and_final_evaluation(self):
        self.sessions(2)
        with Session(self.engine) as db:
            result = LearningResult(class_id=uuid.UUID(self.item["id"]), student_id=self.student.id, midterm_score=7, comment="Keep history", updated_by=self.teacher_id)
            db.add(result); db.commit(); result_id = result.id
            attendance_before = db.execute(select(Attendance.id, Attendance.status)).all()
        row = self.reserved()
        with Session(self.engine) as db:
            self.assertEqual(db.get(Enrollment, uuid.UUID(self.enrollment["id"])).status, "cancelled")
            self.assertEqual(db.get(LearningResult, result_id).comment, "Keep history")
            self.assertEqual(attendance_before, db.execute(select(Attendance.id, Attendance.status)).all())
        progress = self.client.get("/learning-progress/me", headers=self.student_headers)
        self.assertEqual(progress.status_code, 200, progress.text)
        self.assertEqual(progress.json()["items"][0]["result"]["comment"], "Keep history")
        history = self.client.get(f"/attendance/me/classes/{self.item['id']}/history", headers=self.student_headers)
        self.assertEqual(history.status_code, 200, history.text)
        results = self.client.get("/learning-results", headers=self.student_headers, params={"class_id": self.item["id"]})
        self.assertEqual(results.status_code, 200, results.text)
        self.assertEqual(results.json()["items"][0]["comment"], "Keep history")
        old = self.client.get(f"/class-sessions/{self.session_ids[0]}/attendance", headers=self.teacher_headers)
        self.assertEqual(old.status_code, 200, old.text)
        self.assertIn(str(self.student.id), {x["student_id"] for x in old.json()["items"]})
        check = self.client.get(f"/admin/classes/{self.item['id']}/completion-check", headers=self.headers)
        self.assertEqual(check.status_code, 200, check.text)
        self.assertEqual(check.json()["class_summary"]["evaluation_students"], 0)
        completed = self.client.put(f"/admin/classes/{self.item['id']}", headers=self.headers, json=self.class_input(self.client.get(f"/admin/classes/{self.item['id']}", headers=self.headers).json(), "completed"))
        self.assertEqual(completed.status_code, 200, completed.text)
        self.assertEqual(self.client.get("/student/course-reservations", headers=self.student_headers).json()["items"][0]["status"], "active")

    def test_after_approval_future_sessions_exclude_student_and_grades_are_read_only(self):
        self.sessions(1); self.reserved()
        with Session(self.engine) as db:
            day = datetime.now(timezone.utc).date() + timedelta(days=7)
            session = ClassSession(class_id=uuid.UUID(self.item["id"]), teacher_assignment_id=self.assignment_id, teacher_id=self.teacher_id,
                                   room_id=self.room_id, session_date=day, shift_code="evening_1", start_time=time(18), end_time=time(19, 45), status="scheduled")
            db.add(session); db.commit(); session_id = session.id
        roster = self.client.get(f"/class-sessions/{session_id}/attendance", headers=self.teacher_headers)
        self.assertEqual(roster.status_code, 200, roster.text)
        self.assertNotIn(str(self.student.id), {x["student_id"] for x in roster.json()["items"]})
        changed = self.client.patch(f"/classes/{self.item['id']}/learning-results/{self.student.id}", headers=self.teacher_headers, json={"comment": "Must not write"})
        self.assertEqual(changed.status_code, 409, changed.text)

    def test_reserved_student_cannot_register_and_is_not_ordinary_demand(self):
        row = self.reserved()
        other = self.create()
        response = self.client.post("/student/registration-requests", headers=self.student_headers, json={"course_id": other["id"], "study_pattern": "246", "shift_code": "evening_1"})
        self.assertEqual(response.status_code, 409, response.text)
        self.assertEqual(self.client.get("/staff/registration-requests/demand-summary", headers=self.staff).json()["total_waiting_students"], 0)
        self.assertEqual(self.assign(self.new_class()).status_code, 409)
        self.assertEqual(self.client.post(f"/staff/enrollments/{self.enrollment['id']}/cancel", headers=self.staff).status_code, 409)

    def test_resume_new_enrollment_same_request_then_reserve_again(self):
        first = self.reserved(); target = self.new_class()
        response = self.resume(first, target)
        self.assertEqual(response.status_code, 200, response.text)
        new = response.json()["items"][0]
        self.assertNotEqual(new["id"], self.enrollment["id"])
        with Session(self.engine) as db:
            saved = db.get(CourseReservation, uuid.UUID(first["id"]))
            self.assertEqual((saved.status, str(saved.new_enrollment_id)), ("resumed", new["id"]))
            request = db.get(RegistrationRequest, uuid.UUID(self.first["id"]))
            self.assertEqual(str(request.requested_class_id), target["id"])
            self.assertEqual(str(db.get(Enrollment, uuid.UUID(self.enrollment["id"])).id), self.enrollment["id"])
            self.assertEqual(db.scalar(select(func.count()).select_from(LearningResult).where(LearningResult.class_id == uuid.UUID(target["id"]))), 0)
        second = self.submit(enrollment=new)
        self.assertNotEqual(second["id"], first["id"])
        self.assertEqual(self.decision(second).status_code, 200)

    def test_same_pending_class_uses_common_assignment_rules(self):
        row = self.reserved()
        response = self.resume(row, self.item)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertNotEqual(response.json()["items"][0]["id"], self.enrollment["id"])

    def test_resume_rejects_ongoing_completed_cancelled_full_wrong_course(self):
        row = self.reserved()
        for status in ("ongoing", "completed", "cancelled", "full", "other_course"):
            with self.subTest(status=status):
                target = self.new_class()
                if status == "cancelled":
                    self.assertEqual(self.cancel(target).status_code, 200)
                elif status in ("ongoing", "completed"):
                    with Session(self.engine) as db:
                        db.get(EnglishClass, uuid.UUID(target["id"])).status = status; db.commit()
                elif status == "full":
                    self.enroll_students(target, target["max_students"])
                else:
                    target = self.client.post("/staff/classes", headers=self.staff, json={"course_id": self.create()["id"], "study_pattern": "246", "shift_code": "evening_1"}).json()
                response = self.resume(row, target)
                self.assertEqual(response.status_code, 409, response.text)

    def test_inactive_course_keeps_reservation_blocks_resume_and_close_releases_student(self):
        row = self.reserved(); target = self.new_class()
        self.assertEqual(self.deactivate().status_code, 200)
        self.assertEqual(self.client.get(f"/staff/course-reservations/{row['id']}", headers=self.staff).json()["status"], "active")
        self.assertEqual(self.resume(row, target).status_code, 409)
        body = {"reason": "Handled outside the system", "refund_required": True, "refund_completed": True}
        self.assertEqual(self.decision(row, "close", body).status_code, 403)
        response = self.decision(row, "close", body, self.headers)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["closed_by"], str(self.admin.id))
        self.assertEqual(response.json()["closure_reason"], body["reason"])
        self.demand(self.student_headers, self.create())

    def test_close_requires_reason_and_refund_confirmation(self):
        row = self.reserved()
        for body in ({}, {"reason": "Done", "refund_required": True, "refund_completed": False}, {"reason": " ", "refund_required": False, "refund_completed": False}):
            self.assertEqual(self.decision(row, "close", body, self.headers).status_code, 422)
        body = {"reason": "No remaining demand", "refund_required": False, "refund_completed": False}
        self.assertEqual(self.decision(row, "close", body, self.headers).status_code, 200)
        self.assertEqual(self.decision(row, "close", body, self.headers).status_code, 409)

    def test_no_expiry_or_automatic_enrollment(self):
        row = self.reserved()
        with Session(self.engine) as db:
            db.get(CourseReservation, uuid.UUID(row["id"])).created_at = datetime(2010, 1, 1, tzinfo=timezone.utc); db.commit()
        self.assertEqual(self.client.get("/student/course-reservations", headers=self.student_headers).json()["items"][0]["status"], "active")
        with Session(self.engine) as db:
            self.assertEqual(db.scalar(select(func.count()).select_from(Enrollment).where(Enrollment.student_id == self.student.id, Enrollment.status == "active")), 0)

    def test_preferences_reuse_requires_agreement_and_preserves_original_date(self):
        row = self.reserved()
        path = f"/staff/registration-requests/{self.first['id']}/preferences?reservation_id={row['id']}"
        body = {"study_pattern": "357", "shift_code": "evening_2", "student_agreed": False, "note": "Student wishes"}
        self.assertEqual(self.client.patch(path, headers=self.staff, json=body).status_code, 422)
        response = self.client.patch(path, headers=self.staff, json=body | {"student_agreed": True})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["created_at"], self.first["created_at"])
        self.assertEqual(response.json()["status"], "approved")
        target = self.new_class(study_pattern="357", shift_code="evening_2")
        self.assertEqual(self.resume(row, target).status_code, 200)

    def test_cancel_returned_class_uses_phase5_does_not_reactivate_reservation(self):
        row = self.reserved(); target = self.new_class()
        self.assertEqual(self.resume(row, target).status_code, 200)
        self.assertEqual(self.cancel(target).status_code, 200)
        with Session(self.engine) as db:
            self.assertEqual(db.get(CourseReservation, uuid.UUID(row["id"])).status, "resumed")
            self.assertEqual(db.get(RegistrationRequest, uuid.UUID(self.first["id"])).status, "pending")
        self.assertEqual(self.assign(self.new_class()).status_code, 200)

    def test_cancel_original_class_or_enrollment_resolves_pending_review_atomically(self):
        row = self.submit()
        self.assertEqual(self.cancel(self.item).status_code, 200)
        detail = self.client.get(f"/staff/course-reservations/{row['id']}", headers=self.staff).json()
        self.assertEqual(detail["status"], "rejected")
        self.assertIn("Lớp", detail["review_note"])
        self.assertEqual(self.decision(row).status_code, 409)

    def test_completed_class_does_not_get_pending_review_blocker(self):
        self.sessions(1); row = self.submit()
        with Session(self.engine) as db:
            db.add(LearningResult(class_id=uuid.UUID(self.item["id"]), student_id=self.student.id, final_score=8, updated_by=self.teacher_id)); db.commit()
        with Session(self.engine) as db:
            item = db.get(EnglishClass, uuid.UUID(self.item["id"])); body = self.class_input(self.item, "completed") | {"start_date": str(item.start_date), "end_date": str(item.end_date)}
        response = self.client.put(f"/admin/classes/{self.item['id']}", headers=self.headers, json=body)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(self.decision(row).status_code, 409)
        self.assertEqual(self.decision(row, "reject", {"reason": "Class already completed"}).status_code, 200)

    def test_validation_ownership_and_all_roles(self):
        row = self.submit()
        for role in ("student", "teacher"):
            headers = self.auth(self.add_user(role, "active"))
            for action in ("approve", "reject", "close"):
                self.assertEqual(self.decision(row, action, {"reason": "Try", "refund_required": False, "refund_completed": False}, headers).status_code, 403)
            self.assertEqual(self.client.get("/staff/course-reservations", headers=headers).status_code, 403)
        for role in ("admin", "consultant", "teacher"):
            self.assertEqual(self.client.post("/student/course-reservations", headers=self.auth(self.add_user(role, "active")), json={"enrollment_id": self.enrollment["id"], "reason": "Try"}).status_code, 403)
        stranger = self.auth(self.add_user("student", "active"))
        self.submit(404, stranger)
        self.assertEqual(self.client.get("/student/course-reservations", headers=stranger).json()["total"], 0)
        for reason in ("", " ", "x" * 501):
            self.assertEqual(self.client.post("/student/course-reservations", headers=self.student_headers, json={"enrollment_id": self.enrollment["id"], "reason": reason}).status_code, 422)

    def test_conflicting_legacy_link_rejected_without_changing_enrollment(self):
        row = self.submit()
        other_course = self.create()
        with Session(self.engine) as db:
            db.get(RegistrationRequest, uuid.UUID(self.first["id"])).course_id = uuid.UUID(other_course["id"]); db.commit()
        self.assertEqual(self.decision(row).status_code, 409)
        with Session(self.engine) as db:
            self.assertEqual(db.get(CourseReservation, uuid.UUID(row["id"])).status, "pending")
            self.assertEqual(db.get(Enrollment, uuid.UUID(self.enrollment["id"])).status, "active")

    @skipUnless(os.getenv("STAFF_TEST_POSTGRES") == "1", "Real PostgreSQL locks")
    def test_submit_concurrent_with_third_confirmation(self):
        self.sessions(2)
        with Session(self.engine) as db:
            old = db.get(ClassSession, self.session_ids[-1])
            third = ClassSession(class_id=old.class_id, teacher_assignment_id=old.teacher_assignment_id, teacher_id=old.teacher_id,
                                 room_id=old.room_id, session_date=old.session_date + timedelta(days=2), shift_code="evening_1",
                                 start_time=time(18), end_time=time(19, 45), status="scheduled")
            db.add(third); db.flush()
            db.add(Attendance(session_id=third.id, student_id=self.student.id, status="absent", marked_by=self.teacher_id))
            db.get(EnglishClass, uuid.UUID(self.item["id"])).total_sessions_snapshot = 3
            db.commit(); third_id = third.id
        barrier = Barrier(2)
        def execute(action):
            with TestClient(app) as client:
                barrier.wait(timeout=10)
                if action == "submit":
                    return client.post("/student/course-reservations", headers=self.student_headers, json={"enrollment_id": self.enrollment["id"], "reason": "Concurrent with third session"}).status_code
                return client.post(f"/class-sessions/{third_id}/confirm", headers=self.teacher_headers).status_code
        with ThreadPoolExecutor(max_workers=2) as pool:
            submitted, confirmed = list(pool.map(execute, ["submit", "confirm"]))
        self.assertEqual(confirmed, 200)
        self.assertIn(submitted, (201, 409))
        if submitted == 201:
            with Session(self.engine) as db:
                row = db.scalar(select(CourseReservation)); reservation_id = str(row.id)
                self.assertEqual(row.completed_sessions_at_request, 2)
            self.assertEqual(self.decision({"id": reservation_id}).status_code, 200)

    def test_search_filter_pagination_and_read_only_options(self):
        row = self.submit()
        first = self.client.get("/staff/course-reservations", headers=self.staff, params={"q": self.student.email, "limit": 1, "status": "pending"})
        self.assertEqual(first.status_code, 200, first.text)
        self.assertEqual((first.json()["total"], len(first.json()["items"])), (1, 1))
        self.assertEqual(self.client.get("/staff/course-reservations", headers=self.staff, params={"q": "%_"}).json()["total"], 0)
        self.assertEqual(self.client.get("/staff/course-reservations", headers=self.staff, params={"offset": 1}).json()["items"], [])
        with Session(self.engine) as db:
            before = db.scalar(select(func.count()).select_from(RegistrationRequestHistory))
        self.client.get("/student/course-reservations", headers=self.student_headers)
        with Session(self.engine) as db:
            self.assertEqual(before, db.scalar(select(func.count()).select_from(RegistrationRequestHistory)))

    def test_migration_roundtrip_empty_preserves_existing_and_guard_preserves_history(self):
        migration = load_migration("e85b0d4f631a_course_reservations.py")
        with self.engine.begin() as c:
            before = c.exec_driver_sql("SELECT * FROM enrollments ORDER BY id").mappings().all()
            with Operations.context(MigrationContext.configure(c)):
                migration.downgrade(); migration.upgrade()
            self.assertEqual(before, c.exec_driver_sql("SELECT * FROM enrollments ORDER BY id").mappings().all())
            self.assertTrue(any(i["name"] == "uq_reservations_effective_student" and i["unique"] for i in inspect(c).get_indexes("course_reservations")))
        self.submit()
        with self.engine.begin() as c, Operations.context(MigrationContext.configure(c)):
            with self.assertRaises(RuntimeError): migration.downgrade()

    def test_rollback_approve_resume_close_keeps_all_related_records(self):
        row = self.submit()
        error = OperationalError("commit", {}, Exception("unavailable"))
        with patch("sqlalchemy.orm.Session.commit", side_effect=error):
            self.assertEqual(self.decision(row).status_code, 503)
        with Session(self.engine) as db:
            self.assertEqual(db.get(CourseReservation, uuid.UUID(row["id"])).status, "pending")
            self.assertEqual(db.get(Enrollment, uuid.UUID(self.enrollment["id"])).status, "active")
        self.assertEqual(self.decision(row).status_code, 200)
        target = self.new_class()
        with patch("sqlalchemy.orm.Session.commit", side_effect=error):
            self.assertEqual(self.resume(row, target).status_code, 503)
            self.assertEqual(self.decision(row, "close", {"reason": "Done", "refund_required": False, "refund_completed": False}, self.headers).status_code, 503)
        with Session(self.engine) as db:
            self.assertEqual(db.get(CourseReservation, uuid.UUID(row["id"])).status, "active")
            self.assertEqual(db.scalar(select(func.count()).select_from(Enrollment)), 1)

    @skipUnless(os.getenv("STAFF_TEST_POSTGRES") == "1", "Real PostgreSQL locks")
    def test_concurrent_submission_approve_reject_resume_close_deactivation_cancellation(self):
        for race in ("submit_submit", "approve_reject", "approve_cancel", "resume_close", "resume_deactivate", "resume_resume"):
            with self.subTest(race=race):
                self.setUp()
                row = None if race == "submit_submit" else self.submit()
                if race.startswith("resume"):
                    self.assertEqual(self.decision(row).status_code, 200)
                target = self.new_class()
                operations = {"submit_submit": ["submit", "submit"], "approve_reject": ["approve", "reject"], "approve_cancel": ["approve", "cancel"], "resume_close": ["resume", "close"], "resume_deactivate": ["resume", "deactivate"], "resume_resume": ["resume", "resume"]}[race]
                barrier = Barrier(2)
                def execute(action):
                    with TestClient(app) as client:
                        barrier.wait(timeout=10)
                        if action == "submit":
                            return client.post("/student/course-reservations", headers=self.student_headers, json={"enrollment_id": self.enrollment["id"], "reason": "Concurrent request"}).status_code
                        if action == "resume":
                            return client.post("/staff/registration-requests/assign", headers=self.staff, json={"class_id": target["id"], "request_ids": [self.first["id"]], "reservation_id": row["id"]}).status_code
                        if action == "cancel":
                            return client.post(f"/admin/classes/{self.item['id']}/cancel", headers=self.headers, json={"reason": "Cancel class"}).status_code
                        if action == "deactivate":
                            return client.put(f"/admin/courses/{self.course['id']}", headers=self.headers, json=self.course_input()).status_code
                        body = {"reason": "Handled", "refund_required": False, "refund_completed": False} if action == "close" else {"reason": "Declined"} if action == "reject" else None
                        return client.post(f"/staff/course-reservations/{row['id']}/{action}", headers=self.headers, **({"json": body} if body else {})).status_code
                with ThreadPoolExecutor(max_workers=2) as pool:
                    statuses = list(pool.map(execute, operations))
                self.assertTrue(all(code in (200, 201, 409) for code in statuses), statuses)
                if race in ("submit_submit", "approve_reject", "resume_close", "resume_resume"):
                    self.assertEqual(sorted(statuses), [201 if race == "submit_submit" else 200, 409])
                with Session(self.engine) as db:
                    saved = db.scalar(select(CourseReservation))
                    active = db.scalars(select(Enrollment).where(Enrollment.status == "active", Enrollment.student_id == self.student.id)).unique().all()
                    if saved.status == "active": self.assertEqual(active, [])
                    if saved.status == "resumed": self.assertEqual([e.id for e in active], [saved.new_enrollment_id])
                    if saved.status == "closed": self.assertEqual(active, [])
