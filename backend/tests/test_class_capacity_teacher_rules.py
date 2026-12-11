import time as clock
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone
from threading import Barrier
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import func, select, text, update
from sqlalchemy.orm import Session

from test_scheduling_rules import FRI, MON, NEXT_MON, NEXT_WED, WED, moment
from test_session_room_changes import RoomChangeBase

from app.api import classes as classes_api
from app.main import app
from app.models.class_session import ClassSession
from app.models.english_class import EnglishClass
from app.models.room import Room
from app.models.teacher_assignment import TeacherAssignment
from app.services import scheduling_rules


CLASS_FIELDS = ("name", "course_id", "min_students", "max_students", "study_pattern", "shift_code",
                "start_date", "end_date", "status")


def month_start(month):
    return date(2030, month, 1)


def month_end(month):
    return date(2030, month, 28)


class ClassRulesBase(RoomChangeBase):
    def class_body(self, item, **changes):
        return {**{field: item[field] for field in CLASS_FIELDS}, **changes}

    def update_class(self, item, client=None, **changes):
        return (client or self.client).put(f"/admin/classes/{item['id']}", headers=self.headers,
                                           json=self.class_body(item, **changes))

    def change_dates(self, item, start, end, client=None):
        return self.update_class(item, client=client, start_date=start.isoformat() if start else None,
                                 end_date=end.isoformat() if end else None)

    def saved_class(self, item):
        with Session(self.engine) as db:
            row = db.get(EnglishClass, uuid.UUID(item["id"]))
            return {"name": row.name, "max_students": row.max_students, "start_date": row.start_date, "end_date": row.end_date}

    def saved_dates(self, item):
        saved = self.saved_class(item)
        return saved["start_date"], saved["end_date"]

    def update_without(self, item, *omitted, **changes):
        body = {key: value for key, value in self.class_body(item, **changes).items() if key not in omitted}
        return self.client.put(f"/admin/classes/{item['id']}", headers=self.headers, json=body)

    def set_room_capacity(self, room, capacity):
        with Session(self.engine) as db:
            db.execute(update(Room).where(Room.id == uuid.UUID(room["id"])).values(capacity=capacity))
            db.commit()

    def mark_completed(self, session):
        with Session(self.engine) as db:
            db.execute(update(ClassSession).where(ClassSession.id == uuid.UUID(session["id"])).values(
                status="completed", confirmed_at=datetime.now(timezone.utc), confirmed_by=self.admin.id,
            ))
            db.commit()

    def assign(self, item, teacher, client=None):
        return (client or self.client).post("/admin/teacher-assignments", headers=self.headers,
                                            json={"class_id": item["id"], "teacher_id": str(teacher.id)})

    def assigned(self, item, teacher):
        response = self.assign(item, teacher)
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()

    def legacy_assignment(self, item, teacher):
        with Session(self.engine) as db:
            db.add(TeacherAssignment(teacher_id=teacher.id, class_id=uuid.UUID(item["id"]), status="active",
                                     study_pattern=item["study_pattern"], shift_code=item["shift_code"]))
            db.commit()

    def active_assignments(self, teacher):
        with Session(self.engine) as db:
            return db.scalar(select(func.count()).select_from(TeacherAssignment).where(
                TeacherAssignment.teacher_id == teacher.id, TeacherAssignment.status == "active",
            ))


