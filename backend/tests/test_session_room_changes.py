import time as clock
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from threading import Barrier
from unittest.mock import patch

from alembic.migration import MigrationContext
from alembic.operations import Operations
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, inspect, select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.schema import CreateSchema, DropSchema

from test_courses import MIGRATION_FILES, load_migration
from test_scheduling_rules import FRI, MON, NEXT_MON, NEXT_WED, TUE, WED, SchedulingRulesBase, moment

from app.api import class_sessions as class_sessions_api
from app.main import app
from app.models.attendance import Attendance
from app.models.class_session import ClassSession
from app.models.class_session_room_change import ClassSessionRoomChange
from app.models.enrollment import Enrollment
from app.models.room import Room
from app.models.room_allocation import RoomAllocation
from app.models.user import User
from app.services import scheduling_rules
from app.services.scheduling_rules import SLOT_CONFLICT_MESSAGES


TABLE = "class_session_room_changes"
ROOM_MIGRATION = "a7c3e5f19b24_class_session_room_changes.py"
REASON = "Phòng cũ hỏng máy chiếu"
BUSY_DETAIL = "Cơ sở dữ liệu đang bận, vui lòng thử lại"


class RoomChangeBase(SchedulingRulesBase):
    def change(self, session, room, *, expected=None, reason=REASON, headers=None, client=None, path="/class-sessions"):
        return (client or self.client).patch(
            f"{path}/{session['id']}/room", headers=headers or self.consultant_headers,
            json={"room_id": room["id"], "expected_room_id": expected or session["room_id"], "reason": reason},
        )

    def admin_change(self, session, room, **kwargs):
        return self.change(session, room, headers=self.headers, path="/admin/class-sessions", **kwargs)

    def history(self, session, headers=None):
        response = self.client.get(f"/class-sessions/{session['id']}/room-changes", headers=headers or self.consultant_headers)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["total"], len(response.json()["items"]))
        return response.json()["items"]

    def history_count(self):
        with Session(self.engine) as db:
            return db.scalar(select(func.count()).select_from(ClassSessionRoomChange))

    def stored(self, session):
        with Session(self.engine) as db:
            row = db.get(ClassSession, uuid.UUID(session["id"]))
            return {column.name: getattr(row, column.name) for column in ClassSession.__table__.columns}

    def stored_room(self, session):
        return str(self.stored(session)["room_id"])

    def assert_unchanged(self, session):
        self.assertEqual(self.stored_room(session), session["room_id"])
        self.assertEqual(self.history(session), [])

    def add_attendance(self, session, item):
        student = self.add_user("student", "active")
        with Session(self.engine) as db:
            db.add(Attendance(session_id=uuid.UUID(session["id"]), student_id=student.id, status="present",
                              marked_by=self.teachers[item["id"]][0].id))
            db.commit()

    def direct_session(self, item, room, day, shift="evening_1"):
        teacher, assignment = self.teachers[item["id"]]
        start, end = scheduling_rules.SHIFT_TIMES[shift]
        with Session(self.engine) as db:
            row = ClassSession(class_id=uuid.UUID(item["id"]), teacher_assignment_id=uuid.UUID(assignment["id"]),
                               teacher_id=teacher.id, room_id=uuid.UUID(room["id"]), session_date=day,
                               shift_code=shift, start_time=start, end_time=end, status="scheduled")
            db.add(row)
            db.commit()
            return {"id": str(row.id), "room_id": room["id"]}


