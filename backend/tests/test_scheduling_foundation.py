import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from threading import Barrier
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from test_courses import CourseTestCase

from app.api import class_sessions as class_sessions_api
from app.api import scheduling as scheduling_api
from app.core.transactions import database_write
from app.database import SessionLocal
from app.main import app
from app.models.class_session import ClassSession
from app.models.english_class import EnglishClass
from app.models.room import Room
from app.models.teacher_assignment import TeacherAssignment
from app.models.user import User
from app.services import scheduling_rules
from app.services.scheduling_rules import SLOT_CONFLICT_MESSAGES, schedule_write


MONDAY = date(2030, 1, 7)
WEDNESDAY = date(2030, 1, 9)
FRIDAY = date(2030, 1, 11)
BUSY_DETAIL = "Cơ sở dữ liệu đang bận, vui lòng thử lại"


class DriverError(Exception):
    def __init__(self, sqlstate=None, constraint=None):
        super().__init__("private database text")
        self.sqlstate = sqlstate
        self.diag = SimpleNamespace(constraint_name=constraint)


class SchedulingFoundationBase(CourseTestCase):
    def setUp(self):
        super().setUp()
        self.consultant_headers = self.auth(self.add_user("consultant", "active"))

    def new_class(self, name, total_sessions=12, **changes):
        course = self.create(name=f"Course {name}", total_sessions=total_sessions)
        item = self.class_fixture(course, study_pattern=changes.get("study_pattern", "246"), shift_code=changes.get("shift_code", "evening_1"))
        teacher, _ = self.assign_teacher(item)
        item = self.start_class_fixture(item, MONDAY)
        return item, teacher

    def new_room(self, name, capacity=30):
        response = self.client.post("/admin/rooms", headers=self.headers, json={"name": name, "capacity": capacity})
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()

    def allocated_class(self, name, total_sessions=12, room=None):
        item, teacher = self.new_class(name, total_sessions, start_date="2030-01-07", end_date="2030-01-18")
        room = room or self.new_room(f"Room {name}")
        self.batch_rooms = {**getattr(self, "batch_rooms", {}), item["id"]: room}
        return item, teacher, room

    def week_body(self, *slots):
        week_start = slots[0][2] - timedelta(days=slots[0][2].weekday())
        return {"week_start": week_start.isoformat(), "items": [{
            "class_id": item["id"], "room_id": room["id"],
            "session_date": day.isoformat(), "shift_code": "evening_1",
        } for item, room, day in slots]}

    def book(self, item, room, day, client=None):
        return (client or self.client).post("/scheduling/week", headers=self.consultant_headers,
                                            json=self.week_body((item, room, day)))

    def booked(self, item, room, day):
        response = self.book(item, room, day)
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()["items"][0]

    def cancelled(self, item, room, day):
        session = self.booked(item, room, day)
        response = self.client.post(f"/class-sessions/{session['id']}/cancel", headers=self.consultant_headers,
                                    json={"reason": "Giáo viên báo nghỉ"})
        self.assertEqual(response.status_code, 200, response.text)
        return session

    def makeup(self, session, room, day, client=None):
        return (client or self.client).post(
            f"/scheduling/sessions/{session['id']}/makeup", headers=self.consultant_headers,
            json={"session_date": day.isoformat(), "shift_code": "evening_1", "room_id": room["id"]},
        )

    def generate(self, item, client=None):
        return (client or self.client).post("/scheduling/week", headers=self.consultant_headers,
                                           json=self.week_body(*[(item, self.batch_rooms[item["id"]], day) for day in (MONDAY, WEDNESDAY, FRIDAY)]))

    def live_sessions(self, item=None):
        conditions = [ClassSession.status != "cancelled"]
        if item is not None:
            conditions.append(ClassSession.class_id == uuid.UUID(item["id"]))
        with Session(self.engine) as db:
            return db.scalar(select(func.count()).select_from(ClassSession).where(*conditions))