class ClassCapacityTests(ClassRulesBase):
    def test_increase_is_allowed_when_every_scheduled_room_fits(self):
        item = self.new_class("Fits")
        self.booked(item, self.new_room("Fit one", capacity=25), MON)
        self.booked(item, self.new_room("Fit two", capacity=30), WED)
        response = self.update_class(item, max_students=25)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(self.saved_class(item)["max_students"], 25)

    def test_one_small_room_rejects_the_increase_without_saving(self):
        item = self.new_class("A1")
        p101, p102 = self.new_room("P101", capacity=20), self.new_room("P102", capacity=30)
        first, second = self.booked(item, p101, MON), self.booked(item, p102, WED)
        response = self.update_class(item, max_students=25)
        self.assert_rejected(response, "25", "P101 (20 chỗ)", "đổi phòng")
        self.assertNotIn("P102", response.json()["detail"])
        self.assertEqual((self.saved_class(item)["max_students"], self.saved_class(item)["name"]), (20, item["name"]))
        self.assertEqual((self.stored_room(first), self.stored_room(second)), (p101["id"], p102["id"]))

    def test_every_small_room_is_named(self):
        item = self.new_class("Many rooms")
        for name, capacity, day in (("Small A", 21, MON), ("Small B", 22, WED), ("Large C", 30, FRI)):
            self.booked(item, self.new_room(name, capacity=capacity), day)
        response = self.update_class(item, max_students=25)
        self.assert_rejected(response, "Small A (21 chỗ)", "Small B (22 chỗ)")
        self.assertNotIn("Large C", response.json()["detail"])

    def test_capacity_equal_to_the_new_limit_is_enough(self):
        item = self.new_class("Exact limit")
        self.booked(item, self.new_room("Exact room", capacity=25), MON)
        self.assertEqual(self.update_class(item, max_students=25).status_code, 200)

    def test_decrease_is_not_blocked_by_a_small_room(self):
        item = self.new_class("Decrease")
        room = self.new_room("Shrunk room")
        self.booked(item, room, MON)
        self.set_room_capacity(room, 10)
        self.assertEqual(self.update_class(item, max_students=15).status_code, 200)

    def test_edit_without_increase_is_not_blocked_by_old_data(self):
        item = self.new_class("Old data")
        room = self.new_room("Old small room")
        self.booked(item, room, MON)
        self.set_room_capacity(room, 10)
        self.assertEqual(self.update_class(item, max_students=item["max_students"]).status_code, 200)
        self.assertEqual(self.update_class(item, name="Đổi tên").status_code, 409)

    def test_cancelled_and_completed_sessions_are_ignored(self):
        item = self.new_class("Finished sessions")
        small = self.new_room("Finished small", capacity=20)
        self.cancelled(item, small, MON)
        self.mark_completed(self.booked(item, small, WED))
        self.assertEqual(self.update_class(item, max_students=25).status_code, 200)

    def test_overdue_scheduled_session_is_still_checked(self):
        item = self.new_class("Overdue")
        self.booked(item, self.new_room("Overdue room", capacity=20), MON)
        self.clock.return_value = moment(FRI, 12)
        self.assert_rejected(self.update_class(item, max_students=25), "Overdue room (20 chỗ)")

    def test_scheduled_makeup_session_is_checked(self):
        item = self.new_class("Makeup room")
        large, small = self.new_room("Makeup large"), self.new_room("Makeup small", capacity=20)
        session = self.cancelled(item, large, MON)
        self.assertEqual(self.makeup(session, small, WED).status_code, 201)
        self.assert_rejected(self.update_class(item, max_students=25), "Makeup small (20 chỗ)")

    def test_increase_succeeds_after_moving_the_session(self):
        item = self.new_class("Move first")
        small, large = self.new_room("Move small", capacity=20), self.new_room("Move large")
        session = self.booked(item, small, MON)
        self.assertEqual(self.update_class(item, max_students=25).status_code, 409)
        self.assertEqual(self.change(session, large).status_code, 200)
        self.assertEqual(self.update_class(item, max_students=25).status_code, 200)

    def test_real_session_room_decides_not_the_preferred_room(self):
        item = self.new_class("Preferred room")
        preferred, small = self.new_room("Preferred large"), self.new_room("Real small", capacity=20)
        self.client.post("/admin/room-allocations", headers=self.headers,
                         json={"class_id": item["id"], "room_id": preferred["id"]})
        self.booked(item, small, MON)
        self.assert_rejected(self.update_class(item, max_students=25), "Real small (20 chỗ)")

    def test_rooms_are_locked_in_ascending_order(self):
        item = self.new_class("Lock order")
        rooms = [self.new_room(f"Lock {index}") for index in range(3)]
        for room, day in zip(rooms, (MON, WED, FRI)):
            self.booked(item, room, day)
        calls = []
        real_lock = scheduling_rules.lock_room

        def recording_lock(db, room_id):
            calls.append(room_id)
            return real_lock(db, room_id)

        with patch.object(classes_api, "lock_room", recording_lock):
            self.assertEqual(self.update_class(item, max_students=25).status_code, 200)
        self.assertEqual(calls, sorted(uuid.UUID(room["id"]) for room in rooms))

    def test_room_capacity_is_read_again_when_locked(self):
        item = self.new_class("Fresh capacity")
        room = self.new_room("Fresh room")
        self.booked(item, room, MON)
        real_lock = scheduling_rules.lock_room
        loaded = []

        def racing_lock(db, room_id):
            loaded.append(db.get(Room, room_id))
            self.set_room_capacity(room, 22)
            return real_lock(db, room_id)

        with patch.object(classes_api, "lock_room", racing_lock):
            self.assert_rejected(self.update_class(item, max_students=25), "Fresh room (22 chỗ)")