class RoomChangeRuleTests(RoomChangeBase):
    def setUp(self):
        super().setUp()
        self.item = self.new_class("Change class")
        self.old_room, self.new_room_row = self.new_room("Old room"), self.new_room("New room")
        self.session = self.booked(self.item, self.old_room, MON)

    def test_consultant_changes_room_before_start(self):
        before = self.stored(self.session)
        response = self.change(self.session, self.new_room_row)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual((response.json()["room_id"], response.json()["room_name"]), (self.new_room_row["id"], "New room"))
        after = self.stored(self.session)
        self.assertEqual({key: value for key, value in after.items() if key not in {"room_id", "updated_at"}},
                         {key: value for key, value in before.items() if key not in {"room_id", "updated_at"}})
        rows = self.history(self.session)
        self.assertEqual(len(rows), 1)
        self.assertEqual(
            (rows[0]["session_id"], rows[0]["old_room_id"], rows[0]["old_room_name"], rows[0]["new_room_id"], rows[0]["new_room_name"]),
            (self.session["id"], self.old_room["id"], "Old room", self.new_room_row["id"], "New room"),
        )
        self.assertEqual((rows[0]["changed_by"], rows[0]["changed_by_name"], rows[0]["reason"], rows[0]["is_exception"]),
                         (str(self.consultant.id), self.consultant.full_name, REASON, False))

    def test_consultant_can_change_until_the_second_before_start(self):
        self.clock.return_value = moment(MON, 17, 59, 59)
        self.assertEqual(self.change(self.session, self.new_room_row).status_code, 200)

    def test_consultant_cannot_change_after_start(self):
        self.clock.return_value = moment(MON, 18)
        self.assert_rejected(self.change(self.session, self.new_room_row), "cần Admin")
        self.assert_unchanged(self.session)

    def test_admin_change_before_start_is_not_an_exception(self):
        response = self.admin_change(self.session, self.new_room_row)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertFalse(self.history(self.session)[0]["is_exception"])

    def test_admin_change_after_start_is_recorded_as_exception(self):
        self.clock.return_value = moment(MON, 18, 30)
        response = self.admin_change(self.session, self.new_room_row)
        self.assertEqual(response.status_code, 200, response.text)
        row = self.history(self.session, self.headers)[0]
        self.assertEqual((row["is_exception"], row["changed_by"]), (True, str(self.admin.id)))

    def test_admin_cannot_change_session_with_attendance(self):
        self.clock.return_value = moment(MON, 18, 30)
        self.add_attendance(self.session, self.item)
        self.assert_rejected(self.admin_change(self.session, self.new_room_row), "điểm danh")
        self.assert_unchanged(self.session)
        with Session(self.engine) as db:
            self.assertEqual(db.scalar(select(func.count()).select_from(Attendance)), 1)

    def test_cancelled_session_cannot_change_room(self):
        session = self.cancelled(self.item, self.old_room, WED)
        self.assert_rejected(self.change(session, self.new_room_row), "đang lên lịch")
        self.assert_rejected(self.admin_change(session, self.new_room_row), "đang lên lịch")
        self.assert_unchanged(session)

    def test_completed_session_cannot_change_room(self):
        with Session(self.engine) as db:
            db.execute(update(ClassSession).where(ClassSession.id == uuid.UUID(self.session["id"])).values(
                status="completed", confirmed_at=datetime.now(timezone.utc), confirmed_by=self.admin.id,
            ))
            db.commit()
        self.assert_rejected(self.change(self.session, self.new_room_row), "đã xác nhận giảng dạy")
        self.assert_rejected(self.admin_change(self.session, self.new_room_row), "đã xác nhận giảng dạy")
        self.assert_unchanged(self.session)

    def test_target_room_must_be_active_and_large_enough(self):
        inactive, small = self.new_room("Inactive target", status="inactive"), self.new_room("Small target", capacity=19)
        deleted = self.new_room("Deleted target")
        self.assertEqual(self.client.delete(f"/admin/rooms/{deleted['id']}", headers=self.headers).status_code, 204)
        for headers_call in (self.change, self.admin_change):
            self.assert_rejected(headers_call(self.session, inactive), "không hoạt động")
            self.assert_rejected(headers_call(self.session, deleted), "không hoạt động")
            self.assert_rejected(headers_call(self.session, {"id": str(uuid.uuid4())}), "không hoạt động")
            self.assert_rejected(headers_call(self.session, small), "không đủ 20 chỗ")
        self.assert_unchanged(self.session)
        self.assertEqual(self.change(self.session, self.new_room("Exact target", capacity=20)).status_code, 200)

    def test_target_room_must_be_free_in_the_same_slot(self):
        other = self.new_class("Room owner")
        self.booked(other, self.new_room_row, MON)
        self.assert_rejected(self.change(self.session, self.new_room_row), "đã được lớp Room owner")
        self.assert_rejected(self.admin_change(self.session, self.new_room_row), "đã được lớp Room owner")
        self.assert_unchanged(self.session)

    def test_room_used_at_another_time_is_free(self):
        late = self.new_class("Late owner", shift="evening_2")
        self.booked(late, self.new_room_row, MON)
        self.booked(self.new_class("Other day owner"), self.new_room_row, WED)
        self.assertEqual(self.change(self.session, self.new_room_row).status_code, 200)

    def test_cancelled_booking_does_not_hold_the_room(self):
        self.cancelled(self.new_class("Cancelled owner"), self.new_room_row, MON)
        self.assertEqual(self.change(self.session, self.new_room_row).status_code, 200)

    def test_same_room_is_rejected(self):
        response = self.change(self.session, self.old_room)
        self.assertEqual(response.status_code, 422, response.text)
        self.assertIsInstance(response.json()["detail"], str)
        self.assert_unchanged(self.session)

    def test_reason_is_required_and_trimmed(self):
        body = {"room_id": self.new_room_row["id"], "expected_room_id": self.old_room["id"]}
        path = f"/class-sessions/{self.session['id']}/room"
        self.assertEqual(self.client.patch(path, headers=self.consultant_headers, json=body).status_code, 422)
        for reason in ("", "abcd", "   abcd   ", "       ", "x" * 501):
            with self.subTest(reason=reason[:8]):
                self.assertEqual(self.change(self.session, self.new_room_row, reason=reason).status_code, 422)
        self.assert_unchanged(self.session)
        response = self.change(self.session, self.new_room_row, reason="  abcde  ")
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(self.history(self.session)[0]["reason"], "abcde")
        longest = self.change(self.session, self.old_room, expected=self.new_room_row["id"], reason="x" * 500)
        self.assertEqual(longest.status_code, 200, longest.text)

    def test_expected_room_must_match_current_room(self):
        self.assert_rejected(self.change(self.session, self.new_room_row, expected=self.new_room_row["id"]), "tải lại")
        self.assert_rejected(self.change(self.session, self.new_room_row, expected=str(uuid.uuid4())), "tải lại")
        self.assert_unchanged(self.session)

    def test_invalid_requests_are_rejected(self):
        missing = {"id": str(uuid.uuid4()), "room_id": self.old_room["id"]}
        self.assertEqual(self.change(missing, self.new_room_row).status_code, 404)
        response = self.client.patch(f"/class-sessions/{self.session['id']}/room", headers=self.consultant_headers, json={
            "room_id": self.new_room_row["id"], "expected_room_id": self.old_room["id"], "reason": REASON, "is_exception": True,
        })
        self.assertEqual(response.status_code, 422)

    def test_history_failure_rolls_back_the_room_change(self):
        def invalid_history(**values):
            return ClassSessionRoomChange(**{**values, "reason": "x"})

        with patch.object(class_sessions_api, "ClassSessionRoomChange", invalid_history):
            response = self.change(self.session, self.new_room_row)
        self.assertEqual(response.status_code, 409, response.text)
        self.assertNotIn("ck_room_changes", response.text)
        self.assert_unchanged(self.session)

    def test_old_off_timetable_session_can_still_change_room(self):
        session = self.direct_session(self.item, self.old_room, TUE, "evening_2")
        self.assertEqual(self.change(session, self.new_room_row).status_code, 200)

    def test_old_room_becomes_available_after_the_change(self):
        self.assertEqual(self.change(self.session, self.new_room_row).status_code, 200)
        other = self.new_class("Next owner")
        self.booked(other, self.old_room, MON)
        self.assertEqual(self.stored_room(self.session), self.new_room_row["id"])

    def test_room_options_follow_the_new_room(self):
        spare = self.new_room("Spare room")
        self.assertEqual(self.change(self.session, self.new_room_row).status_code, 200)
        response = self.client.get("/scheduling/room-options", headers=self.consultant_headers, params={
            "class_id": self.item["id"], "session_date": MON.isoformat(), "shift_code": "evening_1",
            "purpose": "room_change", "session_id": self.session["id"],
        })
        rows = {row["room_name"]: row["reason_code"] for row in response.json()["items"]}
        self.assertEqual(rows, {"New room": "CURRENT_ROOM", "Old room": "AVAILABLE", spare["name"]: "AVAILABLE"})

    def test_target_room_is_read_again_when_locked(self):
        real_lock = scheduling_rules.lock_room
        target_id = uuid.UUID(self.new_room_row["id"])
        loaded = []

        def racing_lock(db, room_id):
            if room_id == target_id:
                loaded.append(db.get(Room, room_id))
                with Session(self.engine) as other:
                    other.execute(update(Room).where(Room.id == room_id).values(capacity=5))
                    other.commit()
            return real_lock(db, room_id)

        with patch.object(class_sessions_api, "lock_room", racing_lock):
            self.assert_rejected(self.change(self.session, self.new_room_row), "không đủ 20 chỗ")
        self.assertEqual(len(loaded), 1)
        self.assert_unchanged(self.session)

    def test_both_rooms_are_locked_in_ascending_order(self):
        calls = []
        real_lock = scheduling_rules.lock_room

        def recording_lock(db, room_id):
            calls.append(room_id)
            return real_lock(db, room_id)

        with patch.object(class_sessions_api, "lock_room", recording_lock):
            self.assertEqual(self.change(self.session, self.new_room_row).status_code, 200)
            forward, calls[:] = list(calls), []
            self.assertEqual(self.change(self.session, self.old_room, expected=self.new_room_row["id"]).status_code, 200)
        rooms = sorted((uuid.UUID(self.old_room["id"]), uuid.UUID(self.new_room_row["id"])))
        self.assertEqual((forward, calls), (rooms, rooms))


