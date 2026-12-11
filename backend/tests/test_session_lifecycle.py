import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from threading import Barrier

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from test_courses import CourseTestCase
from app.main import app
from app.models.attendance import Attendance
from app.models.class_session import ClassSession
from app.models.enrollment import Enrollment
from app.models.registration_request import RegistrationRequest


class SessionLifecycleTests(CourseTestCase):
    def setUp(self):
        super().setUp()
        self.course = self.create(total_sessions=2)
        self.class_data = {
            "name": "Lifecycle A", "course_id": self.course["id"], "min_students": 1,
            "max_students": 20, "study_pattern": "246", "shift_code": "evening_1",
        }
        self.english_class = self.class_fixture(self.course)
        self.teacher = self.add_user("teacher", "active")
        self.teacher_headers = self.auth(self.teacher)
        self.consultant = self.add_user("consultant", "active")
        self.consultant_headers = self.auth(self.consultant)
        assignment = self.client.post("/admin/teacher-assignments", headers=self.headers, json={
            "class_id": self.english_class["id"], "teacher_id": str(self.teacher.id),
        })
        self.assertEqual(assignment.status_code, 201, assignment.text)
        self.room = self.client.post("/admin/rooms", headers=self.headers, json={"name": "Lifecycle P101", "capacity": 20}).json()
        self.other_room = self.client.post("/admin/rooms", headers=self.headers, json={"name": "Lifecycle P102", "capacity": 20}).json()
        self.student = self.add_user("student", "active")
        self.enroll()
        self.past_monday = date.today() - timedelta(days=date.today().weekday() + 14)
        self.future_monday = date.today() - timedelta(days=date.today().weekday() - 14)
        self.english_class = self.start_class_fixture(self.english_class, self.past_monday)
        self.class_data = {key: self.english_class[key] for key in self.class_data}

    def enroll(self, student=None):
        target = student or self.student
        with Session(self.engine) as db:
            request = RegistrationRequest(
                student_id=target.id, requested_class_id=uuid.UUID(self.english_class["id"]),
                status="approved", reviewed_by=self.admin.id, reviewed_at=datetime.now(timezone.utc),
            )
            db.add(request)
            db.flush()
            db.add(Enrollment(
                request_id=request.id, student_id=target.id, class_id=uuid.UUID(self.english_class["id"]),
                status="active", enrolled_at=datetime.now(timezone.utc) if student else datetime(2020, 1, 1, tzinfo=timezone.utc),
            ))
            db.commit()

    def schedule(self, day, *, room=None):
        with self.clock_before(day):
            response = self.client.post("/scheduling/week", headers=self.consultant_headers, json={
                "week_start": (day - timedelta(days=day.weekday())).isoformat(),
                "items": [{"class_id": self.english_class["id"], "session_date": day.isoformat(),
                           "shift_code": "evening_1", "room_id": (room or self.room)["id"]}],
            })
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()["items"][0]

    def start_class(self):
        response = self.client.put(f"/admin/classes/{self.english_class['id']}", headers=self.headers, json={
            **self.class_data, "status": "ongoing",
        })
        self.assertEqual(response.status_code, 200, response.text)

    def complete_class(self):
        progress = self.progress()
        if progress["remaining_to_complete"] == 0 and progress["scheduled_sessions"] == progress["unconfirmed_sessions"] == 0:
            return self.complete_fixture(self.english_class)
        return self.client.put(f"/admin/classes/{self.english_class['id']}", headers=self.headers, json={
            **self.class_data, "status": "completed",
        })

    def progress(self, headers=None):
        response = self.client.get(f"/scheduling/classes/{self.english_class['id']}/progress", headers=headers or self.headers)
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def mark(self, item):
        return self.client.put(f"/class-sessions/{item['id']}/attendance/{self.student.id}",
                               headers=self.teacher_headers, json={"status": "present"})

    def cancel_exception(self, item):
        return self.client.patch(f"/admin/class-sessions/{item['id']}/status", headers=self.headers,
                                 json={"status": "cancelled", "reason": "Sự cố bất thường, phải dời buổi", "confirm_not_held": True})

    def makeup(self, item, day, *, room=None, headers=None):
        with self.clock_before(day):
            return self.client.post(f"/scheduling/sessions/{item['id']}/makeup", headers=headers or self.consultant_headers,
                                    json={"session_date": day.isoformat(), "shift_code": "evening_2",
                                          "room_id": (room or self.other_room)["id"]})

    def test_completion_counts_moved_and_makeup_sessions_once(self):
        moved = self.schedule(self.past_monday)
        cancelled = self.schedule(self.past_monday + timedelta(days=2))
        with self.clock_before(self.past_monday):
            changed = self.client.patch(f"/class-sessions/{moved['id']}/room", headers=self.consultant_headers, json={
                "room_id": self.other_room["id"], "expected_room_id": self.room["id"], "reason": "Phòng cũ hỏng máy chiếu",
            })
        self.assertEqual(changed.status_code, 200, changed.text)
        self.start_class()
        self.assertEqual(self.mark(moved).status_code, 200)
        self.assertEqual(self.client.post(f"/class-sessions/{moved['id']}/confirm", headers=self.teacher_headers).status_code, 200)
        self.assertEqual(self.cancel_exception(cancelled).status_code, 200)
        makeup = self.makeup(cancelled, self.past_monday + timedelta(days=3))
        self.assertEqual(makeup.status_code, 201, makeup.text)
        self.assertEqual(self.mark(makeup.json()).status_code, 200)
        self.assertEqual(self.client.post(f"/class-sessions/{makeup.json()['id']}/confirm", headers=self.teacher_headers).status_code, 200)
        progress = self.progress()
        self.assertEqual((progress["completed_sessions"], progress["scheduled_sessions"], progress["cancelled_sessions"],
                          progress["remaining_to_complete"], progress["available_to_schedule"]), (2, 0, 1, 0, 0))
        self.assertEqual(self.complete_class().status_code, 200)
        history = self.client.get(f"/class-sessions/{moved['id']}/room-changes", headers=self.headers).json()
        self.assertEqual([row["new_room_id"] for row in history["items"]], [self.other_room["id"]])

    def test_full_lifecycle_cancel_makeup_confirm_complete_and_outcomes(self):
        first = self.schedule(self.past_monday)
        second = self.schedule(self.past_monday + timedelta(days=2))
        self.assertEqual(self.progress()["scheduled_sessions"], 2)
        self.assertEqual(self.complete_class().status_code, 409)
        self.start_class()
        self.assertEqual(self.client.post(f"/class-sessions/{first['id']}/confirm", headers=self.teacher_headers).status_code, 409)
        self.assertEqual(self.mark(first).status_code, 200)
        confirmed = self.client.post(f"/class-sessions/{first['id']}/confirm", headers=self.teacher_headers)
        self.assertEqual(confirmed.status_code, 200, confirmed.text)
        self.assertEqual(confirmed.json()["confirmed_by"], str(self.teacher.id))
        self.assertIsNotNone(confirmed.json()["confirmed_at"])
        self.assertEqual(self.client.post(f"/class-sessions/{first['id']}/confirm", headers=self.teacher_headers).status_code, 409)
        self.assertEqual(self.complete_class().status_code, 409)

        cancelled = self.cancel_exception(second)
        self.assertEqual(cancelled.status_code, 200, cancelled.text)
        self.assertEqual(cancelled.json()["cancelled_by"], str(self.admin.id))
        self.assertEqual(self.cancel_exception(second).status_code, 409)
        progress = self.progress()
        self.assertEqual((progress["completed_sessions"], progress["scheduled_sessions"], progress["cancelled_sessions"],
                          progress["remaining_to_complete"], progress["available_to_schedule"]), (1, 0, 1, 1, 1))

        makeup = self.makeup(second, self.past_monday + timedelta(days=2))
        self.assertEqual(makeup.status_code, 201, makeup.text)
        replacement = makeup.json()
        self.assertEqual(replacement["makeup_for_session_id"], second["id"])
        self.assertEqual(self.makeup(second, self.past_monday + timedelta(days=3)).status_code, 409)
        self.assertEqual(self.cancel_exception(replacement).status_code, 200)
        self.assertEqual(self.makeup(second, self.past_monday + timedelta(days=3)).status_code, 409)
        next_makeup = self.makeup(replacement, self.past_monday + timedelta(days=3))
        self.assertEqual(next_makeup.status_code, 201, next_makeup.text)
        final_session = next_makeup.json()
        self.assertEqual(final_session["makeup_for_session_id"], replacement["id"])
        self.assertEqual(self.mark(final_session).status_code, 200)
        self.assertEqual(self.client.post(f"/class-sessions/{final_session['id']}/confirm", headers=self.teacher_headers).status_code, 200)
        self.assertEqual(self.progress()["completed_sessions"], 2)
        self.assertEqual(self.progress()["cancelled_sessions"], 2)
        self.assertEqual(self.progress()["available_to_schedule"], 0)
        self.assertEqual(self.client.post("/scheduling/week", headers=self.consultant_headers, json={
            "week_start": self.future_monday.isoformat(), "items": [{
                "class_id": self.english_class["id"], "session_date": self.future_monday.isoformat(),
                "shift_code": "evening_1", "room_id": self.room["id"],
            }],
        }).status_code, 409)
        outcome_students = [(self.student, "not_evaluated")]
        for score, expected in ((8, "passed"), (7, "passed"), (6.5, "failed")):
            student = self.add_user("student", "active")
            self.enroll(student)
            saved = self.client.patch(f"/classes/{self.english_class['id']}/learning-results/{student.id}", headers=self.teacher_headers, json={"final_score": score})
            self.assertEqual(saved.status_code, 200, saved.text)
            outcome_students.append((student, expected))
        completed_class = self.complete_class()
        self.assertEqual(completed_class.status_code, 200, completed_class.text)
        self.assertEqual(completed_class.json()["completed_by"], str(self.admin.id))
        self.assertIsNotNone(completed_class.json()["completed_at"])
        self.assertEqual(self.mark(first).status_code, 409)
        results = self.client.get(f"/classes/{self.english_class['id']}/learning-results", headers=self.headers).json()["items"]
        for student, expected in outcome_students:
            self.assertEqual(next(row for row in results if row["student_id"] == str(student.id))["outcome_status"], expected)
            self.assertEqual(self.client.patch(f"/classes/{self.english_class['id']}/learning-results/{student.id}", headers=self.headers, json={"final_score": 10}).status_code, 403)
        with Session(self.engine) as db:
            self.assertEqual(db.scalar(select(func.count()).select_from(Attendance)), 2)

    def test_normal_cancel_future_and_attendance_protection(self):
        future = self.schedule(self.future_monday)
        self.start_class()
        self.assertEqual(self.client.post(f"/class-sessions/{future['id']}/confirm", headers=self.teacher_headers).status_code, 409)
        self.assertEqual(self.client.post(f"/class-sessions/{future['id']}/cancel", headers=self.consultant_headers, json={"reason": " "}).status_code, 422)
        cancelled = self.client.post(f"/class-sessions/{future['id']}/cancel", headers=self.consultant_headers, json={"reason": "Giáo viên báo nghỉ"})
        self.assertEqual(cancelled.status_code, 200, cancelled.text)
        self.assertEqual(cancelled.json()["cancelled_by"], str(self.consultant.id))
        self.assertIsNone(cancelled.json()["cancellation_exception_reason"])
        self.assertEqual(self.client.post(f"/class-sessions/{future['id']}/cancel", headers=self.consultant_headers, json={"reason": "Lặp lại yêu cầu"}).status_code, 409)
        self.assertEqual(self.makeup(future, self.future_monday + timedelta(days=1)).status_code, 201)
        self.assertEqual(self.progress()["scheduled_sessions"], 1)
        week = self.client.get("/scheduling/week", headers=self.auth(self.student), params={"week_start": self.future_monday.isoformat()}).json()
        self.assertEqual(week["total"], 2)
        self.assertTrue(any(row["makeup_for_session_id"] == future["id"] for row in week["items"]))

        past = self.schedule(self.past_monday)
        self.assertEqual(self.mark(past).status_code, 200)
        self.assertEqual(self.cancel_exception(past).status_code, 409)
        self.assertEqual(self.client.post(f"/class-sessions/{past['id']}/cancel", headers=self.consultant_headers, json={"reason": "Hủy sau giờ học"}).status_code, 409)
        with Session(self.engine) as db:
            self.assertEqual(db.scalar(select(func.count()).select_from(Attendance)), 1)

    def test_role_scope_and_legacy_unconfirmed_reconciliation(self):
        item = self.schedule(self.past_monday)
        self.start_class()
        outsider = self.add_user("teacher", "active")
        other_student = self.add_user("student", "active")
        self.assertEqual(self.client.post(f"/class-sessions/{item['id']}/confirm", headers=self.auth(outsider)).status_code, 403)
        self.assertEqual(self.client.post(f"/class-sessions/{item['id']}/confirm", headers=self.consultant_headers).status_code, 403)
        self.assertEqual(self.client.post(f"/class-sessions/{item['id']}/cancel", headers=self.teacher_headers, json={"reason": "Không có quyền"}).status_code, 403)
        self.assertEqual(self.makeup(item, self.past_monday + timedelta(days=1), headers=self.headers).status_code, 409)
        self.assertEqual(self.makeup(item, self.past_monday + timedelta(days=1), headers=self.teacher_headers).status_code, 403)
        self.assertEqual(self.client.get(f"/scheduling/classes/{self.english_class['id']}/progress", headers=self.auth(other_student)).status_code, 403)
        self.assertEqual(self.progress(self.auth(self.student))["total_sessions"], 2)
        self.assertEqual(self.progress(self.teacher_headers)["total_sessions"], 2)
        self.assertEqual(self.client.patch(f"/admin/class-sessions/{item['id']}/status", headers=self.headers, json={"status": "completed"}).status_code, 422)
        with Session(self.engine) as db:
            session = db.get(ClassSession, uuid.UUID(item["id"]))
            session.status = "completed"  # Simulate a pre-migration historical record without fake confirmation metadata.
            db.commit()
        historical = self.client.get(f"/class-sessions/{item['id']}", headers=self.headers)
        self.assertEqual(historical.status_code, 200)
        self.assertIsNone(historical.json()["confirmed_at"])
        self.assertEqual(self.progress()["unconfirmed_sessions"], 1)
        self.assertEqual(self.complete_class().status_code, 409)
        self.assertEqual(self.mark(item).status_code, 200)
        # Teacher may correct attendance on a historical completed row; Admin still reconciles confirmation.
        admin_mark = self.client.put(f"/class-sessions/{item['id']}/attendance/{self.student.id}", headers=self.headers, json={"status": "present"})
        self.assertEqual(admin_mark.status_code, 200, admin_mark.text)
        reconciled = self.client.patch(f"/admin/class-sessions/{item['id']}/status", headers=self.headers,
                                       json={"status": "completed", "reason": "Xác nhận hồ sơ lịch sử"})
        self.assertEqual(reconciled.status_code, 200, reconciled.text)
        self.assertEqual(reconciled.json()["confirmed_by"], str(self.admin.id))

    def test_admin_sets_missing_legacy_target_explicitly(self):
        with Session(self.engine) as db:
            from app.models.course import Course
            db.get(Course, uuid.UUID(self.course["id"])).total_sessions = None
            db.commit()
        path = f"/admin/classes/{self.english_class['id']}/session-target"
        self.assertIsNone(self.progress()["total_sessions"])
        self.assertEqual(self.client.patch(path, headers=self.consultant_headers, json={"total_sessions": 2}).status_code, 403)
        for value in (0, -1, "2"):
            self.assertEqual(self.client.patch(path, headers=self.headers, json={"total_sessions": value}).status_code, 422)
        configured = self.client.patch(path, headers=self.headers, json={"total_sessions": 2})
        self.assertEqual(configured.status_code, 200, configured.text)
        self.assertEqual(configured.json()["total_sessions_snapshot"], 2)
        self.assertEqual(self.progress()["available_to_schedule"], 2)
        self.assertEqual(self.client.patch(path, headers=self.headers, json={"total_sessions": 3}).status_code, 409)

    def test_concurrent_makeup_and_cancel_vs_confirm_postgres(self):
        if not self.postgres:
            self.skipTest("PostgreSQL required")
        parent = self.schedule(self.future_monday)
        self.start_class()
        cancelled = self.client.post(f"/class-sessions/{parent['id']}/cancel", headers=self.consultant_headers,
                                     json={"reason": "Nghỉ có kế hoạch"})
        self.assertEqual(cancelled.status_code, 200, cancelled.text)
        barrier = Barrier(2)
        def book(_):
            with TestClient(app) as client:
                barrier.wait(timeout=10)
                return client.post(f"/scheduling/sessions/{parent['id']}/makeup", headers=self.consultant_headers,
                                   json={"session_date": (self.future_monday + timedelta(days=1)).isoformat(),
                                         "shift_code": "evening_2", "room_id": self.other_room["id"]}).status_code
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sorted(pool.map(book, range(2))), [201, 409])

        past = self.schedule(self.past_monday)
        with Session(self.engine) as db:
            enrollment = db.scalar(select(Enrollment).where(Enrollment.student_id == self.student.id))
            enrollment.enrolled_at = datetime.now(timezone.utc)
            db.commit()
        barrier = Barrier(2)
        def transition(action):
            with TestClient(app) as client:
                barrier.wait(timeout=10)
                if action == "cancel":
                    return client.patch(f"/admin/class-sessions/{past['id']}/status", headers=self.headers,
                                        json={"status": "cancelled", "reason": "Xử lý ngoại lệ đồng thời"}).status_code
                return client.post(f"/class-sessions/{past['id']}/confirm", headers=self.teacher_headers).status_code
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sorted(pool.map(transition, ("cancel", "confirm"))), [200, 409])

    def test_concurrent_double_confirmation_postgres(self):
        if not self.postgres:
            self.skipTest("PostgreSQL required")
        item = self.schedule(self.past_monday)
        self.start_class()
        self.assertEqual(self.mark(item).status_code, 200)
        barrier = Barrier(2)
        def confirm(_):
            with TestClient(app) as client:
                barrier.wait(timeout=10)
                return client.post(f"/class-sessions/{item['id']}/confirm", headers=self.teacher_headers).status_code
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sorted(pool.map(confirm, range(2))), [200, 409])
        self.assertEqual(self.progress()["completed_sessions"], 1)
