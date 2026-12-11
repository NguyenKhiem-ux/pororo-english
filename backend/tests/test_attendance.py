import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from threading import Barrier
from unittest.mock import patch

from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine, func, inspect, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from test_courses import CourseTestCase, load_migration

from app.main import app
from app.models.attendance import Attendance, AttendanceChange
from app.models.enrollment import Enrollment
from app.models.registration_request import RegistrationRequest
from app.models.user import User


class AttendanceTests(CourseTestCase):
    def setUp(self):
        super().setUp()
        course = self.create()
        self.class_data = {
            "name": "Attendance Class", "course_id": course["id"],
            "min_students": 1, "max_students": 20,
            "study_pattern": "246", "shift_code": "evening_1",
            "start_date": "2026-11-02",
            "end_date": (datetime.now(timezone.utc) + timedelta(days=365)).date().isoformat(),
            "status": "pending",
        }
        self.english_class = self.class_fixture(course)
        self.teacher = self.add_user("teacher", "active")
        response = self.client.post("/admin/teacher-assignments", headers=self.headers, json={
            "class_id": self.english_class["id"], "teacher_id": str(self.teacher.id),
        })
        self.assertEqual(response.status_code, 201, response.text)
        self.assignment = response.json()
        response = self.client.post("/admin/rooms", headers=self.headers, json={
            "name": "Attendance Room " + uuid.uuid4().hex[:8], "capacity": 20, "status": "active",
        })
        self.assertEqual(response.status_code, 201, response.text)
        self.room = response.json()
        self.student = self.add_user("student", "active")
        self.enrollment = self.enroll_at(self.student, "2026-10-01T00:00:00+00:00")
        self.english_class = self.start_class_fixture(self.english_class, date(2026, 11, 2))
        self.class_data = {key: self.english_class[key] for key in self.class_data}
        response = self.create_session("2026-11-02")
        self.assertEqual(response.status_code, 201, response.text)
        self.session = response.json()["items"][0]
        self.teacher_headers = self.auth(self.teacher)

    def create_session(self, session_date):
        return self.schedule_fixture(self.english_class, self.room, date.fromisoformat(session_date))

    def enroll_at(self, student, enrolled_at, cancelled_at=None):
        with Session(self.engine, expire_on_commit=False) as db:
            request = RegistrationRequest(
                student_id=student.id,
                requested_class_id=uuid.UUID(self.english_class["id"]),
                status="approved",
                reviewed_by=self.admin.id,
                reviewed_at=datetime.fromisoformat(enrolled_at),
            )
            db.add(request)
            db.flush()
            enrollment = Enrollment(
                request_id=request.id,
                student_id=student.id,
                class_id=uuid.UUID(self.english_class["id"]),
                status="cancelled" if cancelled_at else "active",
                enrolled_at=datetime.fromisoformat(enrolled_at),
                cancelled_by=self.admin.id if cancelled_at else None,
                cancelled_at=datetime.fromisoformat(cancelled_at) if cancelled_at else None,
            )
            db.add(enrollment)
            db.commit()
            return enrollment

    def mark(self, student=None, session=None, headers=None, **data):
        target_student = student or self.student
        target_session = session or self.session
        return self.client.put(
            f"/class-sessions/{target_session['id']}/attendance/{target_student.id}",
            headers=headers or self.teacher_headers,
            json={"status": data.get("status", "present"), "note": data.get("note")},
        )

    def test_roster_single_mark_update_and_admin_correction(self):
        roster = self.client.get(
            f"/class-sessions/{self.session['id']}/attendance", headers=self.teacher_headers,
        )
        self.assertEqual(roster.status_code, 200)
        self.assertEqual(roster.json()["total"], 1)
        self.assertIsNone(roster.json()["items"][0]["attendance"])

        created = self.mark(note="Dung gio")
        self.assertEqual(created.status_code, 200, created.text)
        first = created.json()
        self.assertEqual(first["status"], "present")
        self.assertEqual(first["marked_by"], str(self.teacher.id))
        updated = self.mark(status="absent", note="Vang")
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.json()["id"], first["id"])
        self.assertEqual(updated.json()["status"], "absent")

        path = f"/admin/class-sessions/{self.session['id']}/status"
        self.assertEqual(self.client.patch(path, headers=self.headers, json={"status": "completed", "reason": "Xác nhận ngoại lệ"}).status_code, 200)
        self.assertEqual(self.mark(status="present", note="Teacher correction").status_code, 200)
        corrected = self.mark(headers=self.headers, status="excused", note="Admin correction")
        self.assertEqual(corrected.status_code, 200)
        self.assertEqual(corrected.json()["marked_by"], str(self.admin.id))
        self.assertEqual(corrected.json()["status"], "excused")
        with Session(self.engine) as db:
            changes = db.scalars(select(AttendanceChange).order_by(AttendanceChange.changed_at, AttendanceChange.id)).all()
            self.assertEqual(len(changes), 2)
            self.assertEqual({(row.old_status, row.new_status, row.changed_by) for row in changes}, {
                ("absent", "present", self.teacher.id), ("present", "excused", self.admin.id),
            })

    def test_teacher_marks_during_session(self):
        started = self.client.put(f"/admin/classes/{self.english_class['id']}", headers=self.headers,
                                  json={**self.class_data, "status": "ongoing"})
        self.assertEqual(started.status_code, 200, started.text)
        with patch("app.api.attendance.datetime") as clock:
            clock.now.return_value = datetime(2026, 11, 2, 11, 30, tzinfo=timezone.utc)
            response = self.mark(status="present")
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["status"], "present")

    def test_teacher_corrects_confirmed_session_without_changing_completion_or_scores(self):
        started = self.client.put(f"/admin/classes/{self.english_class['id']}", headers=self.headers,
                                  json={**self.class_data, "status": "ongoing"})
        self.assertEqual(started.status_code, 200, started.text)
        first = self.mark(status="present", note="Initial")
        self.assertEqual(first.status_code, 200, first.text)
        result_path = f"/classes/{self.english_class['id']}/learning-results/{self.student.id}"
        confirmed = self.client.post(f"/class-sessions/{self.session['id']}/confirm", headers=self.teacher_headers)
        self.assertEqual(confirmed.status_code, 200, confirmed.text)
        with Session(self.engine) as db:
            from app.models.english_class import EnglishClass
            db.get(EnglishClass, uuid.UUID(self.english_class["id"])).total_sessions_snapshot = 1
            db.commit()
        result = self.client.patch(result_path, headers=self.teacher_headers, json={"midterm_score": 7, "final_score": 8})
        self.assertEqual(result.status_code, 200, result.text)
        result_before = result.json()
        confirmed_at = confirmed.json()["confirmed_at"]
        progress_path = f"/scheduling/classes/{self.english_class['id']}/progress"
        progress_before = self.client.get(progress_path, headers=self.teacher_headers).json()

        other_teacher = self.add_user("teacher", "active")
        self.assertEqual(self.mark(headers=self.auth(other_teacher), status="absent").status_code, 403)
        absent = self.mark(status="absent", note="Absent correction")
        self.assertEqual(absent.status_code, 200, absent.text)
        present = self.mark(status="present", note="Returned correction")
        self.assertEqual(present.status_code, 200, present.text)
        self.assertEqual(present.json()["id"], first.json()["id"])
        self.assertEqual(self.mark(status="present", note="Returned correction").status_code, 200)

        roster = self.client.get(f"/class-sessions/{self.session['id']}/attendance", headers=self.teacher_headers)
        self.assertEqual(roster.status_code, 200, roster.text)
        self.assertEqual(roster.json()["items"][0]["attendance"]["status"], "present")
        self.assertEqual(roster.json()["items"][0]["attendance"]["note"], "Returned correction")
        session = self.client.get(f"/class-sessions/{self.session['id']}", headers=self.teacher_headers).json()
        self.assertEqual((session["status"], session["confirmed_at"]), ("completed", confirmed_at))
        self.assertEqual(self.client.get(progress_path, headers=self.teacher_headers).json(), progress_before)
        result_after = self.client.get(f"/classes/{self.english_class['id']}/learning-results",
                                       headers=self.teacher_headers).json()["items"][0]["result"]
        self.assertEqual((result_after["midterm_score"], result_after["final_score"], result_after["outcome_status"]),
                         (result_before["midterm_score"], result_before["final_score"], result_before["outcome_status"]))
        with Session(self.engine) as db:
            self.assertEqual(db.scalar(select(func.count()).select_from(Attendance)), 1)
            changes = db.scalars(select(AttendanceChange).order_by(AttendanceChange.changed_at, AttendanceChange.id)).all()
            self.assertEqual(len(changes), 2)
            self.assertEqual({(row.old_status, row.new_status, row.old_note, row.new_note) for row in changes}, {
                ("present", "absent", "Initial", "Absent correction"),
                ("absent", "present", "Absent correction", "Returned correction"),
            })
            self.assertTrue(all(row.changed_by == self.teacher.id and row.changed_at for row in changes))

    def test_batch_is_atomic_and_rejects_duplicates(self):
        second = self.add_user("student", "active")
        self.enroll_at(second, "2026-10-02T00:00:00+00:00")
        outsider = self.add_user("student", "active")
        path = f"/class-sessions/{self.session['id']}/attendance"
        invalid = self.client.put(path, headers=self.teacher_headers, json={"items": [
            {"student_id": str(self.student.id), "status": "present"},
            {"student_id": str(outsider.id), "status": "absent"},
        ]})
        self.assertEqual(invalid.status_code, 409)
        self.assertEqual(self.client.get("/attendance", headers=self.headers).json()["total"], 0)
        duplicate = self.client.put(path, headers=self.teacher_headers, json={"items": [
            {"student_id": str(self.student.id), "status": "present"},
            {"student_id": str(self.student.id), "status": "absent"},
        ]})
        self.assertEqual(duplicate.status_code, 422)
        saved = self.client.put(path, headers=self.teacher_headers, json={"items": [
            {"student_id": str(self.student.id), "status": "present", "note": "OK"},
            {"student_id": str(second.id), "status": "absent"},
        ]})
        self.assertEqual(saved.status_code, 200, saved.text)
        self.assertEqual(saved.json()["total"], 2)
        self.assertEqual({row["status"] for row in saved.json()["items"]}, {"present", "absent"})

    def test_rejects_wrong_student_cancelled_and_future_sessions(self):
        outsider = self.add_user("student", "active")
        self.assertEqual(self.mark(outsider).status_code, 409)
        self.assertEqual(self.client.put(
            f"/class-sessions/{self.session['id']}/attendance/{uuid.uuid4()}",
            headers=self.teacher_headers, json={"status": "present"},
        ).status_code, 404)
        self.assertEqual(self.client.put(
            f"/class-sessions/{uuid.uuid4()}/attendance/{self.student.id}",
            headers=self.teacher_headers, json={"status": "present"},
        ).status_code, 404)

        future_date = (datetime.now(timezone.utc) + timedelta(days=1)).date()
        while future_date.weekday() not in (0, 2, 4):
            future_date += timedelta(days=1)
        future = self.create_session(future_date.isoformat()).json()["items"][0]
        self.assertEqual(self.mark(session=future).status_code, 409)
        cancelled = self.create_session("2026-11-04").json()["items"][0]
        cancelled_response = self.client.patch(
            f"/admin/class-sessions/{cancelled['id']}/status",
            headers=self.headers, json={"status": "cancelled", "reason": "Lớp nghỉ đột xuất", "confirm_not_held": True},
        )
        self.assertEqual(cancelled_response.status_code, 200, cancelled_response.text)
        self.assertEqual(self.mark(session=cancelled).status_code, 409)
        for body in [
            {}, {"status": "late"}, {"status": "present", "note": "x" * 501},
            {"status": "present", "student_id": str(self.student.id)},
        ]:
            self.assertEqual(self.client.put(
                f"/class-sessions/{self.session['id']}/attendance/{self.student.id}",
                headers=self.teacher_headers, json=body,
            ).status_code, 422)

    def test_rbac_ownership_history_filters_and_statistics(self):
        second_session = self.create_session("2026-11-04").json()["items"][0]
        third_session = self.create_session("2026-11-06").json()["items"][0]
        self.assertEqual(self.mark(status="present").status_code, 200)
        self.assertEqual(self.mark(session=second_session, status="absent").status_code, 200)
        self.assertEqual(self.mark(session=third_session, status="excused").status_code, 200)
        other_teacher = self.add_user("teacher", "active")
        other_student = self.add_user("student", "active")
        consultant = self.add_user("consultant", "active")
        denied_headers = [self.auth(user) for user in (other_teacher, other_student, consultant)]
        denied_headers.append(self.role_headers("teacher", "inactive"))

        for headers in denied_headers:
            self.assertEqual(self.client.get(
                f"/class-sessions/{self.session['id']}/attendance", headers=headers,
            ).status_code, 403)
        self.assertEqual(self.client.get(f"/class-sessions/{self.session['id']}/attendance").status_code, 401)
        self.assertEqual(self.mark(headers=self.auth(other_teacher)).status_code, 403)
        self.assertEqual(self.mark(headers=self.auth(self.student)).status_code, 403)

        own = self.client.get("/attendance", headers=self.auth(self.student), params={
            "status": "present", "date_from": "2026-11-01", "date_to": "2026-11-03",
        }).json()
        self.assertEqual(own["total"], 1)
        self.assertEqual(own["items"][0]["student_id"], str(self.student.id))
        self.assertEqual(self.client.get("/attendance", headers=self.auth(other_student)).json()["total"], 0)
        self.assertEqual(self.client.get("/attendance", headers=self.auth(self.student), params={
            "student_id": str(other_student.id),
        }).status_code, 403)
        self.assertEqual(self.client.get("/attendance", headers=self.auth(consultant)).status_code, 403)
        teacher_history = self.client.get("/attendance", headers=self.teacher_headers).json()
        self.assertEqual(teacher_history["total"], 3)
        statistics = self.client.get("/attendance/statistics", headers=self.auth(self.student)).json()
        self.assertEqual(statistics, {
            "present": 1, "absent": 1, "excused": 1,
            "total_marked": 3, "attendance_rate": 33.33,
        })
        self.assertEqual(self.client.get("/attendance", headers=self.headers, params={
            "date_from": "2026-11-03", "date_to": "2026-11-02",
        }).status_code, 422)

    def test_cancelled_enrollment_keeps_past_history_not_future_roster(self):
        self.assertEqual(self.mark(status="present").status_code, 200)
        with Session(self.engine) as db:
            enrollment = db.get(Enrollment, self.enrollment.id)
            enrollment.status = "cancelled"
            enrollment.cancelled_by = self.admin.id
            enrollment.cancelled_at = datetime.fromisoformat("2026-11-05T00:00:00+00:00")
            db.commit()
        past = self.client.get(
            f"/class-sessions/{self.session['id']}/attendance", headers=self.headers,
        ).json()
        self.assertEqual(past["total"], 1)
        self.assertEqual(past["items"][0]["attendance"]["status"], "present")
        self.assertEqual(self.client.get("/attendance", headers=self.auth(self.student)).json()["total"], 1)

        later = self.create_session("2026-11-06").json()["items"][0]
        later_roster = self.client.get(
            f"/class-sessions/{later['id']}/attendance", headers=self.headers,
        ).json()
        self.assertEqual(later_roster["total"], 0)
        self.assertEqual(self.mark(session=later).status_code, 409)

    def test_database_unique_constraint_and_migration(self):
        saved = self.mark().json()
        columns = inspect(self.engine).get_columns("attendance", schema=self.schema if self.postgres else None)
        self.assertEqual({column["name"] for column in columns}, set(Attendance.__table__.columns.keys()))
        with Session(self.engine) as db:
            db.add(Attendance(
                session_id=uuid.UUID(saved["session_id"]),
                student_id=self.student.id,
                status="absent",
                marked_by=self.admin.id,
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
            ):
                load_migration(filename).upgrade()
            migration = load_migration("a36c8e9d104f_create_attendance.py")
            migration.upgrade()
            self.assertIn("attendance", inspect(connection).get_table_names())
            migration.downgrade()
            self.assertNotIn("attendance", inspect(connection).get_table_names())

    def test_concurrent_duplicate_insert_postgres(self):
        if not self.postgres:
            self.skipTest("PostgreSQL required")
        barrier = Barrier(2)

        def insert(status):
            with Session(self.engine) as db:
                db.add(Attendance(
                    session_id=uuid.UUID(self.session["id"]),
                    student_id=self.student.id,
                    status=status,
                    marked_by=self.teacher.id,
                ))
                barrier.wait(timeout=10)
                try:
                    db.commit()
                    return "ok"
                except IntegrityError as exc:
                    db.rollback()
                    return exc.orig.sqlstate

        with ThreadPoolExecutor(max_workers=2) as executor:
            self.assertEqual(sorted(executor.map(insert, ["present", "absent"])), ["23505", "ok"])
        with Session(self.engine) as db:
            count = db.scalar(select(func.count()).select_from(Attendance))
        self.assertEqual(count, 1)


if __name__ == "__main__":
    import unittest
    unittest.main()
