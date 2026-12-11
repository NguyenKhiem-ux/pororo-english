import uuid
from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy.orm import Session

from test_courses import CourseTestCase

from app.models.enrollment import Enrollment
from app.models.learning_result import LearningResult
from app.models.registration_request import RegistrationRequest


class LearningProgressTests(CourseTestCase):
    def setUp(self):
        super().setUp()
        self.course = self.create()
        self.class_data = {
            "name": "Progress Class", "course_id": self.course["id"],
            "min_students": 1, "max_students": 20,
            "study_pattern": "246", "shift_code": "evening_1",
            "start_date": "2026-11-02", "end_date": "2026-11-14", "status": "pending",
        }
        self.english_class = self.class_fixture(self.course)
        self.teacher = self.add_user("teacher", "active")
        self.teacher_headers = self.auth(self.teacher)
        response = self.client.post("/admin/teacher-assignments", headers=self.headers, json={
            "class_id": self.english_class["id"], "teacher_id": str(self.teacher.id),
        })
        self.assertEqual(response.status_code, 201, response.text)
        room = self.client.post("/admin/rooms", headers=self.headers, json={
            "name": "Progress Room " + uuid.uuid4().hex[:8], "capacity": 20, "status": "active",
        }).json()
        self.active_student = self.add_user("student", "active")
        self.cancelled_student = self.add_user("student", "active")
        self.late_student = self.add_user("student", "active")
        self.active_enrollment = self.enroll_at(self.active_student, "2026-10-01T00:00:00+00:00")
        self.cancelled_enrollment = self.enroll_at(self.cancelled_student, "2026-10-01T00:00:00+00:00")
        self.late_enrollment = self.enroll_at(self.late_student, "2026-11-10T00:00:00+00:00")
        self.english_class = self.start_class_fixture(self.english_class, date(2026, 11, 2))
        self.sessions = {}
        with self.clock_before(date(2026, 11, 2)):
            for session_date in ("2026-11-02", "2026-11-04", "2026-11-06"):
                response = self.schedule_fixture(self.english_class, room, date.fromisoformat(session_date))
                self.assertEqual(response.status_code, 201, response.text)
                self.sessions[session_date] = response.json()["items"][0]

        # This read-model fixture represents existing results, independently of final-entry gates.
        with Session(self.engine) as db:
            db.add_all([
                LearningResult(class_id=uuid.UUID(self.english_class["id"]), student_id=self.active_student.id, midterm_score=0, final_score=10, comment="Complete", updated_by=self.teacher.id),
                LearningResult(class_id=uuid.UUID(self.english_class["id"]), student_id=self.cancelled_student.id, midterm_score=8, comment="Missing final", updated_by=self.teacher.id),
            ])
            db.commit()
        self.mark(self.active_student, "2026-11-02", "present")
        self.mark(self.active_student, "2026-11-04", "absent")
        self.mark(self.cancelled_student, "2026-11-02", "excused")
        with Session(self.engine) as db:
            enrollment = db.get(Enrollment, self.cancelled_enrollment.id)
            enrollment.status = "cancelled"
            enrollment.cancelled_by = self.admin.id
            enrollment.cancelled_at = datetime.fromisoformat("2026-11-05T00:00:00+00:00")
            db.commit()

    def enroll_at(self, student, enrolled_at):
        value = datetime.fromisoformat(enrolled_at)
        with Session(self.engine, expire_on_commit=False) as db:
            request = RegistrationRequest(
                student_id=student.id,
                requested_class_id=uuid.UUID(self.english_class["id"]),
                status="approved",
                reviewed_by=self.admin.id,
                reviewed_at=value,
            )
            db.add(request)
            db.flush()
            enrollment = Enrollment(
                request_id=request.id,
                student_id=student.id,
                class_id=uuid.UUID(self.english_class["id"]),
                status="active",
                enrolled_at=value,
            )
            db.add(enrollment)
            db.commit()
            return enrollment

    def mark(self, student, session_date, status):
        response = self.client.put(
            f"/class-sessions/{self.sessions[session_date]['id']}/attendance/{student.id}",
            headers=self.teacher_headers, json={"status": status},
        )
        self.assertEqual(response.status_code, 200, response.text)

    def test_student_progress_complete_missing_zero_and_unmarked(self):
        active = self.client.get("/learning-progress/me", headers=self.auth(self.active_student))
        self.assertEqual(active.status_code, 200)
        data = active.json()
        self.assertEqual(data["total"], 1)
        item = data["items"][0]
        self.assertEqual(Decimal(item["result"]["midterm_score"]), Decimal("0"))
        self.assertEqual(Decimal(item["result"]["final_score"]), Decimal("10"))
        self.assertIsNone(item["result"]["average_score"])
        self.assertEqual(Decimal(item["passing_score"]), Decimal("7.00"))
        self.assertEqual(item["outcome_status"], "in_progress")
        self.assertEqual(item["attendance"], {
            "total_sessions": 3, "marked_sessions": 2, "unmarked_sessions": 1,
            "present": 1, "absent": 1, "excused": 0,
            "attendance_rate": 50.0, "attendance_rate_denominator": 2,
        })

        cancelled = self.client.get("/learning-progress/me", headers=self.auth(self.cancelled_student)).json()["items"][0]
        self.assertEqual(cancelled["enrollment_status"], "cancelled")
        self.assertIsNone(cancelled["result"]["final_score"])
        self.assertIsNone(cancelled["result"]["average_score"])
        self.assertEqual(cancelled["outcome_status"], "in_progress")
        self.assertEqual(cancelled["attendance"]["total_sessions"], 2)
        self.assertEqual(cancelled["attendance"]["marked_sessions"], 1)
        self.assertEqual(cancelled["attendance"]["unmarked_sessions"], 1)
        self.assertEqual(cancelled["attendance"]["excused"], 1)

        late = self.client.get("/learning-progress/me", headers=self.auth(self.late_student)).json()["items"][0]
        self.assertIsNone(late["result"])
        self.assertEqual(late["outcome_status"], "in_progress")
        self.assertEqual(late["attendance"]["total_sessions"], 0)
        self.assertEqual(late["attendance"]["attendance_rate_denominator"], 0)

    def test_class_progress_statistics_search_filters_and_pagination(self):
        response = self.client.get(
            f"/learning-progress/classes/{self.english_class['id']}", headers=self.teacher_headers,
        )
        self.assertEqual(response.status_code, 200, response.text)
        data = response.json()
        statistics = data["statistics"]
        self.assertEqual(data["total"], 3)
        self.assertEqual(statistics["student_count"], 3)
        self.assertEqual(statistics["active_enrollment_count"], 2)
        self.assertIsNone(statistics["results_with_average"])
        self.assertIsNone(statistics["class_average_score"])
        self.assertEqual(statistics["attendance"], {
            "total_sessions": 5, "marked_sessions": 3, "unmarked_sessions": 2,
            "present": 1, "absent": 1, "excused": 1,
            "attendance_rate": 33.33, "attendance_rate_denominator": 3,
        })

        cases = [
            ({"q": self.active_student.email.upper()}, self.active_student.id),
            ({"enrollment_status": "cancelled"}, self.cancelled_student.id),
            ({"result_status": "complete"}, self.active_student.id),
            ({"result_status": "incomplete"}, self.cancelled_student.id),
            ({"result_status": "none"}, self.late_student.id),
        ]
        for params, expected in cases:
            with self.subTest(params=params):
                filtered = self.client.get(
                    f"/learning-progress/classes/{self.english_class['id']}",
                    headers=self.headers, params=params,
                ).json()
                self.assertEqual(filtered["total"], 1)
                self.assertEqual(filtered["items"][0]["student_id"], str(expected))
        page = self.client.get(
            f"/learning-progress/classes/{self.english_class['id']}",
            headers=self.headers, params={"limit": 1, "offset": 1},
        ).json()
        self.assertEqual(page["total"], 3)
        self.assertEqual(len(page["items"]), 1)

    def test_empty_class_has_null_average_and_zero_statistics(self):
        empty = self.class_fixture(self.course)
        data = self.client.get(f"/learning-progress/classes/{empty['id']}", headers=self.headers).json()
        self.assertEqual(data["total"], 0)
        self.assertEqual(data["items"], [])
        self.assertEqual(data["statistics"]["student_count"], 0)
        self.assertEqual(data["statistics"]["active_enrollment_count"], 0)
        self.assertIsNone(data["statistics"]["results_with_average"])
        self.assertIsNone(data["statistics"]["class_average_score"])
        self.assertEqual(data["statistics"]["attendance"]["total_sessions"], 0)

    def test_rbac_teacher_scope_student_ownership_and_missing(self):
        other_teacher = self.add_user("teacher", "active")
        consultant = self.add_user("consultant", "active")
        self.assertEqual(self.client.get("/learning-progress/me").status_code, 401)
        for user in (self.admin, self.teacher, consultant):
            self.assertEqual(self.client.get("/learning-progress/me", headers=self.auth(user)).status_code, 403)
        self.assertEqual(self.client.get(
            f"/learning-progress/classes/{self.english_class['id']}", headers=self.auth(other_teacher),
        ).status_code, 403)
        self.assertEqual(self.client.get(
            f"/learning-progress/classes/{self.english_class['id']}", headers=self.auth(self.active_student),
        ).status_code, 403)
        self.assertEqual(self.client.get(
            f"/learning-progress/classes/{self.english_class['id']}", headers=self.auth(consultant),
        ).status_code, 403)
        self.assertEqual(self.client.get(
            f"/learning-progress/students/{self.active_student.id}", headers=self.teacher_headers,
        ).status_code, 200)
        self.assertEqual(self.client.get(
            f"/learning-progress/students/{self.active_student.id}", headers=self.auth(other_teacher),
        ).status_code, 403)
        self.assertEqual(self.client.get(
            f"/learning-progress/students/{self.active_student.id}", headers=self.auth(self.active_student),
        ).status_code, 403)
        self.assertEqual(self.client.get(
            f"/learning-progress/students/{self.active_student.id}", headers=self.headers,
        ).status_code, 200)
        self.assertEqual(self.client.get(
            f"/learning-progress/students/{uuid.uuid4()}", headers=self.headers,
        ).status_code, 404)
        for path in ("/learning-progress/me", f"/learning-progress/classes/{self.english_class['id']}"):
            for params in ({"limit": 0}, {"limit": 101}, {"offset": -1}):
                headers = self.auth(self.active_student) if path.endswith("/me") else self.headers
                self.assertEqual(self.client.get(path, headers=headers, params=params).status_code, 422)
        self.assertEqual(self.client.get(
            f"/learning-progress/classes/{self.english_class['id']}",
            headers=self.headers, params={"result_status": "bad"},
        ).status_code, 422)


if __name__ == "__main__":
    import unittest
    unittest.main()