class RoomChangePreservationTests(RoomChangeBase):
    def test_progress_attendance_confirmation_and_makeup_are_preserved(self):
        item = self.new_class("Preserved", total_sessions=4)
        room, target = self.new_room("Preserved room"), self.new_room("Preserved target")
        taught = self.booked(item, room, WED)
        with Session(self.engine) as db:
            db.execute(update(ClassSession).where(ClassSession.id == uuid.UUID(taught["id"])).values(
                status="completed", confirmed_at=datetime.now(timezone.utc), confirmed_by=self.admin.id,
            ))
            db.commit()
        self.add_attendance(taught, item)
        original = self.cancelled(item, room, MON)
        response = self.makeup(original, room, TUE, "evening_2")
        self.assertEqual(response.status_code, 201, response.text)
        makeup = response.json()
        progress, taught_before = self.progress(item), self.stored(taught)
        self.assertEqual(self.change(makeup, target).status_code, 200)
        saved = self.stored(makeup)
        self.assertEqual(str(saved["makeup_for_session_id"]), original["id"])
        self.assertEqual((saved["session_date"], saved["shift_code"], saved["status"]), (TUE, "evening_2", "scheduled"))
        self.assertEqual(self.progress(item), progress)
        self.assertEqual(self.stored(taught), taught_before)
        self.assertEqual(self.stored_room(original), room["id"])
        with Session(self.engine) as db:
            self.assertEqual(db.scalar(select(func.count()).select_from(Attendance)), 1)

    def test_room_allocation_link_is_not_rewritten(self):
        item = self.new_class("Allocated", start=MON, end=FRI)
        room, target = self.new_room("Allocated room"), self.new_room("Allocated target")
        allocation = self.historical_allocation(item, room)
        legacy = self.direct_session(item, room, MON)
        with Session(self.engine) as db:
            db.get(ClassSession, uuid.UUID(legacy["id"])).room_allocation_id = uuid.UUID(allocation["id"])
            db.commit()
        self.assertEqual(self.change(legacy, target).status_code, 200)
        self.assertEqual(str(self.stored(legacy)["room_allocation_id"]), allocation["id"])
        with Session(self.engine) as db:
            saved = db.get(RoomAllocation, uuid.UUID(allocation["id"]))
            self.assertEqual((str(saved.room_id), saved.status), (room["id"], "active"))