class GenerateTargetTests(SchedulingFoundationBase):
    def test_generate_rejects_batch_over_target_without_creating_sessions(self):
        item, _, _ = self.allocated_class("Over target", total_sessions=2)
        response = self.generate(item)
        self.assertEqual(response.status_code, 409, response.text)
        self.assertIn("2", response.json()["detail"])
        self.assertEqual(self.live_sessions(item), 0)
        with Session(self.engine) as db:
            self.assertIsNone(db.get(EnglishClass, uuid.UUID(item["id"])).total_sessions_snapshot)

    def test_generate_accepts_exact_target_and_rejects_one_over(self):
        exact, _, _ = self.allocated_class("Exact target", total_sessions=3)
        response = self.generate(exact)
        self.assertEqual((response.status_code, len(response.json()["items"])), (201, 3), response.text)
        self.assertEqual(self.generate(exact).status_code, 409)  # D-14: nothing left to create.
        one_over, _, _ = self.allocated_class("One over", total_sessions=2)
        self.assertEqual(self.generate(one_over).status_code, 409)
        self.assertEqual(self.live_sessions(one_over), 0)

    def test_generate_counts_sessions_already_scheduled(self):
        item, _, room = self.allocated_class("Existing session", total_sessions=3)
        first = self.book(item, room, MONDAY)
        self.assertEqual(first.status_code, 201, first.text)
        self.assertEqual(self.generate(item).status_code, 409)
        self.assertEqual(self.live_sessions(item), 1)

    def test_generate_is_atomic_when_one_date_conflicts(self):
        item, _, room = self.allocated_class("Atomic batch")
        other, _ = self.new_class("Room owner")
        self.booked(other, room, FRIDAY)
        self.assertEqual(self.generate(item).status_code, 409)
        self.assertEqual(self.live_sessions(item), 0)


class FreshLockTests(SchedulingFoundationBase):
    def change_before_lock(self, module, name, model, **values):
        real_lock = getattr(scheduling_rules, name)

        def racing_lock(db, row_id):
            with Session(self.engine) as other:
                other.execute(update(model).where(model.id == row_id).values(**values))
                other.commit()
            return real_lock(db, row_id)

        return patch.object(module, name, racing_lock)

    def test_lock_room_replaces_values_loaded_earlier(self):
        room = self.new_room("Loaded room")
        room_id = uuid.UUID(room["id"])
        with SessionLocal(bind=self.engine) as reader:
            loaded = reader.get(Room, room_id)
            self.assertEqual(loaded.capacity, 30)
            with Session(self.engine) as writer:
                writer.execute(update(Room).where(Room.id == room_id).values(capacity=12, status="inactive"))
                writer.commit()
            locked = scheduling_rules.lock_room(reader, room_id)
            self.assertIs(locked, loaded)
            self.assertEqual((locked.capacity, locked.status), (12, "inactive"))

    def test_lock_teacher_replaces_values_loaded_earlier(self):
        teacher = self.add_user("teacher", "active")
        with SessionLocal(bind=self.engine) as reader:
            loaded = reader.get(User, teacher.id)
            with Session(self.engine) as writer:
                writer.execute(update(User).where(User.id == teacher.id).values(status="inactive"))
                writer.commit()
            self.assertEqual(scheduling_rules.lock_teacher(reader, teacher.id).status, "inactive")
            self.assertEqual(loaded.status, "inactive")

    def test_weekly_schedule_uses_room_values_at_lock_time(self):
        item, _ = self.new_class("Weekly fresh")
        for name, values in (("Weekly small", {"capacity": 5}), ("Weekly inactive", {"status": "inactive"})):
            room = self.new_room(name)
            with self.subTest(values=values), self.change_before_lock(scheduling_api, "lock_room", Room, **values):
                self.assertEqual(self.book(item, room, MONDAY).status_code, 409)
        self.assertEqual(self.live_sessions(item), 0)

    def test_makeup_uses_room_values_at_lock_time(self):
        for index, values in enumerate(({"capacity": 5}, {"status": "inactive"})):
            item, _ = self.new_class(f"Makeup fresh {index}")
            room = self.new_room(f"Makeup room {index}")
            session = self.cancelled(item, room, MONDAY)
            with self.subTest(values=values), self.change_before_lock(scheduling_api, "lock_room", Room, **values):
                self.assertEqual(self.makeup(session, room, WEDNESDAY).status_code, 409)
            self.assertEqual(self.live_sessions(item), 0)

    def test_legacy_create_uses_room_values_at_lock_time(self):
        for index, values in enumerate(({"capacity": 5}, {"status": "inactive"})):
            item, _, room = self.allocated_class(f"Legacy fresh {index}")
            with self.subTest(values=values), self.change_before_lock(scheduling_api, "lock_room", Room, **values):
                response = self.book(item, room, MONDAY)
                self.assertEqual(response.status_code, 409, response.text)
            self.assertEqual(self.live_sessions(item), 0)

    def test_legacy_create_uses_teacher_values_at_lock_time(self):
        item, _, room = self.allocated_class("Legacy teacher")
        with self.change_before_lock(scheduling_api, "lock_teacher", User, status="inactive"):
            response = self.book(item, room, MONDAY)
        self.assertEqual(response.status_code, 409, response.text)
        self.assertEqual(self.live_sessions(item), 0)


