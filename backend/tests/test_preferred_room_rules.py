import time as clock
import uuid
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import func, select, text, update
from sqlalchemy.orm import Session

from test_class_capacity_teacher_rules import ClassRulesBase
from test_scheduling_rules import FRI, MON, TUE, WED, moment
from test_session_room_changes import BUSY_DETAIL

from app.main import app
from app.models.class_session import ClassSession
from app.models.english_class import EnglishClass
from app.models.room import Room
from app.models.room_allocation import RoomAllocation
from app.services import scheduling_rules


class PreferredRoomBase(ClassRulesBase):
    def prefer(self, item, room, client=None):
        return (client or self.client).post("/admin/room-allocations", headers=self.headers,
                                            json={"class_id": item["id"], "room_id": room["id"]})

    def preferred(self, item, room):
        return self.historical_allocation(item, room)

    def replace(self, allocation, room, client=None):
        return (client or self.client).put(f"/admin/room-allocations/{allocation['id']}", headers=self.headers,
                                           json={"room_id": room["id"]})

    def cancel_preference(self, allocation, client=None):
        return (client or self.client).post(f"/admin/room-allocations/{allocation['id']}/cancel", headers=self.headers)

    def edit_room(self, room, client=None, **changes):
        body = {"name": room["name"], "capacity": room["capacity"], "status": room["status"], **changes}
        return (client or self.client).put(f"/admin/rooms/{room['id']}", headers=self.headers, json=body)

    def delete_room(self, room):
        return self.client.delete(f"/admin/rooms/{room['id']}", headers=self.headers)

    def saved_room(self, room):
        with Session(self.engine) as db:
            row = db.get(Room, uuid.UUID(room["id"]))
            return row.status, row.capacity

    def allocations(self, item, **params):
        response = self.client.get("/admin/room-allocations", headers=self.headers, params={"class_id": item["id"], **params})
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()["items"]

    def class_row(self, item):
        rows = self.client.get("/scheduling/classes", headers=self.consultant_headers).json()["items"]
        return next(row for row in rows if row["id"] == item["id"])

    def default_room(self, item):
        self.assertNotIn("default_room_id", self.class_row(item))
        rows = self.allocations(item, status="active")
        return (rows[0]["room_id"], rows[0]["room_usable"]) if rows else (None, False)

    def assert_closed_write(self, operation):
        tables = (RoomAllocation.__table__, ClassSession.__table__)
        def snapshot():
            with self.engine.connect() as c:
                return [c.execute(select(table).order_by(table.c.id)).all() for table in tables]
        before = snapshot()
        response = operation()
        self.assertEqual(response.status_code, 410, response.text)
        self.assertEqual(snapshot(), before)

    def option_rows(self, item, day):
        response = self.client.get("/scheduling/room-options", headers=self.consultant_headers, params={
            "class_id": item["id"], "session_date": day.isoformat(), "shift_code": item["shift_code"],
        })
        self.assertEqual(response.status_code, 200, response.text)
        return {row["room_name"]: row for row in response.json()["items"]}

    def legacy_session(self, item, day, client=None):
        return (client or self.client).post("/admin/class-sessions", headers=self.headers,
                                            json={"class_id": item["id"], "session_date": day.isoformat()})

    def linked_session(self, item, day):
        allocation = self.allocations(item, status="active")[0]
        session = self.direct_session(item, {"id": allocation["room_id"]}, day, item["shift_code"])
        with Session(self.engine) as db:
            db.get(ClassSession, uuid.UUID(session["id"])).room_allocation_id = uuid.UUID(allocation["id"])
            db.commit()
        return session