class RoomChangeHistoryTests(RoomChangeBase):
    def setUp(self):
        super().setUp()
        self.item = self.new_class("History class")
        self.rooms = [self.new_room(f"History {index}") for index in range(4)]
        self.session = self.booked(self.item, self.rooms[0], MON)

    def test_history_is_newest_first(self):
        for index in range(3):
            response = self.change(self.session, self.rooms[index + 1], expected=self.rooms[index]["id"], reason=f"Lần đổi {index}")
            self.assertEqual(response.status_code, 200, response.text)
        rows = self.history(self.session, self.headers)
        self.assertEqual([row["reason"] for row in rows], ["Lần đổi 2", "Lần đổi 1", "Lần đổi 0"])
        self.assertEqual([row["new_room_name"] for row in rows], ["History 3", "History 2", "History 1"])

    def test_history_only_lists_the_requested_session(self):
        other = self.booked(self.item, self.rooms[1], WED)
        self.assertEqual(self.change(self.session, self.rooms[2]).status_code, 200)
        self.assertEqual(self.history(other), [])

    def test_history_survives_when_a_room_stops_operating(self):
        self.assertEqual(self.change(self.session, self.rooms[1]).status_code, 200)
        room = self.rooms[0]
        response = self.client.put(f"/admin/rooms/{room['id']}", headers=self.headers,
                                   json={"name": room["name"], "capacity": room["capacity"], "status": "inactive"})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(self.history(self.session)[0]["old_room_name"], room["name"])

    def test_history_cannot_be_edited_through_the_api(self):
        self.assertEqual(self.change(self.session, self.rooms[1]).status_code, 200)
        row = self.history(self.session)[0]
        path = f"/class-sessions/{self.session['id']}/room-changes"
        for method in ("post", "put", "patch", "delete"):
            for url in (path, f"{path}/{row['id']}"):
                with self.subTest(method=method, url=url):
                    response = getattr(self.client, method)(url, headers=self.headers)
                    self.assertIn(response.status_code, (404, 405))
        self.assertEqual(self.history(self.session), [row])

    def test_history_of_unknown_session_is_not_found(self):
        response = self.client.get(f"/class-sessions/{uuid.uuid4()}/room-changes", headers=self.headers)
        self.assertEqual(response.status_code, 404)

    def test_room_in_history_cannot_be_deleted(self):
        self.assertEqual(self.change(self.session, self.rooms[1]).status_code, 200)
        moved_again = self.change(self.session, self.rooms[2], expected=self.rooms[1]["id"])
        self.assertEqual(moved_again.status_code, 200, moved_again.text)
        for room in self.rooms[:2]:
            with self.subTest(room=room["name"]):
                self.assertEqual(self.client.delete(f"/admin/rooms/{room['id']}", headers=self.headers).status_code, 409)
        self.assertEqual(self.client.delete(f"/admin/rooms/{self.rooms[3]['id']}", headers=self.headers).status_code, 204)


