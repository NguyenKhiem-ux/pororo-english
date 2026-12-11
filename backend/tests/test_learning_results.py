import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from threading import Barrier

from alembic.migration import MigrationContext
from alembic.operations import Operations
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, delete, func, inspect, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from test_courses import CourseTestCase, load_migration

from app.main import app
from app.models.enrollment import Enrollment
from app.models.course import Course
from app.models.learning_result import LearningResult
from app.models.registration_request import RegistrationRequest
from app.models.user import User


class LearningResultTests(CourseTestCase):
    def setUp(self):
        super().setUp()
        course = self.create(total_sessions=1)
        self.class_data = {
            "name": "Learning Result Class", "course_id": course["id"],
            "min_students": 1, "max_students": 20,
            "study_pattern": "246", "shift_code": "evening_1", "status": "pending",
        }
        self.english_class = self.class_fixture(course)
        self.teacher = self.add_user("teacher", "active")
        response = self.client.post("/admin/teacher-assignments", headers=self.headers, json={
            "class_id": self.english_class["id"], "teacher_id": str(self.teacher.id),
        })
        self.assertEqual(response.status_code, 201, response.text)
        self.assignment = response.json()
        self.teacher_headers = self.auth(self.teacher)
        self.student = self.add_user("student", "active")
        self.enrollment = self.enroll(self.student)
        self.english_class = self.start_class_fixture(self.english_class, self.past_class_day("246", 14) - timedelta(days=self.past_class_day("246", 14).weekday()))
        self.class_data = {key: self.english_class[key] for key in self.class_data}
        with Session(self.engine) as db:
            db.get(Enrollment, self.enrollment.id).enrolled_at = datetime(2020, 1, 1, tzinfo=timezone.utc)
            db.commit()
        self.prepare_one_confirmed_session(self.english_class["id"], course["id"], teacher=self.teacher)

    def enroll(self, student):
        with Session(self.engine, expire_on_commit=False) as db:
            request = RegistrationRequest(
                student_id=student.id,
                requested_class_id=uuid.UUID(self.english_class["id"]),
                status="approved",
                reviewed_by=self.admin.id,
                reviewed_at=datetime.now(timezone.utc),
            )
            db.add(request)
            db.flush()
            enrollment = Enrollment(
                request_id=request.id,
                student_id=student.id,
                class_id=uuid.UUID(self.english_class["id"]),
                status="active",
            )
            db.add(enrollment)
            db.commit()
            return enrollment

    def patch_result(self, body, student=None, headers=None, class_id=None):
        return self.client.patch(
            f"/classes/{class_id or self.english_class['id']}/learning-results/{(student or self.student).id}",
            headers=headers or self.teacher_headers,
            json=body,
        )

    def complete_class_with_one_taught_session(self):
        completed = self.complete_fixture(self.english_class)
        self.assertEqual(completed.status_code, 200, completed.text)
        return completed.json()

    def test_patch_tri_state_boundaries_decimals_and_average(self):
        first = self.patch_result({"midterm_score": 0, "comment": "Khoi dau"})
        self.assertEqual(first.status_code, 200, first.text)
        result = first.json()
        self.assertEqual(Decimal(result["midterm_score"]), Decimal("0"))
        self.assertIsNone(result["final_score"])
        self.assertIsNone(result["average_score"])
        completed = self.patch_result({"final_score": 10})
        self.assertEqual(completed.json()["id"], result["id"])
        self.assertIsNone(completed.json()["average_score"])

        comment_only = self.patch_result({"comment": "  Tot  "}).json()
        self.assertEqual(comment_only["comment"], "Tot")
        self.assertEqual(Decimal(comment_only["midterm_score"]), Decimal("0"))
        self.assertEqual(Decimal(comment_only["final_score"]), Decimal("10"))
        cleared = self.patch_result({"midterm_score": None}).json()
        self.assertIsNone(cleared["midterm_score"])
        self.assertEqual(Decimal(cleared["final_score"]), Decimal("10"))
        self.assertIsNone(cleared["average_score"])
        decimal_result = self.patch_result({"midterm_score": "7.25", "final_score": "8.75"}).json()
        self.assertIsNone(decimal_result["average_score"])
        self.assertEqual(Decimal(decimal_result["midterm_score"]), Decimal("7.25"))
        self.assertEqual(Decimal(decimal_result["final_score"]), Decimal("8.75"))

    def test_backend_course_outcome_and_completed_class_threshold_snapshot(self):
        students = []
        for index, (score, expected) in enumerate(((8, "passed"), (7, "passed"), (6.5, "failed"), (None, "not_evaluated"))):
            student = self.student if index == 0 else self.add_user("student", "active")
            if index:
                self.enroll(student)
            if score is not None:
                saved = self.patch_result({"final_score": score}, student=student)
                self.assertEqual(saved.status_code, 200, saved.text)
                self.assertEqual(saved.json()["outcome_status"], "in_progress")
            students.append((student, score, expected))
        self.complete_class_with_one_taught_session()
        history = self.client.get("/learning-results", headers=self.headers).json()["items"]
        for student, score, expected in students:
            saved = next(row for row in history if row["student_id"] == str(student.id))
            self.assertEqual(saved["outcome_status"], expected)
            self.assertEqual(Decimal(saved["passing_score"]), Decimal("7.00"))
            self.assertEqual(None if saved["final_score"] is None else Decimal(saved["final_score"]), None if score is None else Decimal(str(score)))
            self.assertEqual(self.patch_result({"final_score": 10}, student=student, headers=self.headers).status_code, 403)
        course_id = self.class_data["course_id"]
        course = self.client.get(f"/admin/courses/{course_id}", headers=self.headers).json()
        updated = self.client.put(f"/admin/courses/{course_id}", headers=self.headers, json={**self.data, "code": course["code"], "passing_score": "9.00"})
        self.assertEqual(updated.status_code, 200, updated.text)
        saved = self.client.get("/learning-results", headers=self.headers).json()["items"]
        self.assertTrue(all(Decimal(row["passing_score"]) == Decimal("7.00") for row in saved))

    def test_validation_scores_comment_and_immutable_identity(self):
        valid_comment = self.patch_result({"comment": "x" * 1000})
        self.assertEqual(valid_comment.status_code, 200)
        invalid = [
            {}, {"midterm_score": -0.01}, {"midterm_score": 10.01},
            {"final_score": "NaN"}, {"final_score": "Infinity"},
            {"midterm_score": True}, {"final_score": "bad"},
            {"comment": "x" * 1001},
            {"comment": "x", "student_id": str(self.student.id)},
            {"comment": "x", "class_id": self.english_class["id"]},
        ]
        for body in invalid:
            with self.subTest(body=body):
                self.assertEqual(self.patch_result(body).status_code, 422)
        self.assertEqual(self.patch_result({"midterm_score": 10, "final_score": 0}).status_code, 200)

    def test_batch_atomic_update_and_duplicate_validation(self):
        second = self.add_user("student", "active")
        self.enroll(second)
        outsider = self.add_user("student", "active")
        path = f"/classes/{self.english_class['id']}/learning-results"
        failed = self.client.patch(path, headers=self.teacher_headers, json={"items": [
            {"student_id": str(self.student.id), "midterm_score": 8},
            {"student_id": str(outsider.id), "midterm_score": 9},
        ]})
        self.assertEqual(failed.status_code, 409)
        self.assertEqual(self.client.get("/learning-results", headers=self.headers).json()["total"], 0)
        duplicate = self.client.patch(path, headers=self.teacher_headers, json={"items": [
            {"student_id": str(self.student.id), "midterm_score": 8},
            {"student_id": str(self.student.id), "final_score": 9},
        ]})
        self.assertEqual(duplicate.status_code, 422)
        saved = self.client.patch(path, headers=self.teacher_headers, json={"items": [
            {"student_id": str(self.student.id), "midterm_score": 8, "comment": "A"},
            {"student_id": str(second.id), "final_score": 9.5},
        ]})
        self.assertEqual(saved.status_code, 200, saved.text)
        self.assertEqual(saved.json()["total"], 2)
        updated = self.client.patch(path, headers=self.teacher_headers, json={"items": [
            {"student_id": str(self.student.id), "final_score": 6},
            {"student_id": str(second.id), "midterm_score": 7.5},
        ]})
        self.assertEqual(updated.status_code, 200)
        self.assertTrue(all(row["average_score"] is None for row in updated.json()["items"]))
        self.assertEqual({Decimal(row["midterm_score"]) for row in updated.json()["items"]}, {Decimal("8"), Decimal("7.5")})
        self.assertEqual({Decimal(row["final_score"]) for row in updated.json()["items"]}, {Decimal("6"), Decimal("9.5")})

    def test_rbac_roster_student_ownership_and_filters(self):
        result = self.patch_result({"midterm_score": 7, "final_score": 9}).json()
        roster = self.client.get(
            f"/classes/{self.english_class['id']}/learning-results", headers=self.teacher_headers,
        )
        self.assertEqual(roster.status_code, 200)
        self.assertEqual(roster.json()["total"], 1)
        self.assertEqual(roster.json()["items"][0]["result"]["id"], result["id"])
        other_teacher = self.add_user("teacher", "active")
        other_student = self.add_user("student", "active")
        consultant = self.add_user("consultant", "active")
        denied_headers = [self.auth(user) for user in (other_teacher, other_student, consultant)]
        denied_headers.append(self.role_headers("teacher", "inactive"))

        for headers in denied_headers:
            self.assertEqual(self.client.get(
                f"/classes/{self.english_class['id']}/learning-results", headers=headers,
            ).status_code, 403)
        self.assertEqual(self.client.get(f"/classes/{self.english_class['id']}/learning-results").status_code, 401)
        self.assertEqual(self.patch_result({"comment": "Denied"}, headers=self.auth(other_teacher)).status_code, 403)
        self.assertEqual(self.patch_result({"comment": "Denied"}, headers=self.auth(consultant)).status_code, 403)
        self.assertEqual(self.patch_result({"comment": "Denied"}, headers=self.auth(self.student)).status_code, 403)

        own = self.client.get("/learning-results", headers=self.auth(self.student)).json()
        self.assertEqual(own["total"], 1)
        self.assertEqual(own["items"][0]["student_id"], str(self.student.id))
        self.assertEqual(self.client.get("/learning-results", headers=self.auth(other_student)).json()["total"], 0)
        self.assertEqual(self.client.get("/learning-results", headers=self.auth(self.student), params={
            "student_id": str(other_student.id),
        }).status_code, 403)
        self.assertEqual(self.client.get("/learning-results", headers=self.auth(consultant)).status_code, 403)
        filtered = self.client.get("/learning-results", headers=self.headers, params={
            "student_id": str(self.student.id), "class_id": self.english_class["id"], "limit": 1,
        }).json()
        self.assertEqual(filtered["total"], 1)

    def test_cancelled_enrollment_and_completed_class_preserve_admin_history(self):
        result = self.patch_result({"midterm_score": 6, "comment": "Original"}).json()
        with Session(self.engine) as db:
            enrollment = db.get(Enrollment, self.enrollment.id)
            enrollment.status = "cancelled"
            enrollment.cancelled_by = self.admin.id
            enrollment.cancelled_at = datetime.now(timezone.utc)
            db.commit()
        self.assertEqual(self.patch_result({"final_score": 8}).status_code, 409)
        self.assertEqual(self.patch_result({"final_score": 8}, headers=self.headers).status_code, 403)
        outsider = self.add_user("student", "active")
        self.assertEqual(self.patch_result({"midterm_score": 5}, student=outsider).status_code, 409)
        self.enroll(self.add_user("student", "active"))
        self.complete_class_with_one_taught_session()
        self.assertEqual(self.patch_result({"comment": "Teacher edit"}).status_code, 403)
        self.assertEqual(self.patch_result({"comment": "Admin history correction"}, headers=self.headers).status_code, 403)
        history = self.client.get("/learning-results", headers=self.auth(self.student)).json()
        self.assertEqual(history["total"], 1)
        self.assertEqual(history["items"][0]["id"], result["id"])
        self.assertEqual(history["items"][0]["comment"], "Original")
        self.assertIsNone(history["items"][0]["final_score"])

    def test_database_constraints_and_migration(self):
        saved = self.patch_result({"midterm_score": 5}).json()
        columns = inspect(self.engine).get_columns("learning_results", schema=self.schema if self.postgres else None)
        self.assertEqual({column["name"] for column in columns}, set(LearningResult.__table__.columns.keys()))
        with Session(self.engine) as db:
            db.add(LearningResult(
                class_id=uuid.UUID(self.english_class["id"]),
                student_id=self.student.id,
                midterm_score=Decimal("11"),
                updated_by=self.admin.id,
            ))
            with self.assertRaises(IntegrityError):
                db.commit()
        with Session(self.engine) as db:
            db.add(LearningResult(
                class_id=uuid.UUID(saved["class_id"]),
                student_id=self.student.id,
                final_score=Decimal("9"),
                updated_by=self.admin.id,
            ))
            with self.assertRaises(IntegrityError):
                db.commit()

        temporary = create_engine("sqlite://")
        self.addCleanup(temporary.dispose)
        with temporary.begin() as connection, Operations.context(MigrationContext.configure(connection)):
            User.__table__.create(connection)
            for filename in (
                "a482c7e910bd_create_courses_table.py",
                "b715da809e23_create_english_classes.py",
                "c926e4f310ab_create_rooms_allocations.py",
                "d037f5a421bc_create_teacher_assignments.py",
                "e148a6b532cd_create_registrations_enrollments.py",
                "f259b7c643de_create_class_sessions.py",
                "a36c8e9d104f_create_attendance.py",
            ):
                load_migration(filename).upgrade()
            migration = load_migration("b47d9f6e205a_create_learning_results.py")
            migration.upgrade()
            self.assertIn("learning_results", inspect(connection).get_table_names())
            migration.downgrade()
            self.assertNotIn("learning_results", inspect(connection).get_table_names())

    def test_concurrent_partial_updates_no_lost_update_postgres(self):
        if not self.postgres:
            self.skipTest("PostgreSQL required")
        barrier = Barrier(2)

        def patch(body):
            with TestClient(app) as client:
                barrier.wait(timeout=10)
                return client.patch(
                    f"/classes/{self.english_class['id']}/learning-results/{self.student.id}",
                    headers=self.teacher_headers, json=body,
                ).status_code

        with ThreadPoolExecutor(max_workers=2) as executor:
            self.assertEqual(sorted(executor.map(patch, [
                {"midterm_score": 6.5}, {"final_score": 9.5},
            ])), [200, 200])
        result = self.client.get("/learning-results", headers=self.headers).json()["items"][0]
        self.assertEqual(Decimal(result["midterm_score"]), Decimal("6.5"))
        self.assertEqual(Decimal(result["final_score"]), Decimal("9.5"))
        self.assertIsNone(result["average_score"])

        with Session(self.engine) as db:
            db.execute(delete(LearningResult))
            db.commit()
        barrier = Barrier(2)

        def insert(score):
            with Session(self.engine) as db:
                db.add(LearningResult(
                    class_id=uuid.UUID(self.english_class["id"]),
                    student_id=self.student.id,
                    midterm_score=score,
                    updated_by=self.teacher.id,
                ))
                barrier.wait(timeout=10)
                try:
                    db.commit()
                    return "ok"
                except IntegrityError as exc:
                    db.rollback()
                    return exc.orig.sqlstate

        with ThreadPoolExecutor(max_workers=2) as executor:
            self.assertEqual(sorted(executor.map(insert, [Decimal("5"), Decimal("6")])), ["23505", "ok"])
        with Session(self.engine) as db:
            self.assertEqual(db.scalar(select(func.count()).select_from(LearningResult)), 1)


if __name__ == "__main__":
    import unittest
    unittest.main()