class PreferredRoomBookingTests(PreferredRoomBase):
    def test_preference_does_not_reserve_a_slot(self):
        owner, other = self.new_class("Preference owner"), self.new_class("Preference guest")
        room = self.new_room("Not reserved")
        self.preferred(owner, room)
        self.booked(other, room, MON)
        self.assert_rejected(self.plan((owner, room, MON)), "Not reserved", "Preference guest")
        self.assertEqual(self.live_sessions(owner), 0)

    def test_two_classes_with_one_timetable_can_share_a_preference(self):
        first, second = self.new_class("Shared first"), self.new_class("Shared second")
        room = self.new_room("Shared preference")
        self.preferred(first, room)
        self.preferred(second, room)
        self.assertEqual(self.default_room(first), (room["id"], True))
        self.assertEqual(self.default_room(second), (room["id"], True))

    def test_one_room_cannot_hold_two_sessions_in_one_slot(self):
        first, second = self.new_class("Slot first"), self.new_class("Slot second")
        room = self.new_room("Slot room")
        self.preferred(first, room)
        self.preferred(second, room)
        self.booked(first, room, MON)
        self.assert_rejected(self.plan((second, room, MON)), "Slot room")
        self.assertEqual(self.live_sessions(second), 0)

    def test_one_room_can_serve_both_shifts_of_a_day(self):
        early, late = self.new_class("Early shift"), self.new_class("Late shift", shift="evening_2")
        room = self.new_room("Both shifts")
        self.preferred(early, room)
        self.preferred(late, room)
        self.booked(early, room, MON)
        self.booked(late, room, MON)
        self.assertEqual(self.live_sessions(), 2)

    def test_unusable_preference_is_checked_again_when_booking(self):
        off_class, small_class = self.new_class("Off booking"), self.new_class("Small booking")
        off, small = self.new_room("Off preference"), self.new_room("Small preference")
        self.preferred(off_class, off)
        self.preferred(small_class, small)
        self.assertEqual(self.edit_room(off, status="inactive").status_code, 200)
        self.assertEqual(self.edit_room(small, capacity=10).status_code, 200)
        self.assert_rejected(self.plan((off_class, off, MON)), "không hoạt động")
        self.assert_rejected(self.plan((small_class, small, MON)), "không đủ 20 chỗ")
        self.assertEqual(self.live_sessions(), 0)


class PreferredRoomChangeTests(PreferredRoomBase):
    def setUp(self):
        super().setUp()
        self.item = self.new_class("Change class", start=MON, end=FRI)
        self.room, self.target, self.other = (self.new_room(name) for name in ("Change room", "Change target", "Change other"))
        self.allocation = self.preferred(self.item, self.room)

    def scheduled_sessions(self):
        return self.linked_session(self.item, MON), self.booked(self.item, self.other, WED)

    def test_replacing_a_preference_keeps_scheduled_sessions(self):
        self.scheduled_sessions()
        self.assert_closed_write(lambda: self.replace(self.allocation, self.target))

    def test_cancelling_a_preference_keeps_scheduled_sessions(self):
        self.scheduled_sessions()
        self.assert_closed_write(lambda: self.cancel_preference(self.allocation))

    def test_replacements_keep_history_and_one_current_preference(self):
        for room in (self.target, self.other, self.room):
            self.assert_closed_write(lambda: self.replace(self.allocation, room))
        self.assertEqual(len(self.allocations(self.item)), 1)

    def test_saving_the_same_room_changes_nothing(self):
        self.assert_closed_write(lambda: self.replace(self.allocation, self.room))

    def test_saving_the_same_unusable_room_changes_nothing(self):
        self.assertEqual(self.edit_room(self.room, status="inactive").status_code, 200)
        self.assert_closed_write(lambda: self.replace(self.allocation, self.room))

    def test_preference_can_move_away_from_an_inactive_room(self):
        self.assertEqual(self.edit_room(self.room, status="inactive").status_code, 200)
        self.assert_closed_write(lambda: self.replace(self.allocation, self.target))
        session = self.booked(self.item, self.target, MON)
        self.assertEqual(self.stored_room(session), self.target["id"])

    def test_new_preference_must_be_usable(self):
        for room in (self.new_room("Closed off", status="inactive"), self.new_room("Closed small", capacity=10)):
            self.assert_closed_write(lambda: self.replace(self.allocation, room))
            self.assertEqual(self.plan((self.item, room, MON)).status_code, 409)
        self.assertEqual(self.live_sessions(self.item), 0)

    def test_class_has_only_one_current_preference(self):
        self.assert_closed_write(lambda: self.prefer(self.item, self.target))
        self.assertEqual(len(self.allocations(self.item, status="active")), 1)

    def test_cancelled_preference_cannot_be_replaced(self):
        with Session(self.engine) as db:
            row = db.get(RoomAllocation, uuid.UUID(self.allocation["id"]))
            from datetime import datetime, timezone
            row.status, row.cancelled_at = "cancelled", datetime.now(timezone.utc)
            db.commit()
        self.assert_closed_write(lambda: self.replace(self.allocation, self.target))
        self.assertEqual(len(self.allocations(self.item, status="cancelled")), 1)

    def test_makeup_and_room_change_work_after_replacing_a_preference(self):
        self.assert_closed_write(lambda: self.replace(self.allocation, self.target))
        original = self.cancelled(self.item, self.room, MON)
        makeup = self.makeup(original, self.target, WED)
        self.assertEqual(makeup.status_code, 201, makeup.text)
        self.assertEqual(self.change(makeup.json(), self.other).status_code, 200)
        self.assertEqual(self.stored_room(original), self.room["id"])