class RoomChangeAccessTests(RoomChangeBase):
    def test_each_role_can_only_use_its_own_routes(self):
        item = self.new_class("Access class")
        room, target = self.new_room("Access room"), self.new_room("Access target")
        session = self.booked(item, room, MON)
        history = f"/class-sessions/{session['id']}/room-changes"
        admin_session = self.booked(item, room, WED)
        self.assertEqual(self.change(admin_session, target, headers=self.headers).status_code, 200)
        self.assertEqual(self.change(session, target, headers=self.consultant_headers, path="/admin/class-sessions").status_code, 403)
        for role in ("teacher", "student"):
            headers = self.auth(self.add_user(role, "active"))
            with self.subTest(role=role):
                self.assertEqual(self.change(session, target, headers=headers).status_code, 403)
                self.assertEqual(self.change(session, target, headers=headers, path="/admin/class-sessions").status_code, 403)
                self.assertEqual(self.client.get(history, headers=headers).status_code, 403)
        body = {"room_id": target["id"], "expected_room_id": room["id"], "reason": REASON}
        self.assertEqual(self.client.patch(f"/class-sessions/{session['id']}/room", json=body).status_code, 401)
        self.assertEqual(self.client.patch(f"/admin/class-sessions/{session['id']}/room", json=body).status_code, 401)
        self.assertEqual(self.client.get(history).status_code, 401)
        self.assert_unchanged(session)
        self.assertEqual(self.client.get(history, headers=self.headers).status_code, 200)


