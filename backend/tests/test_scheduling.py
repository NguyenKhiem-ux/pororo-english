import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, time
from threading import Barrier

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from test_courses import CourseTestCase
from app.main import app
from app.models.english_class import EnglishClass
from app.models.course import Course
from app.models.class_session import ClassSession
from app.models.enrollment import Enrollment
from app.models.registration_request import RegistrationRequest
from app.models.teacher_assignment import TeacherAssignment
from app.services.session_lifecycle import LOCAL_TIMEZONE


class SchedulingTests(CourseTestCase):
    def setUp(self):
        super().setUp()
        clock = self.scheduling_clock(datetime(2026, 11, 1, 12, tzinfo=LOCAL_TIMEZONE))
        clock.start()
        self.addCleanup(clock.stop)
        self.course = self.create(total_sessions=3)
        self.consultant = self.add_user("consultant", "active")
        self.headers_consultant = self.auth(self.consultant)
        self.teacher = self.add_user("teacher", "active")
        self.class_a = self.new_class("TA01")
        self.class_b = self.new_class("TA02")
        self.room_a = self.new_room("P101", 20)
        self.room_b = self.new_room("P102", 20)
        self.assign(self.class_a)
        self.assign(self.class_b)

    def new_class(self, name, max_students=20, course=None):
        return self.class_fixture(course or self.course, max_students=max_students)

    def new_room(self, name, capacity, status="active"):
        response = self.client.post("/admin/rooms", headers=self.headers, json={
            "name": name, "capacity": capacity, "status": status,
        })
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()

    def assign(self, item):
        # Older data can share one teacher across classes; session slots must still stay protected.
        with Session(self.engine) as db:
            db.add(TeacherAssignment(
                teacher_id=self.teacher.id, class_id=uuid.UUID(item["id"]), status="active",
                study_pattern=item["study_pattern"], shift_code=item["shift_code"],
            ))
            db.commit()
        # This fixture deliberately retains overlapping historical teacher assignments.
        with Session(self.engine) as db:
            saved = db.get(EnglishClass, uuid.UUID(item["id"]))
            saved.status, saved.start_date, saved.end_date = "ongoing", date(2026, 11, 2), date(2027, 2, 2)
            saved.total_sessions_snapshot = saved.course.total_sessions
            db.commit()

    def slot(self, item=None, room=None, day="2026-11-18", shift="evening_1"):
        return {"class_id": (item or self.class_a)["id"], "room_id": (room or self.room_a)["id"],
                "session_date": day, "shift_code": shift}

    def save(self, slots, headers=None, week="2026-11-16"):
        return self.client.post("/scheduling/week", headers=headers or self.headers_consultant,
                                json={"week_start": week, "items": slots})

    def test_weekly_flexible_sessions_and_legacy_visibility(self):
        slots = [self.slot(), self.slot(room=self.room_b, day="2026-11-20")]
        saved = self.save(slots)
        self.assertEqual(saved.status_code, 201, saved.text)
        self.assertEqual(saved.json()["created"], 2)
        self.assertTrue(all(row["room_allocation_id"] is None for row in saved.json()["items"]))
        listed = self.client.get("/scheduling/week", headers=self.headers_consultant,
                                 params={"week_start": "2026-11-16"}).json()
        self.assertEqual(listed["total"], 2)
        self.assertEqual({row["room_name"] for row in listed["items"]}, {"P101", "P102"})
        self.assertEqual(self.save(slots).status_code, 409)
        summary = self.client.get("/scheduling/classes", headers=self.headers_consultant).json()["items"]
        first = next(row for row in summary if row["id"] == self.class_a["id"])
        self.assertEqual((first["total_sessions"], first["scheduled"], first["snapshot_set"]), (3, 2, True))
        self.assertEqual(self.client.get("/class-sessions", headers=self.headers).json()["total"], 2)

    def test_conflicts_rollback_and_quota(self):
        self.assertEqual(self.save([self.slot(), self.slot(day="2026-11-20", room={"id": str(uuid.uuid4())})]).status_code, 409)
        self.assertEqual(self.client.get("/scheduling/week", headers=self.headers, params={"week_start": "2026-11-16"}).json()["total"], 0)
        self.assertEqual(self.save([self.slot(), self.slot(shift="evening_1", room=self.room_b)]).status_code, 409)
        self.assertEqual(self.save([self.slot(), self.slot(item=self.class_b, room=self.room_b)]).status_code, 409)
        self.assertEqual(self.save([self.slot(), self.slot(item=self.class_b)]).status_code, 409)
        inactive = self.new_room("Inactive", 20, "inactive")
        small = self.new_room("Small", 10)
        self.assertEqual(self.save([self.slot(room=inactive)]).status_code, 409)
        self.assertEqual(self.save([self.slot(room=small)]).status_code, 409)
        limited = self.new_class("Limited", course=self.create(name="Limited course", total_sessions=2))
        self.assign(limited)
        over_target = self.save([self.slot(item=limited, room=self.room_b, day=day) for day in ("2026-11-16", "2026-11-18", "2026-11-20")])
        self.assertEqual(over_target.status_code, 409)
        self.assertIn("chỉ còn 2 buổi", over_target.json()["detail"])
        self.assertEqual(self.save([self.slot()]).status_code, 201)
        self.assertEqual(self.save([self.slot(item=limited, room=self.room_b, day="2026-11-16")]).status_code, 201)
        over_remaining = self.save([self.slot(item=limited, room=self.room_b, day=day) for day in ("2026-11-18", "2026-11-20")])
        self.assertEqual(over_remaining.status_code, 409)
        self.assertIn("chỉ còn 1 buổi", over_remaining.json()["detail"])

    def test_assignment_class_state_missing_quota_validation_and_rbac(self):
        unassigned = self.new_class("No teacher")
        self.assertEqual(self.save([self.slot(item=unassigned)]).status_code, 409)
        with Session(self.engine) as db:
            item = db.scalar(select(EnglishClass).where(EnglishClass.id == uuid.UUID(self.class_a["id"])))
            item.status = "completed"
            db.commit()
        self.assertEqual(self.save([self.slot()]).status_code, 409)
        self.assertEqual(self.save([self.slot(day="2026-11-23")]).status_code, 422)
        self.assertEqual(self.save([self.slot()], headers=self.headers).status_code, 409)
        self.assertEqual(self.save([self.slot()], headers=self.auth(self.teacher)).status_code, 403)
        self.assertEqual(self.client.get("/scheduling/rooms", headers=self.headers_consultant).status_code, 200)
        self.assertEqual(self.client.get("/scheduling/classes", headers=self.auth(self.teacher)).status_code, 403)
        self.assertEqual(self.client.get("/scheduling/week", headers=self.auth(self.teacher), params={"week_start": "2026-11-16"}).status_code, 200)

    def test_snapshot_cancelled_slot_and_course_without_target(self):
        first = self.save([self.slot()])
        self.assertEqual(first.status_code, 201, first.text)
        with Session(self.engine) as db:
            db.get(Course, uuid.UUID(self.course["id"])).total_sessions = 1
            db.commit()
        summary = self.client.get("/scheduling/classes", headers=self.headers_consultant).json()["items"]
        self.assertEqual(next(row for row in summary if row["id"] == self.class_a["id"])["total_sessions"], 3)
        session = first.json()["items"][0]
        cancelled = self.client.patch(f"/admin/class-sessions/{session['id']}/status", headers=self.headers,
                                      json={"status":"cancelled","reason":"Fixture lesson not held","confirm_not_held":True})
        self.assertEqual(cancelled.status_code, 200, cancelled.text)
        self.assertEqual(self.save([self.slot()]).status_code, 201)
        legacy_course = self.create(name="Legacy without target", total_sessions=3)
        # Preserve old null-target data without asking the current course API to create it.
        with Session(self.engine) as db:
            db.get(Course, uuid.UUID(legacy_course["id"])).total_sessions = None
            db.commit()
        untargeted = self.new_class("Legacy no target", course=legacy_course)
        self.assign(untargeted)
        rejected = self.save([self.slot(item=untargeted, day="2026-11-23")], week="2026-11-23")
        self.assertEqual(rejected.status_code, 409, rejected.text)
        with Session(self.engine) as db:
            self.assertIsNone(db.get(EnglishClass, uuid.UUID(untargeted["id"])).total_sessions_snapshot)
            self.assertEqual(len(db.scalars(select(ClassSession).where(ClassSession.class_id==uuid.UUID(untargeted["id"]))).unique().all()), 0)

    def test_existing_slot_conflict_and_room_changes(self):
        self.assertEqual(self.save([self.slot()]).status_code, 201)
        for slot in [self.slot(room=self.room_b), self.slot(item=self.class_b, room=self.room_b), self.slot(item=self.class_b)]:
            response = self.save([slot])
            self.assertEqual(response.status_code, 409)
            self.assertIn("Buổi 1", response.json()["detail"])
        availability = self.client.get("/scheduling/availability", headers=self.headers_consultant, params=self.slot()).json()
        self.assertFalse(availability["available"])
        for changes in ({"capacity": 10}, {"status": "inactive"}):
            response = self.client.put(f"/admin/rooms/{self.room_a['id']}", headers=self.headers, json={
                "name": self.room_a["name"], "capacity": 20, "status": "active", **changes,
            })
            self.assertEqual(response.status_code, 409)
        self.assertEqual(self.client.delete(f"/admin/rooms/{self.room_a['id']}", headers=self.headers).status_code, 409)

    def test_legacy_fixed_session_is_visible_and_blocks_new_booking(self):
        allocation = self.historical_allocation(self.class_a, self.room_a)
        with Session(self.engine, expire_on_commit=False) as db:
            assignment = db.scalar(select(TeacherAssignment).where(TeacherAssignment.class_id==uuid.UUID(self.class_a["id"]),TeacherAssignment.status=="active"))
            legacy = ClassSession(class_id=uuid.UUID(self.class_a["id"]),teacher_assignment_id=assignment.id, teacher_id=assignment.teacher_id,
                                  room_allocation_id=uuid.UUID(allocation["id"]), room_id=uuid.UUID(self.room_a["id"]), session_date=date(2026,11,18),
                                  shift_code="evening_1",start_time=time(18),end_time=time(19,45),status="scheduled")
            db.add(legacy);db.commit();legacy_id=str(legacy.id)
        listed = self.client.get("/scheduling/week", headers=self.headers_consultant,params={"week_start":"2026-11-16"}).json()
        self.assertEqual(listed["total"],1)
        self.assertEqual(listed["items"][0]["id"],legacy_id)
        self.assertEqual(listed["items"][0]["room_allocation_id"],allocation["id"])
        self.assertEqual(self.save([self.slot(item=self.class_b, day="2026-11-18",room=self.room_a)]).status_code,409)

    def test_week_validation_and_visibility(self):
        self.assertEqual(self.save([self.slot(day="2026-11-20")]).status_code, 201)
        for bad in [self.slot(day="2026-11-23"), self.slot(shift="morning"), self.slot(room={"id": "bad"})]:
            self.assertEqual(self.save([bad]).status_code, 422)
        self.assertEqual(self.client.get("/scheduling/week", headers=self.headers, params={"week_start": "2026-11-17"}).status_code, 422)
        self.assertEqual(self.client.get("/scheduling/week", params={"week_start": "2026-11-16"}).status_code, 401)
        self.assertEqual(self.client.get("/scheduling/week", headers=self.headers, params={"week_start": "2026-11-16"}).json()["total"], 1)
        self.assertEqual(self.client.get("/scheduling/week", headers=self.auth(self.teacher), params={"week_start": "2026-11-16"}).json()["total"], 1)
        other_teacher = self.add_user("teacher", "active")
        self.assertEqual(self.client.get("/scheduling/week", headers=self.auth(other_teacher), params={"week_start": "2026-11-16"}).json()["total"], 0)
        student = self.add_user("student", "active")
        other_student = self.add_user("student", "active")
        with Session(self.engine) as db:
            request = RegistrationRequest(student_id=student.id, requested_class_id=uuid.UUID(self.class_a["id"]), status="approved")
            db.add(request)
            db.flush()
            db.add(Enrollment(request_id=request.id, student_id=student.id, class_id=uuid.UUID(self.class_a["id"]), status="active"))
            db.commit()
        self.assertEqual(self.client.get("/scheduling/week", headers=self.auth(student), params={"week_start": "2026-11-16"}).json()["total"], 1)
        self.assertEqual(self.client.get("/scheduling/week", headers=self.auth(other_student), params={"week_start": "2026-11-16"}).json()["total"], 0)
        self.assertEqual(self.save([self.slot(day="2026-11-19")], headers=self.auth(student)).status_code, 403)
        self.assertEqual(self.save([self.slot(day="2026-11-19")], headers=self.auth(self.teacher)).status_code, 403)
        self.assertEqual(self.client.get("/scheduling/availability", headers=self.auth(student), params=self.slot(day="2026-11-19")).status_code, 403)

    def test_concurrent_slot_booking_postgres(self):
        if not self.postgres:
            self.skipTest("PostgreSQL required")
        other_teacher = self.add_user("teacher", "active")
        for same_teacher, shared_room in ((True, False), (False, True), (False, False)):
            with Session(self.engine) as db:
                from app.models.class_session import ClassSession
                db.query(ClassSession).delete()
                assignment = db.scalar(select(TeacherAssignment).where(TeacherAssignment.class_id == uuid.UUID(self.class_b["id"])))
                assignment.teacher_id = self.teacher.id if same_teacher else other_teacher.id
                db.commit()
            barrier = Barrier(2)
            def book(item, room):
                with TestClient(app) as client:
                    barrier.wait(timeout=10)
                    return client.post("/scheduling/week", headers=self.headers_consultant, json={
                        "week_start": "2026-11-16", "items": [self.slot(item=item, room=room)],
                    }).status_code
            rooms = (self.room_a, self.room_a if shared_room else self.room_b)
            with ThreadPoolExecutor(max_workers=2) as pool:
                result = list(pool.map(lambda pair: book(*pair), zip((self.class_a, self.class_b), rooms)))
            self.assertEqual(sorted(result), [201, 409] if same_teacher or shared_room else [201, 201])