class RoomManagementTests(PreferredRoomBase):
    def test_room_with_a_scheduled_session_cannot_be_deactivated(self):
        room = self.new_room("Busy room")
        self.booked(self.new_class("Busy class"), room, MON)
        self.assert_rejected(self.edit_room(room, status="inactive"), "1 buổi đã xếp lịch")
        self.assertEqual(self.saved_room(room), ("active", 30))

    def test_overdue_scheduled_session_blocks_deactivation(self):
        room = self.new_room("Overdue room")
        self.booked(self.new_class("Overdue class"), room, MON)
        self.clock.return_value = moment(FRI, 12)
        self.assert_rejected(self.edit_room(room, status="inactive"), "1 buổi đã xếp lịch")

    def test_finished_sessions_do_not_block_deactivation(self):
        item, room = self.new_class("Finished class"), self.new_room("Finished room")
        self.cancelled(item, room, MON)
        self.mark_completed(self.booked(item, room, WED))
        self.assertEqual(self.edit_room(room, status="inactive").status_code, 200)

    def test_room_with_only_a_preference_can_be_deactivated(self):
        item, room = self.new_class("Preference only"), self.new_room("Preference only room")
        allocation = self.preferred(item, room)
        self.assertTrue(allocation["room_usable"])
        self.assertEqual(self.edit_room(room, status="inactive").status_code, 200)
        saved = self.allocations(item, status="active")
        self.assertEqual(([row["id"] for row in saved], saved[0]["room_usable"]), ([allocation["id"]], False))
        self.assertEqual(self.default_room(item), (room["id"], False))

    def test_reactivated_preference_is_usable_again(self):
        item, room = self.new_class("Back again"), self.new_room("Back again room")
        self.preferred(item, room)
        self.assertEqual(self.edit_room(room, status="inactive").status_code, 200)
        self.assertEqual(self.edit_room(room, status="active").status_code, 200)
        self.assertEqual(self.default_room(item), (room["id"], True))

    def test_capacity_cannot_drop_below_a_scheduled_session(self):
        room = self.new_room("Tight room")
        self.booked(self.new_class("Tight class"), room, MON)
        self.assert_rejected(self.edit_room(room, capacity=19), "20 chỗ")
        self.assertEqual(self.saved_room(room), ("active", 30))
        self.assertEqual(self.edit_room(room, capacity=20).status_code, 200)

    def test_overdue_session_still_needs_its_capacity(self):
        room = self.new_room("Overdue tight")
        self.booked(self.new_class("Overdue tight class"), room, MON)
        self.clock.return_value = moment(FRI, 12)
        self.assert_rejected(self.edit_room(room, capacity=19), "20 chỗ")

    def test_largest_scheduled_class_decides_the_capacity(self):
        room = self.new_room("Largest room")
        self.booked(self.new_class("Smaller class", max_students=15), room, MON)
        self.booked(self.new_class("Larger class", max_students=25), room, WED)
        self.assert_rejected(self.edit_room(room, capacity=24), "25 chỗ")
        self.assertEqual(self.edit_room(room, capacity=25).status_code, 200)

    def test_preference_does_not_block_a_capacity_reduction(self):
        item, room = self.new_class("Reduced preference"), self.new_room("Reduced room")
        self.preferred(item, room)
        self.assertEqual(self.edit_room(room, capacity=10).status_code, 200)
        self.assertEqual(self.default_room(item), (room["id"], False))
        self.assertEqual(len(self.allocations(item, status="active")), 1)

    def test_finished_sessions_do_not_need_capacity(self):
        item, room = self.new_class("Finished capacity"), self.new_room("Finished capacity room")
        self.cancelled(item, room, MON)
        self.mark_completed(self.booked(item, room, WED))
        self.assertEqual(self.edit_room(room, capacity=10).status_code, 200)

    def test_renaming_is_not_blocked_by_old_capacity_data(self):
        room = self.new_room("Old capacity")
        self.booked(self.new_class("Old capacity class"), room, MON)
        self.set_room_capacity(room, 10)
        response = self.edit_room(room, name="Old capacity renamed", capacity=10)
        self.assertEqual(response.status_code, 200, response.text)

    def test_renaming_an_inactive_room_is_not_blocked_by_old_sessions(self):
        room = self.new_room("Old inactive")
        self.booked(self.new_class("Old inactive class"), room, MON)
        with Session(self.engine) as db:
            db.execute(update(Room).where(Room.id == uuid.UUID(room["id"])).values(status="inactive"))
            db.commit()
        response = self.edit_room(room, name="Old inactive renamed", status="inactive")
        self.assertEqual(response.status_code, 200, response.text)

    def test_room_history_still_blocks_deletion(self):
        room = self.new_room("Historical room")
        item = self.new_class("Historical room class")
        allocation = self.preferred(item, room)
        self.assertEqual(self.delete_room(room).status_code, 409)
        self.assertEqual(self.cancel_preference(allocation).status_code, 410)
        self.assertEqual(self.delete_room(room).status_code, 409)
        self.assertEqual(self.allocations(item)[0]["id"], allocation["id"])

    def test_inactive_preferred_room_still_cannot_be_deleted(self):
        item, room = self.new_class("Inactive delete"), self.new_room("Inactive delete room")
        self.preferred(item, room)
        self.assertEqual(self.edit_room(room, status="inactive").status_code, 200)
        self.assert_rejected(self.delete_room(room), "chỉ có thể ngừng hoạt động")
        self.assertEqual(len(self.allocations(item, status="active")), 1)

    def test_unused_room_can_still_be_deleted(self):
        self.assertEqual(self.delete_room(self.new_room("Unused room")).status_code, 204)