class RoomChangeSchemaTests(RoomChangeBase):
    def setUp(self):
        super().setUp()
        self.item = self.new_class("Schema class")
        self.first, self.second = self.new_room("Schema one"), self.new_room("Schema two")
        self.session = self.booked(self.item, self.first, MON)

    def row(self, **changes):
        values = {"session_id": uuid.UUID(self.session["id"]), "old_room_id": uuid.UUID(self.first["id"]),
                  "new_room_id": uuid.UUID(self.second["id"]), "changed_by": self.consultant.id, "reason": REASON}
        return ClassSessionRoomChange(**{**values, **changes})

    def test_table_matches_the_model_and_defaults_apply(self):
        columns = inspect(self.engine).get_columns(TABLE, schema=self.schema if self.postgres else None)
        self.assertEqual({column["name"] for column in columns}, set(ClassSessionRoomChange.__table__.columns.keys()))
        with Session(self.engine) as db:
            row = self.row()
            db.add(row)
            db.commit()
            db.refresh(row)
            self.assertIs(row.is_exception, False)
            self.assertIsNotNone(row.changed_at)

    def test_database_rejects_invalid_history(self):
        cases = {
            "same room": {"new_room_id": uuid.UUID(self.first["id"])},
            "short reason": {"reason": "abcd"},
            "blank reason": {"reason": "          "},
            "long reason": {"reason": "x" * 501},
            "missing session": {"session_id": uuid.uuid4()},
            "missing old room": {"old_room_id": uuid.uuid4()},
            "missing new room": {"new_room_id": uuid.uuid4()},
            "missing actor": {"changed_by": uuid.uuid4()},
        }
        for name, changes in cases.items():
            with self.subTest(case=name), Session(self.engine) as db:
                db.add(self.row(**changes))
                with self.assertRaises(IntegrityError):
                    db.commit()

    def test_referenced_rows_cannot_be_physically_deleted(self):
        with Session(self.engine) as db:
            db.add(self.row())
            db.commit()
        for model, row_id in ((Room, self.first["id"]), (Room, self.second["id"]), (User, str(self.consultant.id))):
            with self.subTest(model=model.__name__), Session(self.engine) as db:
                db.delete(db.get(model, uuid.UUID(row_id)))
                with self.assertRaises(IntegrityError):
                    db.commit()

    def test_downgrade_refuses_to_drop_existing_history(self):
        self.assertEqual(self.change(self.session, self.second).status_code, 200)
        with self.engine.begin() as connection, Operations.context(MigrationContext.configure(connection)):
            with self.assertRaises(RuntimeError):
                load_migration(ROOM_MIGRATION).downgrade()
        self.assertEqual(self.history_count(), 1)

    def check_upgrade_and_downgrade(self, engine, schema=None):
        migration = load_migration(ROOM_MIGRATION)
        with engine.begin() as connection, Operations.context(MigrationContext.configure(connection)):
            User.__table__.create(connection)
            for filename in MIGRATION_FILES:
                load_migration(filename).upgrade()
            inspector = inspect(connection)
            self.assertIn(TABLE, inspector.get_table_names(schema=schema))
            self.assertIn("ix_room_changes_session_changed_at", {row["name"] for row in inspector.get_indexes(TABLE, schema=schema)})
            self.assertEqual({row["constrained_columns"][0] for row in inspector.get_foreign_keys(TABLE, schema=schema)},
                             {"session_id", "old_room_id", "new_room_id", "changed_by"})
            self.assertEqual({row["name"] for row in inspector.get_check_constraints(TABLE, schema=schema)},
                             {"ck_room_changes_different_rooms", "ck_room_changes_reason"})
            migration.downgrade()
            self.assertNotIn(TABLE, inspect(connection).get_table_names(schema=schema))
            migration.upgrade()
            self.assertIn(TABLE, inspect(connection).get_table_names(schema=schema))

    def test_migration_upgrade_and_downgrade_on_sqlite(self):
        engine = create_engine("sqlite://")
        self.addCleanup(engine.dispose)
        self.check_upgrade_and_downgrade(engine)

    def test_migration_upgrade_and_downgrade_postgres(self):
        if not self.postgres:
            self.skipTest("PostgreSQL required")
        schema = "test_room_migration_" + uuid.uuid4().hex
        engine = create_engine(self.engine.url, connect_args={"options": f"-c search_path={schema},public"})
        self.addCleanup(engine.dispose)
        with engine.begin() as connection:
            connection.execute(CreateSchema(schema))

        def drop_schema():
            with engine.begin() as connection:
                connection.execute(DropSchema(schema, cascade=True))

        self.addCleanup(drop_schema)
        self.check_upgrade_and_downgrade(engine.execution_options(schema_translate_map={None: schema}), schema)


