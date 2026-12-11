import uuid
from datetime import datetime, timezone
from sqlalchemy import event
from sqlalchemy.orm import Session
from test_courses import CourseTestCase
from app.models.enrollment import Enrollment
from app.models.english_class import EnglishClass
from app.models.registration_request import RegistrationRequest


class SystemStabilizationTests(CourseTestCase):
    def test_scheduling_catalog_query_count_does_not_grow_with_classes(self):
        course = self.create()
        for _ in range(9):
            self.class_fixture(course)
        headers = self.role_headers("consultant", "active")

        def measure():
            queries = []
            def count(*args):
                queries.append(args[2])
            event.listen(self.engine, "before_cursor_execute", count)
            try:
                response = self.client.get("/scheduling/classes", headers=headers)
            finally:
                event.remove(self.engine, "before_cursor_execute", count)
            self.assertEqual(response.status_code, 200, response.text)
            for row in response.json()["items"]:
                self.assertEqual((row["course_id"], row["course_name"]), (course["id"], course["name"]))
                self.assertEqual((row["completed_sessions"], row["scheduled_sessions"]), (0, 0))
            return len(response.json()["items"]), len(queries)

        small = measure()
        for _ in range(4):
            self.class_fixture(course)
        large = measure()
        self.assertEqual((small[0], large[0]), (9, 13))
        self.assertEqual(small[1], large[1])
        self.assertLessEqual(large[1], 7)

    def test_enrollment_class_catalog_is_paginated_includes_completed_history_and_staff_only(self):
        course = self.create()
        classes = [self.class_fixture(course) for _ in range(3)]
        student = self.add_user("student", "active")
        with Session(self.engine) as db:
            historical = db.get(EnglishClass, uuid.UUID(classes[-1]["id"]))
            historical.status = "completed"
            request = RegistrationRequest(student_id=student.id, course_id=historical.course_id, requested_class_id=historical.id,
                                          study_pattern=historical.study_pattern, shift_code=historical.shift_code,
                                          status="approved", reviewed_by=self.admin.id, reviewed_at=datetime.now(timezone.utc))
            db.add(request); db.flush()
            db.add(Enrollment(request_id=request.id, student_id=student.id, class_id=historical.id))
            db.commit()
        headers = self.role_headers("consultant", "active")
        pages = [self.client.get("/staff/enrollment-classes", headers=headers, params={"limit": 1, "offset": offset}) for offset in range(3)]
        self.assertTrue(all(r.status_code == 200 for r in pages))
        self.assertTrue(all(r.json()["total"] == 3 for r in pages))
        rows = [r.json()["items"][0] for r in pages]
        self.assertEqual({r["id"] for r in rows}, {r["id"] for r in classes})
        self.assertEqual(next(r for r in rows if r["id"] == classes[-1]["id"])["status"], "completed")
        for role in ("student", "teacher"):
            self.assertEqual(self.client.get("/staff/enrollment-classes", headers=self.role_headers(role, "active")).status_code, 403)
        self.assertEqual(self.client.get("/staff/enrollment-classes").status_code, 401)
        self.assertEqual(self.client.get("/staff/enrollment-classes", headers=headers, params={"limit": 0}).status_code, 422)