class ClassLimitTests(PreferredRoomBase):
    def test_preference_does_not_block_raising_the_limit(self):
        item = self.new_class("Raise limit")
        preferred, real = self.new_room("Raise preferred", capacity=20), self.new_room("Raise real")
        allocation = self.preferred(item, preferred)
        session = self.booked(item, real, MON)
        before = self.stored(session)
        self.assertEqual(self.update_class(item, max_students=25).status_code, 200)
        self.assertEqual(self.saved_class(item)["max_students"], 25)
        self.assertEqual(self.stored(session), before)
        self.assertEqual([row["id"] for row in self.allocations(item, status="active")], [allocation["id"]])
        self.assertEqual(self.default_room(item), (preferred["id"], False))

    def test_preference_does_not_block_lowering_the_limit(self):
        item = self.new_class("Lower limit")
        self.preferred(item, self.new_room("Lower preferred"))
        self.assertEqual(self.update_class(item, max_students=15).status_code, 200)

    def test_real_room_still_decides_the_limit(self):
        item = self.new_class("Real limit")
        self.preferred(item, self.new_room("Real preferred"))
        self.booked(item, self.new_room("Real small", capacity=20), MON)
        self.assert_rejected(self.update_class(item, max_students=25), "Real small (20 chỗ)")
        self.assertEqual(self.saved_class(item)["max_students"], 20)

    def test_timetable_cannot_drift_from_the_preference(self):
        item, room = self.new_class("Fixed timetable"), self.new_room("Fixed timetable room")
        allocation = self.preferred(item, room)
        self.assertEqual(self.update_class(item, study_pattern="357").status_code, 409)
        self.assertEqual(self.update_class(item, shift_code="evening_2").status_code, 409)
        self.assertEqual(self.cancel_preference(allocation).status_code, 410)
        self.assertEqual(self.default_room(item), (room["id"], True))
        self.assertEqual(self.class_row(item)["study_pattern"], "246")