class RoomChangePostgresTests(RoomChangeBase):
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
        deadline = clock.monotonic() + 4
        with self.engine.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:
            while clock.monotonic() < deadline:
                waiting = connection.execute(text(
                    "SELECT count(*) FROM pg_stat_activity WHERE datname = current_database() AND wait_event_type = 'Lock'"
                )).scalar_one()
                if waiting:
                    return
                clock.sleep(0.02)
        self.fail("The request never waited for the row lock")

    def test_two_people_changing_one_session_do_not_overwrite_each_other_postgres(self):
        item = self.new_class("One session")
        start, first, second = self.new_room("Start"), self.new_room("First choice"), self.new_room("Second choice")
        session = self.booked(item, start, MON)
        responses = self.parallel(lambda client: self.change(session, first, client=client),
                                  lambda client: self.change(session, second, client=client))
        self.assertEqual(sorted(response.status_code for response in responses), [200, 409])
        winner = next(response for response in responses if response.status_code == 200)
        loser = next(response for response in responses if response.status_code == 409)
        self.assertIn("tải lại", loser.json()["detail"])
        self.assertEqual(self.stored_room(session), winner.json()["room_id"])
        self.assertEqual(len(self.history(session)), 1)

    def test_two_sessions_cannot_move_into_one_room_postgres(self):
        first, second = self.new_class("Mover one"), self.new_class("Mover two")
        room_one, room_two, target = self.new_room("Mover A"), self.new_room("Mover B"), self.new_room("Mover target")
        sessions = [self.booked(first, room_one, MON), self.booked(second, room_two, MON)]
        responses = self.parallel(lambda client: self.change(sessions[0], target, client=client),
                                  lambda client: self.change(sessions[1], target, client=client))
        self.assertEqual(sorted(response.status_code for response in responses), [200, 409])
        self.assertEqual(self.history_count(), 1)
        self.assertEqual(sorted(self.stored_room(session) == target["id"] for session in sessions), [False, True])

    def test_new_booking_and_room_change_cannot_share_a_room_postgres(self):
        mover, booker = self.new_class("Race mover"), self.new_class("Race booker")
        start, target = self.new_room("Race start"), self.new_room("Race target")
        session = self.booked(mover, start, MON)
        responses = self.parallel(lambda client: self.change(session, target, client=client),
                                  lambda client: self.plan((booker, target, MON), client=client))
        self.assertEqual(sorted(response.status_code for response in responses)[-1], 409)
        self.assertEqual(sum(response.status_code in (200, 201) for response in responses), 1)
        with Session(self.engine) as db:
            occupied = db.scalar(select(func.count()).select_from(ClassSession).where(
                ClassSession.room_id == uuid.UUID(target["id"]), ClassSession.session_date == MON,
                ClassSession.status != "cancelled",
            ))
        self.assertEqual(occupied, 1)
        self.assertEqual(self.history_count(), int(responses[0].status_code == 200))

    def test_opposite_room_changes_do_not_deadlock_postgres(self):
        first, second = self.new_class("Swap one"), self.new_class("Swap two")
        room_one, room_two = self.new_room("Swap A"), self.new_room("Swap B")
        sessions = [self.booked(first, room_one, MON), self.booked(second, room_two, WED)]
        current = [room_one, room_two]
        for _ in range(6):
            responses = self.parallel(
                lambda client: self.change(sessions[0], current[1], expected=current[0]["id"], client=client),
                lambda client: self.change(sessions[1], current[0], expected=current[1]["id"], client=client),
            )
            self.assertEqual([response.status_code for response in responses], [200, 200], [response.text for response in responses])
            current.reverse()
        self.assertEqual(self.history_count(), 12)

    def test_room_change_and_cancel_stay_consistent_postgres(self):
        item = self.new_class("Cancel race")
        start, target = self.new_room("Cancel start"), self.new_room("Cancel target")
        for day in (MON, WED, FRI, NEXT_MON, NEXT_WED):
            session = self.booked(item, start, day)
            change, cancel = self.parallel(
                lambda client: self.change(session, target, client=client),
                lambda client: client.post(f"/class-sessions/{session['id']}/cancel", headers=self.consultant_headers,
                                           json={"reason": "Lớp nghỉ đột xuất"}),
            )
            self.assertEqual(cancel.status_code, 200, cancel.text)
            self.assertIn(change.status_code, (200, 409), change.text)
            self.assertEqual(self.stored(session)["status"], "cancelled")
            self.assertEqual(self.stored_room(session), target["id"] if change.status_code == 200 else start["id"])
            self.assertEqual(len(self.history(session)), int(change.status_code == 200))

    def test_admin_change_and_attendance_stay_consistent_postgres(self):
        item = self.new_class("Attendance race")
        self.enroll_students(item, 1)
        with Session(self.engine) as db:
            student_id = db.scalar(select(Enrollment.student_id).where(Enrollment.class_id == uuid.UUID(item["id"])))
        teacher_headers = self.auth(self.teachers[item["id"]][0])
        start, target = self.new_room("Attendance start"), self.new_room("Attendance target")
        for days_ago in range(2, 8):
            session = self.direct_session(item, start, date.today() - timedelta(days=days_ago))
            change, attendance = self.parallel(
                lambda client: self.admin_change(session, target, client=client),
                lambda client: client.put(f"/class-sessions/{session['id']}/attendance/{student_id}",
                                          headers=teacher_headers, json={"status": "present"}),
            )
            self.assertEqual(attendance.status_code, 200, attendance.text)
            self.assertIn(change.status_code, (200, 409), change.text)
            rows = self.history(session)
            self.assertEqual(len(rows), int(change.status_code == 200))
            self.assertTrue(all(row["is_exception"] for row in rows))
            self.assertEqual(self.stored_room(session), target["id"] if change.status_code == 200 else start["id"])

    def test_waiting_change_uses_capacity_committed_by_lock_holder_postgres(self):
        item = self.new_class("Waiting change")
        start, target = self.new_room("Waiting start"), self.new_room("Waiting target")
        session = self.booked(item, start, MON)
        target_id = uuid.UUID(target["id"])

        def request():
            with TestClient(app) as client:
                return self.change(session, target, client=client)

        with Session(self.engine) as holder, ThreadPoolExecutor(max_workers=1) as pool:
            holder.scalar(select(Room.id).where(Room.id == target_id).with_for_update())
            holder.execute(update(Room).where(Room.id == target_id).values(capacity=5))
            pending = pool.submit(request)
            self.wait_for_lock_waiter()
            holder.commit()
            response = pending.result(timeout=10)
        self.assert_rejected(response, "không đủ 20 chỗ")
        self.assert_unchanged(session)

    def test_lock_timeout_returns_safe_busy_error_postgres(self):
        item = self.new_class("Timeout change")
        start, target = self.new_room("Timeout start"), self.new_room("Timeout target")
        session = self.booked(item, start, MON)
        with patch.object(scheduling_rules, "SCHEDULE_LOCK_TIMEOUT", "150ms"), Session(self.engine) as holder:
            holder.scalar(select(Room.id).where(Room.id == uuid.UUID(target["id"])).with_for_update())
            started = clock.monotonic()
            response = self.change(session, target)
            self.assertLess(clock.monotonic() - started, 3)
            holder.rollback()
        self.assertEqual((response.status_code, response.json()["detail"]), (503, BUSY_DETAIL))
        self.assert_unchanged(session)

    def test_unique_index_is_the_final_guard_postgres(self):
        mover, owner = self.new_class("Index mover"), self.new_class("Index owner")
        start, target = self.new_room("Index start"), self.new_room("Index target")
        session = self.booked(mover, start, MON)
        self.booked(owner, target, MON)
        with patch.object(class_sessions_api, "require_room_free", lambda *args: None):
            response = self.change(session, target)
        self.assertEqual(response.status_code, 409, response.text)
        self.assertEqual(response.json()["detail"], SLOT_CONFLICT_MESSAGES["uq_class_sessions_live_room_slot"])
        self.assert_unchanged(session)