class ClassDateRangeTests(ClassRulesBase):
    def test_range_can_be_extended_while_sessions_are_scheduled(self):
        item = self.new_class("Extend", start=MON, end=FRI)
        room = self.new_room("Extend room")
        session = self.booked(item, room, WED)
        before = self.stored(session)
        self.assertEqual(self.change_dates(item, MON, NEXT_WED).status_code, 200)
        self.assertEqual(self.saved_class(item)["end_date"], NEXT_WED)
        self.assertEqual(self.stored(session), before)
        self.booked(item, room, NEXT_MON)

    def test_range_can_shrink_when_scheduled_sessions_stay_inside(self):
        item = self.new_class("Fixed start", start=MON, end=FRI)
        session = self.booked(item, self.new_room("Inside range"), WED)
        self.assertEqual(self.change_dates(item, WED, FRI).status_code, 409)
        self.assertEqual(self.saved_dates(item), (MON, FRI))
        self.assertEqual(self.stored(session)["session_date"], WED)

    def test_range_cannot_leave_a_regular_session_outside(self):
        item = self.new_class("Shrink outside", start=MON, end=FRI)
        session = self.booked(item, self.new_room("Shrink outside room"), FRI)
        before = self.stored(session)
        self.assert_rejected(self.change_dates(item, MON, WED), "1 buổi chính khóa", "11/01/2030")
        self.assertEqual((self.saved_class(item)["start_date"], self.saved_class(item)["end_date"]), (MON, FRI))
        self.assertEqual(self.stored(session), before)

    def test_overdue_scheduled_session_is_protected(self):
        item = self.new_class("Overdue range", start=MON, end=FRI)
        self.booked(item, self.new_room("Overdue range room"), MON)
        self.clock.return_value = moment(FRI, 12)
        self.assert_rejected(self.change_dates(item, WED, FRI), "Ngày bắt đầu giảng dạy")

    def test_makeup_session_may_stay_outside(self):
        item = self.new_class("Makeup range", start=MON, end=NEXT_WED)
        room = self.new_room("Makeup range room")
        session = self.cancelled(item, room, WED)
        self.assertEqual(self.makeup(session, room, NEXT_WED).status_code, 201)
        self.assertEqual(self.change_dates(item, MON, FRI).status_code, 200)

    def test_cancelled_and_completed_sessions_do_not_block(self):
        item = self.new_class("Finished range", start=MON, end=NEXT_WED)
        room = self.new_room("Finished range room")
        self.cancelled(item, room, NEXT_MON)
        self.mark_completed(self.booked(item, room, NEXT_WED))
        self.assertEqual(self.change_dates(item, MON, FRI).status_code, 200)

    def test_old_session_already_outside_is_not_forced_to_become_valid(self):
        item = self.new_class("Historical outside", start=MON, end=FRI)
        room = self.new_room("Historical outside room")
        session = self.direct_session(item, room, NEXT_MON)
        before = self.stored(session)
        self.assertEqual(self.change_dates(item, WED, FRI).status_code, 409)
        self.assertEqual(self.saved_dates(item), (MON, FRI))
        self.assertEqual(self.stored(session), before)

    def test_old_outside_session_does_not_allow_new_sessions_outside(self):
        item = self.new_class("Outside booking", start=MON, end=FRI)
        room = self.new_room("Outside booking room")
        self.direct_session(item, room, NEXT_WED)
        self.assert_rejected(self.plan((item, room, NEXT_MON)), "nằm ngoài thời gian")
        self.assertEqual(self.live_sessions(item), 1)

    def test_old_outside_session_does_not_protect_a_valid_session_from_the_rule(self):
        item = self.new_class("Outside and valid", start=MON, end=FRI)
        room = self.new_room("Outside and valid room")
        valid = self.booked(item, room, FRI)
        old = self.direct_session(item, room, NEXT_WED)
        before = self.stored(valid), self.stored(old)
        self.assert_rejected(self.change_dates(item, MON, WED), "1 buổi chính khóa", "11/01/2030")
        self.assertEqual(self.saved_dates(item), (MON, FRI))
        self.assertEqual((self.stored(valid), self.stored(old)), before)

    def test_old_outside_session_does_not_bypass_the_teacher_rule(self):
        item = self.new_class("Outside teacher", start=MON, end=WED)
        other = self.new_class("Outside other", start=NEXT_MON, end=NEXT_WED, teacher=False)
        self.assigned(other, self.teachers[item["id"]][0])
        self.direct_session(item, self.new_room("Outside teacher room"), FRI)
        self.assert_rejected(self.change_dates(item, MON, NEXT_MON), "Outside other", "giao nhau")
        self.assertEqual(self.saved_dates(item), (MON, WED))

    def test_first_range_must_contain_scheduled_sessions(self):
        item = self.new_class("First range")
        self.booked(item, self.new_room("First range room"), FRI)
        self.assert_rejected(self.change_dates(item, MON, WED), "buổi chính khóa")
        self.assertEqual(self.change_dates(item, MON, FRI).status_code, 200)

    def test_omitted_dates_keep_the_current_range(self):
        item = self.new_class("Omitted dates", start=MON, end=FRI)
        response = self.update_without(item, "start_date", "end_date", max_students=21)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(self.saved_dates(item), (MON, FRI))

    def test_one_omitted_date_keeps_its_stored_value(self):
        item = self.new_class("Omitted end", start=MON, end=FRI)
        self.assertEqual(self.update_without(item, "end_date", start_date=WED.isoformat()).status_code, 409)
        self.assertEqual(self.saved_dates(item), (MON, FRI))
        self.assertEqual(self.update_without(item, "start_date", end_date=NEXT_MON.isoformat()).status_code, 200)
        self.assertEqual(self.saved_dates(item), (MON, NEXT_MON))

    def test_merged_dates_must_stay_in_order(self):
        item = self.new_class("Merged order", start=MON, end=WED)
        response = self.update_without(item, "end_date", start_date=FRI.isoformat())
        self.assertEqual(response.status_code, 422, response.text)
        self.assertIsInstance(response.json()["detail"], str)
        self.assertEqual(self.saved_dates(item), (MON, WED))

    def test_timetable_change_is_still_blocked_by_scheduled_sessions(self):
        item = self.new_class("Timetable locked", start=MON, end=FRI)
        self.booked(item, self.new_room("Timetable room"), WED)
        self.assertEqual(self.update_class(item, study_pattern="357").status_code, 409)
        self.assertEqual(self.update_class(item, shift_code="evening_2").status_code, 409)

    def test_progress_and_session_target_are_unchanged(self):
        item = self.new_class("Progress range", start=MON, end=FRI, total_sessions=5)
        self.booked(item, self.new_room("Progress room"), WED)
        before = self.progress(item)
        self.assertEqual(self.change_dates(item, MON, NEXT_WED).status_code, 200)
        self.assertEqual(self.progress(item), before)


