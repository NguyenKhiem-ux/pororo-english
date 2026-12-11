import os
import unittest
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone
from threading import Barrier
from unittest.mock import patch

from alembic.migration import MigrationContext
from alembic.operations import Operations
from fastapi.testclient import TestClient
from sqlalchemy import delete, inspect, select, text
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

from test_courses import CourseTestCase, load_migration
from app.main import app
from app.models.course import Course
from app.models.english_class import ClassCodeCounter, EnglishClass


class Phase2ClassTests(CourseTestCase):
    def setUp(self):
        super().setUp()
        self.course = self.create(code="TOEIC", default_min_students=5, default_max_students=20)
        self.body = {"course_id": self.course["id"], "study_pattern": "246", "shift_code": "evening_1"}

    def post_class(self, *, headers=None, **changes):
        return self.client.post("/staff/classes", headers=headers or self.headers, json={**self.body, **changes})

    def created(self, **changes):
        response = self.post_class(**changes)
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()

    def update_class(self, item, **changes):
        fields = ("name", "course_id", "min_students", "max_students", "study_pattern", "shift_code", "start_date", "end_date", "status")
        return self.client.put(f"/admin/classes/{item['id']}", headers=self.headers,
                               json={**{key: item[key] for key in fields}, **changes})

    def test_admin_and_consultant_create_zero_student_pending_classes(self):
        admin = self.client.post("/admin/classes", headers=self.headers, json=self.body)
        self.assertEqual(admin.status_code, 201, admin.text)
        consultant = self.created(headers=self.role_headers("consultant", "active"))
        for item in (admin.json(), consultant):
            self.assertEqual((item["status"], item["min_students"], item["max_students"]), ("pending", 5, 20))
            uuid.UUID(item["id"])
        listing = self.client.get("/admin/classes", headers=self.headers).json()["items"]
        self.assertEqual([item["active_students"] for item in listing], [0, 0])

    def test_code_uses_vietnam_creation_month_and_independent_group_sequences(self):
        with patch("app.api.classes.current_time", return_value=datetime(2026, 12, 31, 17, 30, tzinfo=timezone.utc)):
            first = self.created()
            self.assertEqual(first["name"], "TOEIC-246-C1-01/27-01")
            self.assertEqual(self.created()["name"], "TOEIC-246-C1-01/27-02")
            self.assertEqual(self.created(study_pattern="357", shift_code="evening_2")["name"], "TOEIC-357-C2-01/27-01")
            other = self.create(code="IELTS")
            self.assertEqual(self.created(course_id=other["id"])["name"], "IELTS-246-C1-01/27-01")
        with patch("app.api.classes.current_time", return_value=datetime(2027, 2, 1, tzinfo=timezone.utc)):
            self.assertEqual(self.created()["name"], "TOEIC-246-C1-02/27-01")

    def test_deleted_class_does_not_reuse_sequence(self):
        first = self.created()
        self.assertEqual(self.client.post(f"/admin/classes/{first['id']}/cancel", headers=self.headers, json={"reason": "Class closure"}).status_code, 200)
        self.assertTrue(self.created()["name"].endswith("-02"))

    def test_maximum_course_code_and_sequence_over_two_digits(self):
        course = self.create(code="A" * 50)
        self.created(course_id=course["id"])
        with Session(self.engine) as db:
            counter = db.scalar(select(ClassCodeCounter).where(ClassCodeCounter.course_id == uuid.UUID(course["id"])))
            counter.last_value = 99
            db.commit()
        item = self.created(course_id=course["id"])
        self.assertTrue(item["name"].endswith("-100"))
        self.assertLessEqual(len(item["name"]), 150)

    @unittest.skipUnless(os.getenv("STAFF_TEST_POSTGRES") == "1", "Real PostgreSQL row locks")
    def test_concurrent_admin_and_consultant_get_unique_consecutive_codes(self):
        consultant = self.role_headers("consultant", "active")
        barrier = Barrier(4)
        def create(index):
            with TestClient(app) as client:
                barrier.wait(timeout=10)
                result = client.post("/staff/classes", headers=self.headers if index % 2 else consultant, json=self.body)
                return result.status_code, result.json()
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(create, range(4)))
        self.assertEqual([status for status, _ in results], [201] * 4, results)
        self.assertEqual(sorted(row["name"].rsplit("-", 1)[-1] for _, row in results), ["01", "02", "03", "04"])

    def test_client_cannot_supply_name_capacity_or_nonpending_status(self):
        for changes in ({"name": "Manual"}, {"min_students": 1}, {"max_students": 100}, {"status": "ongoing"}):
            for headers in (self.headers, self.role_headers("consultant", "active")):
                with self.subTest(changes=changes):
                    self.assertEqual(self.post_class(headers=headers, **changes).status_code, 422)

    def test_teacher_and_student_cannot_create_or_read_creation_options(self):
        for role in ("teacher", "student"):
            headers = self.role_headers(role, "active")
            self.assertEqual(self.post_class(headers=headers).status_code, 403)
            self.assertEqual(self.client.post("/admin/classes", headers=headers, json=self.body).status_code, 403)
            self.assertEqual(self.client.get("/staff/classes/course-options", headers=headers).status_code, 403)

    def test_consultant_only_receives_creation_permissions(self):
        headers = self.role_headers("consultant", "active")
        item = self.created(headers=headers)
        for method, path, body in (
            ("PUT", f"/admin/classes/{item['id']}", item),
            ("DELETE", f"/admin/classes/{item['id']}", None),
            ("POST", "/admin/teacher-assignments", {}),
            ("PUT", f"/admin/courses/{self.course['id']}", self.data),
        ):
            with self.subTest(method=method, path=path):
                self.assertEqual(self.client.request(method, path, headers=headers, json=body).status_code, 403)
        options = self.client.get("/staff/classes/course-options", headers=headers).json()
        self.assertEqual(options["total"], 1)
        self.assertEqual(set(options["items"][0]), {"id", "name", "code", "default_min_students", "default_max_students", "status"})
        self.assertEqual(self.client.get("/admin/courses", headers=headers).status_code, 403)

    def test_inactive_deleted_and_unconfigured_courses_cannot_create_classes(self):
        for field, value in (("status", "inactive"), ("deleted_at", datetime.now(timezone.utc)), ("code", None),
                             ("default_min_students", None)):
            with self.subTest(field=field), Session(self.engine) as db:
                course = db.get(Course, uuid.UUID(self.course["id"]))
                old = getattr(course, field)
                setattr(course, field, value)
                if field == "default_min_students": course.default_max_students = None
                db.commit()
                response = self.post_class()
                self.assertEqual(response.status_code, 409, response.text)
                if field in {"code", "default_min_students"}: self.assertIn("Admin", response.json()["detail"])
                setattr(course, field, old)
                if field == "default_min_students": course.default_max_students = 20
                db.commit()

    def test_pending_fixed_identity_fields_are_immutable(self):
        item = self.created()
        other = self.create(code="OTHER")
        for changes in ({"name": "Renamed"}, {"course_id": other["id"]}, {"study_pattern": "357"}, {"shift_code": "evening_2"}):
            with self.subTest(changes=changes):
                self.assertEqual(self.update_class(item, **changes).status_code, 409)
        self.assertEqual(self.client.get(f"/admin/classes/{item['id']}", headers=self.headers).json(), item)

    def test_admin_adjusts_capacity_and_course_updates_do_not_change_existing_class(self):
        item = self.created()
        response = self.update_class(item, min_students=3, max_students=25)
        self.assertEqual(response.status_code, 200, response.text)
        adjusted = response.json()
        self.assertEqual(self.update_class(adjusted, min_students=0).status_code, 422)
        self.assertEqual(self.update_class(adjusted, min_students=26).status_code, 422)
        response = self.client.put(f"/admin/courses/{self.course['id']}", headers=self.headers,
                                  json={**self.data, "code": "NEWCODE", "default_min_students": 10, "default_max_students": 30})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(self.client.get(f"/admin/classes/{item['id']}", headers=self.headers).json(), adjusted)
        new = self.created()
        self.assertTrue(new["name"].startswith("NEWCODE-"))
        self.assertTrue(new["name"].endswith("-02"))
        self.assertEqual((new["min_students"], new["max_students"]), (10, 30))

    def test_zero_enrollment_cannot_start_and_opening_preserves_code(self):
        with patch("app.api.classes.current_time", return_value=datetime(2026, 11, 30, tzinfo=timezone.utc)):
            item = self.created()
        self.assertEqual(self.update_class(item, status="ongoing").status_code, 409)
        self.prepare_start(item)
        response = self.update_class(item, status="ongoing")
        self.assertEqual(response.status_code, 200, response.text)
        opened = response.json()
        self.assertEqual(opened["name"], item["name"])
        self.assertGreater(date.fromisoformat(opened["start_date"]), datetime.now(timezone.utc).date())
        self.assertEqual(self.update_class(opened, name="Changed").status_code, 409)

    def test_failed_commit_rolls_back_class_and_reserved_sequence(self):
        for failure, expected in ((IntegrityError("private sql", {}, Exception("private details")), 409),
                                  (OperationalError("private sql", {}, Exception("private details")), 503)):
            with patch.object(Session, "commit", side_effect=failure):
                response = self.post_class()
            self.assertEqual(response.status_code, expected, response.text)
            self.assertNotIn("private", response.text)
            with Session(self.engine) as db:
                self.assertIsNone(db.scalar(select(ClassCodeCounter)))
                self.assertIsNone(db.scalar(select(EnglishClass)))
        self.assertTrue(self.created()["name"].endswith("-01"))

    def test_active_enrollment_floor_still_applies_to_admin_capacity(self):
        item = self.created()
        self.enroll_students(item, 3)
        self.assertEqual(self.update_class(item, min_students=1, max_students=2).status_code, 409)

    def test_legacy_name_is_readable_searchable_and_collision_is_preserved(self):
        with Session(self.engine) as db:
            legacy = EnglishClass(name="Legacy A1", course_id=uuid.UUID(self.course["id"]), min_students=2,
                                  max_students=10, study_pattern="246", shift_code="evening_1")
            db.add(legacy); db.commit()
        rows = self.client.get("/admin/classes", headers=self.headers, params={"q": "Legacy A1"}).json()["items"]
        self.assertEqual(rows[0]["name"], "Legacy A1")
        self.assertEqual(self.update_class(rows[0], name="Rename legacy").status_code, 409)
        with patch("app.api.classes.current_time", return_value=datetime(2026, 12, 15, tzinfo=timezone.utc)):
            with Session(self.engine) as db:
                db.add(EnglishClass(name="TOEIC-246-C1-12/26-01", course_id=uuid.UUID(self.course["id"]),
                       min_students=2, max_students=10, study_pattern="246", shift_code="evening_1")); db.commit()
            self.assertEqual(self.created()["name"], "TOEIC-246-C1-12/26-02")

    def test_dates_and_schedule_validation_remain(self):
        for changes in ({"study_pattern": "123"}, {"shift_code": "morning"}, {"start_date": "2027-01-01"},
                        {"start_date": "2027-02-01", "end_date": "2027-01-01"}):
            self.assertEqual(self.post_class(**changes).status_code, 422)
        item = self.created(start_date="2027-01-01", end_date="2027-02-01")
        self.assertEqual(item["start_date"], "2027-01-01")

    @unittest.skipUnless(os.getenv("STAFF_TEST_POSTGRES") == "1", "PostgreSQL migration")
    def test_migration_preserves_legacy_rejects_duplicates_and_guards_counter_downgrade(self):
        migration = load_migration("a91d6e3f720b_class_codes.py")
        with self.engine.begin() as c:
            c.execute(EnglishClass.__table__.insert().values(id=uuid.uuid4(), name="Legacy migration", course_id=uuid.UUID(self.course["id"]),
                      min_students=2, max_students=10, study_pattern="246", shift_code="evening_1"))
            before = dict(c.execute(select(EnglishClass.__table__)).mappings().one())
            with Operations.context(MigrationContext.configure(c)):
                migration.downgrade()
                duplicate = uuid.uuid4()
                c.execute(EnglishClass.__table__.insert().values(**{**before, "id": duplicate}))
                with self.assertRaisesRegex(RuntimeError, "duplicate legacy names"):
                    migration.upgrade()
                self.assertEqual(c.execute(text('SELECT count(*) FROM english_classes')).scalar_one(), 2)
                c.execute(delete(EnglishClass).where(EnglishClass.id == duplicate))
                migration.upgrade()
            self.assertEqual(dict(c.execute(select(EnglishClass.__table__)).mappings().one()), before)
            self.assertIn("class_code_counters", inspect(c).get_table_names())
        item = self.created()
        with Session(self.engine) as db:
            db.add(EnglishClass(name=item["name"], course_id=uuid.UUID(self.course["id"]), min_students=2,
                               max_students=10, study_pattern="246", shift_code="evening_1"))
            with self.assertRaises(IntegrityError): db.commit()
        with self.engine.begin() as c, Operations.context(MigrationContext.configure(c)):
            with self.assertRaisesRegex(RuntimeError, "reserved class code"):
                migration.downgrade()