class PreferredRoomOptionTests(PreferredRoomBase):
    def test_busy_preference_is_shown_for_that_slot_only(self):
        item, other = self.new_class("Busy option"), self.new_class("Busy option owner")
        room = self.new_room("Busy option room")
        self.preferred(item, room)
        self.booked(other, room, MON)
        busy, free = self.option_rows(item, MON)[room["name"]], self.option_rows(item, WED)[room["name"]]
        self.assertNotIn("is_default", busy)
        self.assertNotIn("is_default", free)
        self.assertEqual((busy["available"], busy["reason_code"]), (False, "ROOM_OCCUPIED"))
        self.assertEqual((free["available"], free["reason_code"]), (True, "AVAILABLE"))

    def test_usable_flag_does_not_promise_a_free_slot(self):
        item, other = self.new_class("Usable flag"), self.new_class("Usable flag owner")
        room = self.new_room("Usable flag room")
        self.preferred(item, room)
        self.booked(other, room, MON)
        self.assertEqual(self.default_room(item), (room["id"], True))
        self.assertFalse(self.option_rows(item, MON)[room["name"]]["available"])

    def test_small_preference_is_shown_as_too_small(self):
        item, room = self.new_class("Small option"), self.new_room("Small option room")
        self.preferred(item, room)
        self.assertEqual(self.edit_room(room, capacity=10).status_code, 200)
        row = self.option_rows(item, MON)[room["name"]]
        self.assertNotIn("is_default", row)
        self.assertEqual((row["available"], row["reason_code"]), (False, "ROOM_TOO_SMALL"))

    def test_inactive_preference_is_listed_as_unavailable(self):
        item, room = self.new_class("Off option"), self.new_room("Off option room")
        other_inactive = self.new_room("Other inactive", status="inactive")
        self.preferred(item, room)
        self.assertEqual(self.edit_room(room, status="inactive").status_code, 200)
        rows = self.option_rows(item, MON)
        row = rows[room["name"]]
        self.assertNotIn("is_default", row)
        self.assertEqual((row["available"], row["reason_code"]), (False, "ROOM_UNAVAILABLE"))
        self.assertEqual(rows[other_inactive["name"]]["reason_code"], "ROOM_UNAVAILABLE")

    def test_inactive_room_is_hidden_from_a_class_that_does_not_prefer_it(self):
        owner, other = self.new_class("Off owner"), self.new_class("Off stranger")
        room = self.new_room("Off hidden")
        self.preferred(owner, room)
        self.assertEqual(self.edit_room(room, status="inactive").status_code, 200)
        self.assertEqual(self.option_rows(other, MON)[room["name"]]["reason_code"], "ROOM_UNAVAILABLE")

    def test_inactive_preference_stays_unavailable_on_an_invalid_day(self):
        item, room = self.new_class("Off invalid"), self.new_room("Off invalid room")
        self.preferred(item, room)
        self.assertEqual(self.edit_room(room, status="inactive").status_code, 200)
        self.assertEqual(self.option_rows(item, TUE)[room["name"]]["reason_code"], "ROOM_UNAVAILABLE")