class ScheduleWriteUnitTests(SchedulingFoundationBase):
    def conflict_detail(self, orig, messages=SLOT_CONFLICT_MESSAGES):
        db = MagicMock()
        with self.assertRaises(HTTPException) as caught, database_write(db, "Thông báo chung", messages):
            raise IntegrityError("private statement", {}, orig)
        db.rollback.assert_called_once()
        self.assertEqual(caught.exception.status_code, 409)
        return caught.exception.detail

    def test_known_unique_constraints_get_specific_messages(self):
        for constraint, message in SLOT_CONFLICT_MESSAGES.items():
            with self.subTest(constraint=constraint):
                self.assertEqual(self.conflict_detail(DriverError("23505", constraint)), message)

    def test_other_integrity_errors_keep_the_safe_fallback(self):
        known = next(iter(SLOT_CONFLICT_MESSAGES))
        for orig in (DriverError("23505", "uq_other_index"), DriverError("23503", known),
                     DriverError("23505", None), Exception("private database text")):
            with self.subTest(orig=repr(orig)):
                self.assertEqual(self.conflict_detail(orig), "Thông báo chung")
        self.assertEqual(self.conflict_detail(DriverError("23505", known), None), "Thông báo chung")

    def test_lock_timeout_is_only_sent_to_postgresql(self):
        postgres, sqlite = MagicMock(), MagicMock()
        postgres.get_bind.return_value.dialect.name = "postgresql"
        sqlite.get_bind.return_value.dialect.name = "sqlite"
        scheduling_rules.apply_schedule_lock_timeout(postgres)
        scheduling_rules.apply_schedule_lock_timeout(sqlite)
        self.assertEqual(str(postgres.execute.call_args.args[0]), "SET LOCAL lock_timeout = '5s'")
        sqlite.execute.assert_not_called()

    def test_current_time_uses_business_timezone(self):
        now = scheduling_rules.current_time()
        self.assertEqual(now.tzinfo, ZoneInfo("Asia/Ho_Chi_Minh"))
        self.assertEqual(now.utcoffset(), timedelta(hours=7))