class ClassDateRemovalTests(ClassRulesBase):
    def scheduled_class(self, name):
        item = self.new_class(name, start=MON, end=FRI)
        return item, self.booked(item, self.new_room(f"{name} room"), WED)

    def assert_dates_kept(self, response, item, session):
        before = self.stored(session)
        self.assert_rejected(response, "xóa ngày bắt đầu hoặc ngày kết thúc")
        self.assertEqual(self.saved_dates(item), (MON, FRI))
        self.assertEqual(self.stored(session), before)

    def test_start_date_cannot_be_removed_with_a_scheduled_session(self):
        item, session = self.scheduled_class("Remove start")
        self.assert_dates_kept(self.update_class(item, start_date=None), item, session)

    def test_end_date_cannot_be_removed_with_a_scheduled_session(self):
        item, session = self.scheduled_class("Remove end")
        self.assert_dates_kept(self.update_class(item, end_date=None), item, session)

    def test_both_dates_cannot_be_removed_with_a_scheduled_session(self):
        item, session = self.scheduled_class("Remove both")
        self.assert_dates_kept(self.change_dates(item, None, None), item, session)

    def test_null_date_with_the_other_field_omitted_is_a_removal(self):
        item, session = self.scheduled_class("Remove one sent")
        self.assert_dates_kept(self.update_without(item, "end_date", start_date=None), item, session)
        self.assert_dates_kept(self.update_without(item, "start_date", end_date=None), item, session)

    def test_overdue_scheduled_session_blocks_removal(self):
        item, session = self.scheduled_class("Remove overdue")
        self.clock.return_value = moment(NEXT_MON, 12)
        self.assert_dates_kept(self.change_dates(item, None, None), item, session)

    def test_scheduled_makeup_session_blocks_removal(self):
        item = self.new_class("Remove makeup", start=MON, end=FRI)
        room = self.new_room("Remove makeup room")
        self.assertEqual(self.makeup(self.cancelled(item, room, MON), room, NEXT_WED).status_code, 201)
        self.assert_rejected(self.change_dates(item, None, None), "xóa ngày bắt đầu hoặc ngày kết thúc")
        self.assertEqual(self.saved_dates(item), (MON, FRI))

    def test_finished_sessions_do_not_block_removal(self):
        item = self.new_class("Finished fixed dates", start=MON, end=FRI)
        room = self.new_room("Finished fixed dates room")
        cancelled = self.cancelled(item, room, MON)
        self.mark_completed(self.booked(item, room, WED))
        self.assertEqual(self.change_dates(item, None, None).status_code, 409)
        self.assertEqual(self.saved_dates(item), (MON, FRI))
        self.assertEqual(self.stored(cancelled)["status"], "cancelled")

    def test_dates_can_be_removed_without_scheduled_sessions(self):
        item = self.new_class("Fixed dates", start=MON, end=FRI)
        self.assertEqual(self.change_dates(item, None, None).status_code, 409)
        self.assertEqual(self.saved_dates(item), (MON, FRI))

    def test_one_date_alone_is_rejected_without_scheduled_sessions(self):
        item = self.new_class("Remove half", start=MON, end=FRI)
        for response in (self.update_class(item, start_date=None), self.update_without(item, "start_date", end_date=None),
                         self.update_without(item, "end_date", start_date=None)):
            self.assertEqual(response.status_code, 422, response.text)
            self.assertIsInstance(response.json()["detail"], str)
            self.assertEqual(self.saved_dates(item), (MON, FRI))

    def test_class_without_dates_cannot_receive_only_one_date(self):
        item = self.new_class("Half first", teacher=False)
        self.assertEqual(self.update_class(item, start_date=MON.isoformat()).status_code, 422)
        self.assertEqual(self.saved_dates(item), (None, None))

    def test_new_class_still_needs_both_dates(self):
        item = self.new_class("Half create")
        body = self.class_body(item, name="Half create copy", start_date=MON.isoformat(), end_date=None)
        self.assertEqual(self.client.post("/admin/classes", headers=self.headers, json=body).status_code, 422)

    def test_class_without_dates_keeps_scheduling_and_receives_no_dates(self):
        item = self.new_class("No dates legacy")
        with Session(self.engine) as db:
            saved = db.get(EnglishClass, uuid.UUID(item["id"]))
            saved.start_date = saved.end_date = None
            db.commit()
        item["start_date"] = item["end_date"] = None
        response = self.update_class(item, max_students=item["max_students"])
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(self.saved_dates(item), (None, None))
        self.assertEqual(self.plan((item, self.new_room("No dates room"), MON)).status_code, 409)
        self.assertEqual(self.live_sessions(item), 0)