class PreferredRoomPostgresTests(PreferredRoomBase):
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

    def assert_one_success(self, responses):
        codes = [response.status_code for response in responses]
        self.assertEqual(sorted(code // 100 for code in codes), [2, 4], [response.text for response in responses])
        self.assertIn(409, codes, [response.text for response in responses])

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

    def test_capacity_reduction_and_booking_cannot_both_win_postgres(self):
        item, room = self.new_class("Reduce race"), self.new_room("Reduce race room")
        responses = self.parallel(lambda client: self.edit_room(room, client, capacity=10),
                                  lambda client: self.plan((item, room, MON), client=client))
        self.assert_one_success(responses)
        self.assertEqual(self.saved_room(room)[1], 30 if self.live_sessions(item) else 10)

    def test_deactivation_and_booking_cannot_both_win_postgres(self):
        item, room = self.new_class("Inactive race"), self.new_room("Inactive race room")
        responses = self.parallel(lambda client: self.edit_room(room, client, status="inactive"),
                                  lambda client: self.plan((item, room, MON), client=client))
        self.assert_one_success(responses)
        self.assertEqual(self.saved_room(room)[0], "active" if self.live_sessions(item) else "inactive")

    def test_raising_the_limit_and_replacing_the_preference_stay_consistent_postgres(self):
        item = self.new_class("Limit race")
        large, small = self.new_room("Limit large"), self.new_room("Limit small", capacity=20)
        allocation = self.preferred(item, large)
        raised, replaced = self.parallel(lambda client: self.update_class(item, client=client, max_students=25),
                                         lambda client: self.replace(allocation, small, client))
        self.assertEqual((raised.status_code, replaced.status_code), (200, 410))
        self.assertEqual(self.default_room(item), (large["id"], True))
        self.assertEqual(self.class_row(item)["max_students"], 25)

    def test_two_admins_replacing_one_preference_keep_one_current_row_postgres(self):
        item = self.new_class("Closed replace race")
        first, second, third = (self.new_room(f"Closed replace {i}") for i in range(3))
        allocation = self.preferred(item, first)
        responses = self.parallel(lambda client: self.replace(allocation, second, client), lambda client: self.replace(allocation, third, client))
        self.assertEqual([r.status_code for r in responses], [410, 410])
        self.assertEqual(len(self.allocations(item)), 1)
        self.assertEqual(self.allocations(item, status="active")[0]["room_id"], first["id"])

    def test_two_consultants_cannot_book_a_shared_preference_postgres(self):
        first, second = self.new_class("Shared race one"), self.new_class("Shared race two")
        room = self.new_room("Shared race room")
        self.preferred(first, room)
        self.preferred(second, room)
        self.assert_one_success(self.parallel(lambda client: self.plan((first, room, MON), client=client),
                                              lambda client: self.plan((second, room, MON), client=client)))
        self.assertEqual(self.live_sessions(), 1)

    def test_cancelling_a_preference_while_a_linked_session_is_created_postgres(self):
        item, room = self.new_class("Closed cancel race"), self.new_room("Closed cancel room")
        allocation = self.preferred(item, room)
        cancelled, created = self.parallel(lambda client: self.cancel_preference(allocation, client), lambda client: self.plan((item, room, MON), client=client))
        self.assertEqual((cancelled.status_code, created.status_code), (410, 201))
        saved = self.stored(created.json()["items"][0])
        self.assertEqual(str(saved["room_id"]), room["id"])
        self.assertIsNone(saved["room_allocation_id"])
        self.assertEqual(self.allocations(item, status="active")[0]["id"], allocation["id"])

    def test_replacing_a_preference_while_its_session_changes_room_postgres(self):
        item = self.new_class("Closed legacy versus room change")
        room, preferred, target = (self.new_room(f"Room change {i}") for i in range(3))
        allocation = self.preferred(item, room)
        session = self.linked_session(item, MON)
        replaced, moved = self.parallel(lambda client: self.replace(allocation, preferred, client), lambda client: self.change(session, target, client=client))
        self.assertEqual((replaced.status_code, moved.status_code), (410, 200))
        saved = self.stored(session)
        self.assertEqual((str(saved["room_id"]), str(saved["room_allocation_id"])), (target["id"], allocation["id"]))
        self.assertEqual(self.allocations(item)[0]["room_id"], room["id"])
        self.assertEqual(len(self.history(session)), 1)

    def test_opposite_preference_swaps_do_not_deadlock_postgres(self):
        first, second = self.new_class("Closed swap one"), self.new_class("Closed swap two")
        room_a, room_b = self.new_room("Closed swap A"), self.new_room("Closed swap B")
        a, b = self.preferred(first, room_a), self.preferred(second, room_b)
        for _ in range(6):
            responses = self.parallel(lambda client: self.replace(a, room_b, client), lambda client: self.replace(b, room_a, client))
            self.assertEqual([r.status_code for r in responses], [410, 410])
            self.assertEqual(self.allocations(first)[0]["room_id"], room_a["id"])
            self.assertEqual(self.allocations(second)[0]["room_id"], room_b["id"])

    def test_deactivation_sees_a_session_committed_while_waiting_postgres(self):
        item, room = self.new_class("Waiting booking"), self.new_room("Waiting booking room")
        teacher, assignment = self.teachers[item["id"]]
        start, end = scheduling_rules.SHIFT_TIMES["evening_1"]

        def request():
            with TestClient(app) as client:
                return self.edit_room(room, client, status="inactive")

        with Session(self.engine) as holder, ThreadPoolExecutor(max_workers=1) as pool:
            holder.scalar(select(Room.id).where(Room.id == uuid.UUID(room["id"])).with_for_update())
            holder.add(ClassSession(class_id=uuid.UUID(item["id"]), teacher_assignment_id=uuid.UUID(assignment["id"]),
                                    teacher_id=teacher.id, room_id=uuid.UUID(room["id"]), session_date=MON,
                                    shift_code="evening_1", start_time=start, end_time=end, status="scheduled"))
            holder.flush()
            pending = pool.submit(request)
            self.wait_for_lock_waiter()
            holder.commit()
            response = pending.result(timeout=10)
        self.assert_rejected(response, "1 buổi đã xếp lịch")
        self.assertEqual(self.saved_room(room)[0], "active")

    def test_preference_reads_the_room_committed_while_waiting_postgres(self):
        item, room = self.new_class("Closed write versus lock"), self.new_room("Closed write locked room")
        with Session(self.engine) as holder, ThreadPoolExecutor(max_workers=1) as pool:
            holder.scalar(select(Room.id).where(Room.id == uuid.UUID(room["id"])).with_for_update())
            def request():
                with TestClient(app) as client:
                    return self.prefer(item, room, client)
            response = pool.submit(request).result(timeout=3)
            self.assertEqual(response.status_code, 410, response.text)
            holder.rollback()
        self.assertEqual(self.allocations(item), [])

    def test_room_update_returns_busy_when_the_lock_wait_expires_postgres(self):
        room = self.new_room("Busy lock room")
        with patch.object(scheduling_rules, "SCHEDULE_LOCK_TIMEOUT", "150ms"), Session(self.engine) as holder:
            holder.scalar(select(Room.id).where(Room.id == uuid.UUID(room["id"])).with_for_update())
            started = clock.monotonic()
            response = self.edit_room(room, capacity=10)
            self.assertLess(clock.monotonic() - started, 3)
            holder.rollback()
        self.assertEqual((response.status_code, response.json()["detail"]), (503, BUSY_DETAIL))
        self.assertEqual(self.saved_room(room)[1], 30)

    def test_preference_write_returns_busy_when_the_lock_wait_expires_postgres(self):
        item, room = self.new_class("Closed write no wait"), self.new_room("Closed no wait room")
        with Session(self.engine) as holder, ThreadPoolExecutor(max_workers=1) as pool:
            holder.scalar(select(EnglishClass.id).where(EnglishClass.id == uuid.UUID(item["id"])).with_for_update())
            def request():
                with TestClient(app) as client:
                    return self.prefer(item, room, client)
            response = pool.submit(request).result(timeout=3)
            self.assertEqual(response.status_code, 410, response.text)
            holder.rollback()
        self.assertEqual(self.allocations(item), [])