class SchedulingFoundationPostgresTests(SchedulingFoundationBase):
    def setUp(self):
        if not self.postgres:
            self.skipTest("PostgreSQL required")
        super().setUp()

    def parallel(self, *calls):
        barrier = Barrier(len(calls))

        def run(call):
            with TestClient(app) as client:
                barrier.wait(timeout=10)
                return call(client)

        with ThreadPoolExecutor(max_workers=len(calls)) as pool:
            return list(pool.map(run, calls))

    def wait_for_lock_waiter(self):
        deadline = time.monotonic() + 4
        with self.engine.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:
            while time.monotonic() < deadline:
                waiting = connection.execute(text(
                    "SELECT count(*) FROM pg_stat_activity "
                    "WHERE datname = current_database() AND wait_event_type = 'Lock'"
                )).scalar_one()
                if waiting:
                    return
                time.sleep(0.02)
        self.fail("The request never waited for the row lock")

    def test_slot_conflicts_from_database_get_specific_messages_postgres(self):
        first, first_teacher = self.new_class("Slot owner")
        second, _ = self.new_class("Slot rival")
        same_teacher, _ = self.new_class("Same teacher")
        with Session(self.engine) as db:
            db.execute(update(TeacherAssignment).where(TeacherAssignment.class_id == uuid.UUID(same_teacher["id"]))
                       .values(teacher_id=first_teacher.id))
            db.commit()
        room_one, room_two = self.new_room("Slot one"), self.new_room("Slot two")
        self.booked(first, room_one, MONDAY)
        cases = (
            ("uq_class_sessions_live_room_slot", second, room_one),
            ("uq_class_sessions_live_teacher_slot", same_teacher, room_two),
            ("uq_class_sessions_live_class_slot", first, room_two),
        )
        with patch.object(scheduling_rules, "check_slot", lambda *args, **kwargs: None):
            for constraint, item, room in cases:
                with self.subTest(constraint=constraint):
                    response = self.book(item, room, MONDAY)
                    self.assertEqual(response.status_code, 409, response.text)
                    self.assertEqual(response.json()["detail"], "Buổi 1: " + SLOT_CONFLICT_MESSAGES[constraint])
        self.assertEqual(self.live_sessions(), 1)

    def test_makeup_slot_conflict_from_database_gets_specific_message_postgres(self):
        owner, _ = self.new_class("Makeup owner")
        rival, _ = self.new_class("Makeup rival")
        room, other_room = self.new_room("Makeup taken"), self.new_room("Makeup original")
        self.booked(owner, room, MONDAY)
        session = self.cancelled(rival, other_room, WEDNESDAY)
        with patch.object(scheduling_rules, "check_slot", lambda *args, **kwargs: None):
            response = self.makeup(session, room, MONDAY)
        self.assertEqual(response.status_code, 409, response.text)
        self.assertEqual(response.json()["detail"], SLOT_CONFLICT_MESSAGES["uq_class_sessions_live_room_slot"])

    def test_every_schedule_write_stops_waiting_for_locks_postgres(self):
        item, teacher, room = self.allocated_class("Lock wait")
        scheduled = self.booked(item, room, MONDAY)
        cancelled = self.cancelled(item, room, WEDNESDAY)
        requests = {
            "week": lambda: self.book(item, room, FRIDAY),
            "makeup": lambda: self.makeup(cancelled, room, FRIDAY),
            "legacy": lambda: self.client.post("/admin/class-sessions", headers=self.headers,
                                               json={"class_id": item["id"], "session_date": FRIDAY.isoformat()}),
            "generate": lambda: self.generate(item),
            "cancel": lambda: self.client.post(f"/class-sessions/{scheduled['id']}/cancel",
                                               headers=self.consultant_headers, json={"reason": "Nghỉ đột xuất"}),
            "status": lambda: self.client.patch(f"/admin/class-sessions/{scheduled['id']}/status", headers=self.headers,
                                                json={"status": "cancelled", "reason": "Nghỉ đột xuất"}),
            "confirm": lambda: self.client.post(f"/class-sessions/{scheduled['id']}/confirm", headers=self.auth(teacher)),
        }
        before = self.live_sessions(item)
        with patch.object(scheduling_rules, "SCHEDULE_LOCK_TIMEOUT", "150ms"), Session(self.engine) as holder:
            holder.scalar(select(EnglishClass.id).where(EnglishClass.id == uuid.UUID(item["id"])).with_for_update())
            for name, request in requests.items():
                with self.subTest(request=name):
                    started = time.monotonic()
                    response = request()
                    self.assertLess(time.monotonic() - started, 3)
                    self.assertEqual(response.status_code, 410 if name == "legacy" else 503, response.text)
                    if name != "legacy":
                        self.assertEqual(response.json()["detail"], BUSY_DETAIL)
            holder.rollback()
        self.assertEqual(self.live_sessions(item), before)

    def test_lock_timeout_does_not_outlive_the_transaction_postgres(self):
        engine = create_engine(self.engine.url, pool_size=1, max_overflow=0, connect_args={
            "options": f"-c lock_timeout=1234 -c search_path={self.schema},public",
        })
        self.addCleanup(engine.dispose)

        def timeout(db):
            return db.scalar(text("SELECT current_setting('lock_timeout')"))

        with Session(engine) as db:
            backend = db.scalar(text("SELECT pg_backend_pid()"))
            self.assertEqual(timeout(db), "1234ms")
            db.rollback()
            with schedule_write(db, "conflict"):
                self.assertEqual(timeout(db), "5s")
            self.assertEqual(timeout(db), "1234ms")
            db.rollback()
            with self.assertRaises(HTTPException), schedule_write(db, "conflict"):
                self.assertEqual(timeout(db), "5s")
                raise HTTPException(status_code=409, detail="stop")
            self.assertEqual(timeout(db), "1234ms")
            self.assertEqual(db.scalar(text("SELECT pg_backend_pid()")), backend)

    def test_deadlock_returns_safe_busy_error_postgres(self):
        rooms = [uuid.UUID(self.new_room(name)["id"]) for name in ("Deadlock one", "Deadlock two")]
        barrier = Barrier(2)

        def transfer(order):
            with Session(self.engine) as db:
                try:
                    with schedule_write(db, "conflict"):
                        scheduling_rules.lock_room(db, order[0])
                        barrier.wait(timeout=10)
                        scheduling_rules.lock_room(db, order[1])
                    return 200, None
                except HTTPException as exc:
                    return exc.status_code, exc.detail

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = sorted(pool.map(transfer, (rooms, rooms[::-1])), key=lambda row: row[0])
        self.assertEqual(results, [(200, None), (503, BUSY_DETAIL)])

    def test_concurrent_generate_for_one_class_never_exceeds_target_postgres(self):
        item, _, _ = self.allocated_class("Concurrent exact", total_sessions=3)
        responses = self.parallel(lambda client: self.generate(item, client), lambda client: self.generate(item, client))
        # D-14: the run that finds nothing left to create must not report success.
        self.assertEqual(sorted(response.status_code for response in responses), [201, 409])
        self.assertEqual(len(next(response for response in responses if response.status_code == 201).json()["items"]), 3)
        self.assertEqual(self.live_sessions(item), 3)
        over, _, _ = self.allocated_class("Concurrent over", total_sessions=2)
        responses = self.parallel(lambda client: self.generate(over, client), lambda client: self.generate(over, client))
        self.assertEqual([response.status_code for response in responses], [409, 409])
        self.assertEqual(self.live_sessions(over), 0)

    def test_concurrent_generate_on_shared_room_keeps_batches_atomic_postgres(self):
        first, _, room = self.allocated_class("Shared room first")
        second, _, _ = self.allocated_class("Shared room second", room=room)
        responses = self.parallel(lambda client: self.generate(first, client), lambda client: self.generate(second, client))
        self.assertEqual(sorted(response.status_code for response in responses), [201, 409])
        self.assertEqual(sorted((self.live_sessions(first), self.live_sessions(second))), [0, 3])

    def test_weekly_batches_in_opposite_order_do_not_deadlock_postgres(self):
        first, _ = self.new_class("Batch first")
        second, _ = self.new_class("Batch second")
        room_one, room_two = self.new_room("Batch one"), self.new_room("Batch two")
        body_one = self.week_body((first, room_one, MONDAY), (second, room_two, MONDAY))
        body_two = self.week_body((second, room_one, WEDNESDAY), (first, room_two, WEDNESDAY))

        def send(body):
            return lambda client: client.post("/scheduling/week", headers=self.consultant_headers, json=body)

        responses = self.parallel(send(body_one), send(body_two))
        self.assertEqual([response.status_code for response in responses], [201, 201])
        self.assertEqual(self.live_sessions(), 4)

    def test_waiting_makeup_uses_capacity_committed_by_lock_holder_postgres(self):
        item, _ = self.new_class("Real race")
        room = self.new_room("Real race room")
        session = self.cancelled(item, room, MONDAY)
        room_id = uuid.UUID(room["id"])

        def request():
            with TestClient(app) as client:
                return self.makeup(session, room, WEDNESDAY, client)

        with Session(self.engine) as holder, ThreadPoolExecutor(max_workers=1) as pool:
            holder.scalar(select(Room.id).where(Room.id == room_id).with_for_update())
            holder.execute(update(Room).where(Room.id == room_id).values(capacity=5))
            pending = pool.submit(request)
            self.wait_for_lock_waiter()
            holder.commit()
            response = pending.result(timeout=10)
        self.assertEqual(response.status_code, 409, response.text)
        self.assertEqual(self.live_sessions(item), 0)