class TeacherScheduleConflictTests(ClassRulesBase):
    def setUp(self):
        super().setUp()
        self.teacher = self.add_user("teacher", "active")

    def dated(self, name, first_month, last_month, **changes):
        return self.new_class(name, start=month_start(first_month), end=month_end(last_month), teacher=False, **changes)

    def test_overlapping_classes_cannot_share_a_teacher(self):
        first, separate = self.dated("A1", 1, 3), self.dated("A2", 4, 6)
        # Only A1 overlaps, so the expected conflicting class is deterministic.
        overlapping = self.dated("A3", 2, 3)
        self.assigned(first, self.teacher)
        self.assigned(separate, self.teacher)
        self.assert_rejected(self.assign(overlapping, self.teacher), "A1", "giao nhau")
        self.assertEqual(self.active_assignments(self.teacher), 2)

    def test_date_boundaries_are_inclusive(self):
        self.assigned(self.new_class("Base", start=date(2030, 1, 1), end=date(2030, 1, 31), teacher=False), self.teacher)
        same_day = self.new_class("Same day", start=date(2030, 1, 31), end=date(2030, 2, 28), teacher=False)
        next_day = self.new_class("Next day", start=date(2030, 2, 1), end=date(2030, 2, 28), teacher=False)
        self.assert_rejected(self.assign(same_day, self.teacher), "giao nhau")
        self.assigned(next_day, self.teacher)

    def test_other_shift_or_pattern_can_share_a_teacher(self):
        self.assigned(self.dated("Base timetable", 1, 3), self.teacher)
        self.assigned(self.dated("Other shift", 1, 3, shift="evening_2"), self.teacher)
        self.assigned(self.dated("Other pattern", 1, 3, pattern="357"), self.teacher)

    def test_another_teacher_can_take_the_overlapping_class(self):
        self.assigned(self.dated("Owner", 1, 3), self.teacher)
        self.assigned(self.dated("Other teacher", 1, 3), self.add_user("teacher", "active"))

    def test_missing_dates_are_treated_as_a_possible_conflict(self):
        self.assigned(self.dated("Known dates", 1, 3), self.teacher)
        no_dates = self.new_class("No dates", teacher=False)
        self.assert_rejected(self.assign(no_dates, self.teacher), "Known dates", "nhập đủ ngày")
        other = self.add_user("teacher", "active")
        self.assigned(self.new_class("First unknown", teacher=False), other)
        self.assert_rejected(self.assign(self.dated("Later known", 7, 9), other), "First unknown", "nhập đủ ngày")
        self.assert_rejected(self.assign(self.new_class("Second unknown", teacher=False), other), "nhập đủ ngày")

    def test_missing_dates_do_not_matter_for_a_different_timetable(self):
        self.assigned(self.new_class("Unknown one", teacher=False), self.teacher)
        self.assigned(self.new_class("Unknown two", shift="evening_2", teacher=False), self.teacher)

    def test_cancelled_assignment_and_completed_class_do_not_conflict(self):
        cancelled_class, finished = self.dated("Cancelled owner", 1, 3), self.dated("Finished owner", 1, 3, shift="evening_2")
        assignment = self.assigned(cancelled_class, self.teacher)
        self.assertEqual(self.client.post(f"/admin/teacher-assignments/{assignment['id']}/cancel", headers=self.headers).status_code, 200)
        self.assigned(self.dated("After cancel", 1, 3), self.teacher)
        self.assigned(finished, self.teacher)
        with Session(self.engine) as db:
            db.get(EnglishClass, uuid.UUID(finished["id"])).status = "completed"
            db.commit()
        self.assigned(self.dated("After finish", 1, 3, shift="evening_2"), self.teacher)

    def test_changing_to_a_busy_teacher_keeps_the_current_assignment(self):
        self.assigned(self.dated("Busy owner", 1, 3), self.teacher)
        current_teacher = self.add_user("teacher", "active")
        assignment = self.assigned(self.dated("Current class", 2, 4), current_teacher)
        response = self.client.put(f"/admin/teacher-assignments/{assignment['id']}", headers=self.headers,
                                   json={"teacher_id": str(self.teacher.id)})
        self.assert_rejected(response, "Busy owner")
        self.assertEqual((self.active_assignments(current_teacher), self.active_assignments(self.teacher)), (1, 1))

    def test_changing_to_a_free_teacher_keeps_history(self):
        item = self.dated("History class", 1, 3)
        assignment = self.assigned(item, self.teacher)
        replacement = self.add_user("teacher", "active")
        response = self.client.put(f"/admin/teacher-assignments/{assignment['id']}", headers=self.headers,
                                   json={"teacher_id": str(replacement.id)})
        self.assertEqual(response.status_code, 200, response.text)
        rows = self.client.get("/admin/teacher-assignments", headers=self.headers, params={"class_id": item["id"]}).json()["items"]
        self.assertEqual(sorted(row["status"] for row in rows), ["active", "cancelled"])

    def test_saving_the_same_teacher_ignores_an_old_conflict(self):
        first, second = self.dated("Old first", 1, 3), self.dated("Old second", 2, 4)
        self.legacy_assignment(first, self.teacher)
        self.legacy_assignment(second, self.teacher)
        row = self.client.get("/admin/teacher-assignments", headers=self.headers, params={"class_id": second["id"]}).json()["items"][0]
        response = self.client.put(f"/admin/teacher-assignments/{row['id']}", headers=self.headers,
                                   json={"teacher_id": str(self.teacher.id)})
        self.assertEqual(response.status_code, 200, response.text)

    def test_date_change_cannot_create_a_teacher_conflict(self):
        first, second = self.dated("Date first", 1, 2), self.dated("Date second", 4, 5)
        self.assigned(first, self.teacher)
        self.assigned(second, self.teacher)
        self.assert_rejected(self.change_dates(first, month_start(1), month_end(4)), "Date second", "giao nhau")
        self.assertEqual(self.saved_class(first)["end_date"], month_end(2))
        self.assertEqual(self.change_dates(first, month_start(1), month_end(3)).status_code, 200)

    def test_removing_dates_cannot_hide_a_teacher_conflict(self):
        first, second = self.dated("Remove first", 1, 2), self.dated("Remove second", 4, 5)
        self.assigned(first, self.teacher)
        self.assigned(second, self.teacher)
        self.assert_rejected(self.change_dates(first, None, None), "nhập đủ ngày")

    def test_date_change_can_resolve_an_old_conflict(self):
        first, second = self.dated("Resolve first", 1, 3), self.dated("Resolve second", 2, 4)
        self.legacy_assignment(first, self.teacher)
        self.legacy_assignment(second, self.teacher)
        self.assertEqual(self.change_dates(second, month_start(5), month_end(6)).status_code, 200)

    def test_date_change_cannot_keep_an_old_conflict(self):
        first, second = self.dated("Keep first", 1, 3), self.dated("Keep second", 2, 4)
        self.legacy_assignment(first, self.teacher)
        self.legacy_assignment(second, self.teacher)
        self.assert_rejected(self.change_dates(second, month_start(3), month_end(5)), "giao nhau")

    def test_unrelated_edit_is_not_blocked_by_an_old_conflict(self):
        first, second = self.dated("Rename first", 1, 3), self.dated("Rename second", 2, 4)
        self.legacy_assignment(first, self.teacher)
        self.legacy_assignment(second, self.teacher)
        self.assertEqual(self.update_class(second, max_students=second["max_students"]).status_code, 200)
        self.assertEqual(self.update_class(second, name="Đổi tên lớp").status_code, 409)

    def test_date_change_without_a_teacher_is_not_checked(self):
        self.assigned(self.dated("Teacher owner", 1, 3), self.teacher)
        self.assertEqual(self.change_dates(self.dated("No teacher", 4, 5), month_start(1), month_end(3)).status_code, 200)


class ClassRulesPostgresTests(ClassRulesBase):
    def setUp(self):
        if not self.postgres:
            self.skipTest("PostgreSQL required")
        super().setUp()
        self.teacher = self.add_user("teacher", "active")

    def parallel(self, *calls):
        barrier = Barrier(len(calls))

        def run(call):
            with TestClient(app) as client:
                barrier.wait(timeout=10)
                return call(client)

        with ThreadPoolExecutor(max_workers=len(calls)) as pool:
            return list(pool.map(run, calls))

    def assert_one_success(self, responses):
        self.assertEqual(sum(response.status_code in (200, 201) for response in responses), 1, [response.text for response in responses])
        self.assertEqual(sum(response.status_code == 409 for response in responses), 1, [response.text for response in responses])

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

    def test_two_admins_cannot_give_one_teacher_overlapping_classes_postgres(self):
        first = self.new_class("Assign one", start=month_start(1), end=month_end(3), teacher=False)
        second = self.new_class("Assign two", start=month_start(2), end=month_end(4), teacher=False)
        responses = self.parallel(lambda client: self.assign(first, self.teacher, client),
                                  lambda client: self.assign(second, self.teacher, client))
        self.assert_one_success(responses)
        self.assertEqual(self.active_assignments(self.teacher), 1)

    def test_increase_and_capacity_reduction_cannot_both_win_postgres(self):
        item = self.new_class("Capacity race")
        room = self.new_room("Capacity race room")
        self.booked(item, room, MON)
        responses = self.parallel(
            lambda client: self.update_class(item, client=client, max_students=25),
            lambda client: client.put(f"/admin/rooms/{room['id']}", headers=self.headers,
                                      json={"name": room["name"], "capacity": 22, "status": "active"}),
        )
        self.assert_one_success(responses)
        with Session(self.engine) as db:
            self.assertGreaterEqual(db.get(Room, uuid.UUID(room["id"])).capacity, self.saved_class(item)["max_students"])

    def test_increase_and_room_change_cannot_both_win_postgres(self):
        item = self.new_class("Move race")
        large, small = self.new_room("Move race large"), self.new_room("Move race small", capacity=20)
        session = self.booked(item, large, MON)
        responses = self.parallel(lambda client: self.update_class(item, client=client, max_students=25),
                                  lambda client: self.change(session, small, client=client))
        self.assert_one_success(responses)
        moved = self.stored_room(session) == small["id"]
        self.assertEqual(self.saved_class(item)["max_students"], 20 if moved else 25)

    def test_increase_and_new_booking_cannot_both_win_postgres(self):
        item = self.new_class("Booking race")
        small = self.new_room("Booking race small", capacity=20)
        responses = self.parallel(lambda client: self.update_class(item, client=client, max_students=25),
                                  lambda client: self.plan((item, small, MON), client=client))
        self.assert_one_success(responses)
        self.assertEqual(self.saved_class(item)["max_students"], 20 if self.live_sessions(item) else 25)

    def test_date_change_and_assignment_cannot_both_win_postgres(self):
        owner = self.new_class("Range owner", start=month_start(1), end=month_end(2), teacher=False)
        other = self.new_class("Range other", start=month_start(3), end=month_end(4), teacher=False)
        self.assigned(owner, self.teacher)
        responses = self.parallel(lambda client: self.change_dates(owner, month_start(1), month_end(3), client),
                                  lambda client: self.assign(other, self.teacher, client))
        self.assert_one_success(responses)

    def test_two_date_changes_cannot_create_a_conflict_postgres(self):
        first = self.new_class("Window one", start=month_start(1), end=month_end(2), teacher=False)
        second = self.new_class("Window two", start=month_start(4), end=month_end(5), teacher=False)
        self.assigned(first, self.teacher)
        self.assigned(second, self.teacher)
        responses = self.parallel(lambda client: self.change_dates(first, month_start(1), month_end(3), client),
                                  lambda client: self.change_dates(second, month_start(3), month_end(5), client))
        self.assert_one_success(responses)

    def test_increases_sharing_rooms_do_not_deadlock_postgres(self):
        first, second = self.new_class("Shared rooms one"), self.new_class("Shared rooms two")
        room_one, room_two = self.new_room("Shared one", capacity=40), self.new_room("Shared two", capacity=40)
        self.booked(first, room_one, MON)
        self.booked(first, room_two, WED)
        self.booked(second, room_two, MON)
        self.booked(second, room_one, WED)
        for limit in range(21, 27):
            responses = self.parallel(lambda client: self.update_class(first, client=client, max_students=limit),
                                      lambda client: self.update_class(second, client=client, max_students=limit))
            self.assertEqual([response.status_code for response in responses], [200, 200], [response.text for response in responses])

    def test_waiting_increase_uses_capacity_committed_by_lock_holder_postgres(self):
        item = self.new_class("Waiting increase")
        room = self.new_room("Waiting increase room")
        self.booked(item, room, MON)
        room_id = uuid.UUID(room["id"])

        def request():
            with TestClient(app) as client:
                return self.update_class(item, client=client, max_students=25)

        with Session(self.engine) as holder, ThreadPoolExecutor(max_workers=1) as pool:
            holder.scalar(select(Room.id).where(Room.id == room_id).with_for_update())
            holder.execute(update(Room).where(Room.id == room_id).values(capacity=22))
            pending = pool.submit(request)
            self.wait_for_lock_waiter()
            holder.commit()
            response = pending.result(timeout=10)
        self.assert_rejected(response, "(22 chỗ)")
        self.assertEqual(self.saved_class(item)["max_students"], 20)

    def test_lock_timeout_returns_safe_busy_error_postgres(self):
        item = self.new_class("Timeout increase")
        room = self.new_room("Timeout increase room")
        self.booked(item, room, MON)
        with patch.object(scheduling_rules, "SCHEDULE_LOCK_TIMEOUT", "150ms"), Session(self.engine) as holder:
            holder.scalar(select(Room.id).where(Room.id == uuid.UUID(room["id"])).with_for_update())
            started = clock.monotonic()
            response = self.update_class(item, max_students=25)
            self.assertLess(clock.monotonic() - started, 3)
            holder.rollback()
        self.assertEqual((response.status_code, response.json()["detail"]), (503, "Khong the luu lop hoc luc nay, vui long thu lai"))
        self.assertEqual(self.saved_class(item)["max_students"], 20)

    def test_date_removal_sees_a_session_committed_while_waiting_postgres(self):
        item = self.new_class("Removal wait", start=MON, end=FRI)
        room = self.new_room("Removal wait room")
        teacher, assignment = self.teachers[item["id"]]
        start, end = scheduling_rules.SHIFT_TIMES["evening_1"]

        def request():
            with TestClient(app) as client:
                return self.change_dates(item, None, None, client)

        with Session(self.engine) as holder, ThreadPoolExecutor(max_workers=1) as pool:
            holder.scalar(select(EnglishClass.id).where(EnglishClass.id == uuid.UUID(item["id"])).with_for_update())
            holder.add(ClassSession(class_id=uuid.UUID(item["id"]), teacher_assignment_id=uuid.UUID(assignment["id"]),
                                    teacher_id=teacher.id, room_id=uuid.UUID(room["id"]), session_date=WED,
                                    shift_code="evening_1", start_time=start, end_time=end, status="scheduled"))
            holder.flush()
            pending = pool.submit(request)
            self.wait_for_lock_waiter()
            holder.commit()
            response = pending.result(timeout=10)
        self.assert_rejected(response, "xóa ngày bắt đầu hoặc ngày kết thúc")
        self.assertEqual(self.saved_dates(item), (MON, FRI))

    def test_date_removal_and_booking_leave_a_consistent_class_postgres(self):
        item = self.new_class("Removal race", start=MON, end=FRI)
        room = self.new_room("Removal race room")
        removal, booking = self.parallel(lambda client: self.change_dates(item, None, None, client),
                                         lambda client: self.plan((item, room, MON), client=client))
        self.assertEqual(booking.status_code, 201, booking.text)
        self.assertIn(removal.status_code, (200, 409), removal.text)
        self.assertEqual(self.saved_dates(item), (None, None) if removal.status_code == 200 else (MON, FRI))
