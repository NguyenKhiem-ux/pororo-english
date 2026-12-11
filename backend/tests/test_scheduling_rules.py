import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, time, timedelta
from threading import Barrier

from fastapi.testclient import TestClient
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from test_courses import CourseTestCase

from app.main import app
from app.models.attendance import Attendance
from app.models.class_session import ClassSession
from app.models.english_class import EnglishClass
from app.models.teacher_assignment import TeacherAssignment
from app.services.session_lifecycle import LOCAL_TIMEZONE


MON, TUE, WED, THU, FRI, SAT, SUN = (date(2030, 1, 7 + offset) for offset in range(7))
NEXT_MON = date(2030, 1, 14)
NEXT_WED = date(2030, 1, 16)
NOON = datetime(2030, 1, 7, 12, tzinfo=LOCAL_TIMEZONE)


def moment(day, hour, minute=0, second=0):
    return datetime.combine(day, time(hour, minute, second), LOCAL_TIMEZONE)


class SchedulingRulesBase(CourseTestCase):
    def setUp(self):
        super().setUp()
        patcher = self.scheduling_clock(NOON)
        self.clock = patcher.start()
        self.addCleanup(patcher.stop)
        self.consultant = self.add_user("consultant", "active")
        self.consultant_headers = self.auth(self.consultant)
        self.teachers = {}

    def new_class(self, name, pattern="246", shift="evening_1", total_sessions=12, max_students=20,
                  start=None, end=None, teacher=True):
        course = self.create(name=f"Course {name}", total_sessions=total_sessions)
        item = self.class_fixture(course, max_students=max_students, study_pattern=pattern, shift_code=shift)
        self.class_names = {**getattr(self, "class_names", {}), name: item["name"]}
        if teacher:
            self.teachers[item["id"]] = self.assign_teacher(item)
            item = self.start_class_fixture(item, MON)
        if start is not None:
            # Historical date ranges remain valid test inputs for the existing date/conflict policies.
            with Session(self.engine) as db:
                saved = db.get(EnglishClass, uuid.UUID(item["id"]))
                saved.start_date, saved.end_date = start, end
                db.commit()
            item = {**item, "start_date": start.isoformat(), "end_date": end.isoformat()}
        return item

    def new_room(self, name, capacity=30, status="active"):
        response = self.client.post("/admin/rooms", headers=self.headers,
                                    json={"name": name, "capacity": capacity, "status": status})
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()

    def unassigned_class(self, name):
        item = self.new_class(name, teacher=False)
        with Session(self.engine) as db:
            saved = db.get(EnglishClass, uuid.UUID(item["id"]))
            saved.status, saved.start_date, saved.end_date = "ongoing", MON, FRI
            db.commit()
        return item

    def share_teacher(self, item, owner):
        with Session(self.engine) as db:
            db.execute(update(TeacherAssignment).where(TeacherAssignment.class_id == uuid.UUID(item["id"]))
                       .values(teacher_id=self.teachers[owner["id"]][0].id))
            db.commit()

    def plan(self, *slots, client=None, headers=None):
        first_day = slots[0][2]
        return (client or self.client).post("/scheduling/week", headers=headers or self.consultant_headers, json={
            "week_start": (first_day - timedelta(days=first_day.weekday())).isoformat(),
            "items": [{"class_id": slot[0]["id"], "room_id": slot[1]["id"], "session_date": slot[2].isoformat(),
                       "shift_code": slot[3] if len(slot) > 3 else slot[0]["shift_code"]} for slot in slots],
        })

    def booked(self, item, room, day):
        response = self.plan((item, room, day))
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()["items"][0]

    def cancelled(self, item, room, day):
        session = self.booked(item, room, day)
        response = self.client.post(f"/class-sessions/{session['id']}/cancel", headers=self.consultant_headers,
                                    json={"reason": "Giáo viên báo nghỉ"})
        self.assertEqual(response.status_code, 200, response.text)
        return session

    def makeup(self, session, room, day, shift="evening_1"):
        return self.client.post(f"/scheduling/sessions/{session['id']}/makeup", headers=self.consultant_headers,
                                json={"session_date": day.isoformat(), "shift_code": shift, "room_id": room["id"]})

    def live_sessions(self, item=None):
        conditions = [ClassSession.status != "cancelled"]
        if item is not None:
            conditions.append(ClassSession.class_id == uuid.UUID(item["id"]))
        with Session(self.engine) as db:
            return db.scalar(select(func.count()).select_from(ClassSession).where(*conditions))

    def progress(self, item):
        return self.client.get(f"/scheduling/classes/{item['id']}/progress", headers=self.headers).json()

    def assert_rejected(self, response, *fragments):
        self.assertEqual(response.status_code, 409, response.text)
        self.assertIsInstance(response.json()["detail"], str)
        for fragment in fragments:
            names = getattr(self, "class_names", {})
            fragment = names.get(fragment, fragment)
            for label, actual in names.items():
                fragment = fragment.replace("lớp " + label, "lớp " + actual)
            self.assertIn(fragment, response.json()["detail"])


class RegularScheduleTests(SchedulingRulesBase):
    def test_246_class_only_accepts_monday_wednesday_friday(self):
        item, room = self.new_class("Pattern 246"), self.new_room("P246")
        for day, label in ((TUE, "thứ 3"), (THU, "thứ 5"), (SAT, "thứ 7"), (SUN, "Chủ nhật")):
            with self.subTest(day=day):
                self.assert_rejected(self.plan((item, room, day)), "Buổi 1:", "thứ 2, 4, 6", label)
        self.assertEqual(self.live_sessions(item), 0)
        for day in (MON, WED, FRI):
            self.booked(item, room, day)

    def test_357_class_only_accepts_tuesday_thursday_saturday(self):
        item, room = self.new_class("Pattern 357", pattern="357"), self.new_room("P357")
        for day in (NEXT_MON, WED, FRI, SUN):
            with self.subTest(day=day):
                self.assert_rejected(self.plan((item, room, day)), "Buổi 1:", "thứ 3, 5, 7")
        for day in (TUE, THU, SAT):
            self.booked(item, room, day)

    def test_session_must_use_the_shift_of_the_class(self):
        first, second = self.new_class("Shift one"), self.new_class("Shift two", shift="evening_2")
        room = self.new_room("Shift room")
        self.assert_rejected(self.plan((first, room, MON, "evening_2")), "Buổi 1:", "ca 1 (18:00–19:45)")
        self.assert_rejected(self.plan((second, room, MON, "evening_1")), "Buổi 1:", "ca 2 (20:00–21:45)")
        self.assertEqual(self.live_sessions(), 0)

    def test_class_date_range_includes_both_boundaries(self):
        item = self.new_class("Date range", start=WED, end=NEXT_MON)
        room = self.new_room("Range room")
        self.assert_rejected(self.plan((item, room, MON)), "ngày bắt đầu giảng dạy")
        self.assert_rejected(self.plan((item, room, NEXT_WED)), "nằm ngoài thời gian của lớp")
        for day in (WED, FRI, NEXT_MON):
            self.booked(item, room, day)

    def test_class_without_date_range_can_be_scheduled(self):
        self.booked(self.new_class("No dates"), self.new_room("No dates room"), NEXT_WED)

    def test_past_day_is_rejected(self):
        item, room = self.new_class("Past day"), self.new_room("Past room")
        self.clock.return_value = moment(WED, 12)
        self.assert_rejected(self.plan((item, room, MON)), "Buổi 1:", "đã qua giờ bắt đầu")

    def test_start_time_of_today_is_the_cutoff(self):
        item, room = self.new_class("Today cutoff"), self.new_room("Today room")
        self.clock.return_value = moment(MON, 18)
        self.assert_rejected(self.plan((item, room, MON)), "đã qua giờ bắt đầu")
        self.clock.return_value = moment(MON, 17, 59, 59)
        self.booked(item, room, MON)

    def test_later_shift_of_today_can_still_be_scheduled(self):
        item, room = self.new_class("Later shift", shift="evening_2"), self.new_room("Later room")
        self.clock.return_value = moment(MON, 19, 30)
        self.booked(item, room, MON)
        other = self.new_class("Started shift", shift="evening_2")
        self.clock.return_value = moment(WED, 20)
        self.assert_rejected(self.plan((other, room, WED)), "đã qua giờ bắt đầu")

    def test_one_invalid_session_rejects_the_whole_request(self):
        item, room = self.new_class("Atomic rules"), self.new_room("Atomic room")
        self.assert_rejected(self.plan((item, room, MON), (item, room, TUE), (item, room, WED)), "Buổi 2:", "thứ 3")
        self.assertEqual(self.live_sessions(item), 0)

    def test_write_request_cannot_choose_a_purpose(self):
        item, room = self.new_class("No purpose"), self.new_room("No purpose room")
        response = self.client.post("/scheduling/week", headers=self.consultant_headers, json={
            "week_start": MON.isoformat(), "items": [{"class_id": item["id"], "room_id": room["id"],
                                                      "session_date": TUE.isoformat(), "shift_code": "evening_1",
                                                      "purpose": "makeup"}],
        })
        self.assertEqual(response.status_code, 422, response.text)


class MakeupRuleTests(SchedulingRulesBase):
    def test_makeup_may_leave_weekday_shift_and_class_dates(self):
        item = self.new_class("Makeup exception", start=MON, end=FRI)
        room = self.new_room("Makeup room")
        session = self.cancelled(item, room, MON)
        response = self.makeup(session, room, SUN + timedelta(days=7), "evening_2")
        self.assertEqual(response.status_code, 201, response.text)
        self.assertEqual(response.json()["makeup_for_session_id"], session["id"])
        self.assertEqual(response.json()["shift_code"], "evening_2")

    def test_makeup_cannot_start_in_the_past(self):
        item, room = self.new_class("Makeup past"), self.new_room("Makeup past room")
        session = self.cancelled(item, room, FRI)
        self.clock.return_value = moment(WED, 18, 30)
        self.assert_rejected(self.makeup(session, room, TUE), "đã qua giờ bắt đầu")
        self.assert_rejected(self.makeup(session, room, WED), "đã qua giờ bắt đầu")
        self.assertEqual(self.makeup(session, room, WED, "evening_2").status_code, 201)

    def test_makeup_still_checks_rooms_teacher_and_class_conflicts(self):
        item, other = self.new_class("Makeup checks"), self.new_class("Makeup rival")
        room, taken = self.new_room("Makeup free"), self.new_room("Makeup taken")
        small = self.new_room("Makeup small", capacity=10)
        inactive = self.new_room("Makeup inactive", status="inactive")
        session = self.cancelled(item, room, MON)
        self.booked(other, taken, WED)
        self.booked(item, room, FRI)
        self.assert_rejected(self.makeup(session, taken, WED), "đã được lớp")
        self.assert_rejected(self.makeup(session, small, WED), "không đủ")
        self.assert_rejected(self.makeup(session, inactive, WED), "không hoạt động")
        self.assert_rejected(self.makeup(session, taken, FRI), "đã có buổi học")
        self.share_teacher(item, other)
        self.assert_rejected(self.makeup(session, room, WED), "Giáo viên đã dạy")

    def test_makeup_needs_a_cancelled_session_without_replacement(self):
        item, room = self.new_class("Makeup parent"), self.new_room("Makeup parent room")
        scheduled = self.booked(item, room, MON)
        self.assert_rejected(self.makeup(scheduled, room, THU), "buổi đã hủy")
        cancelled = self.cancelled(item, room, WED)
        self.assertEqual(self.makeup(cancelled, room, THU).status_code, 201)
        self.assert_rejected(self.makeup(cancelled, room, SAT), "đã có lịch thay thế")

    def test_makeup_respects_session_target(self):
        item, room = self.new_class("Makeup target", total_sessions=1), self.new_room("Target room")
        session = self.cancelled(item, room, MON)
        self.booked(item, room, WED)
        self.assert_rejected(self.makeup(session, room, FRI), "chỉ còn 0 buổi")

    def test_cancelled_session_and_makeup_are_not_counted_twice(self):
        item, room = self.new_class("No double count", total_sessions=2), self.new_room("Count room")
        self.booked(item, room, MON)
        session = self.cancelled(item, room, WED)
        self.assertEqual(self.makeup(session, room, THU).status_code, 201)
        progress = self.progress(item)
        self.assertEqual((progress["scheduled_sessions"], progress["cancelled_sessions"], progress["available_to_schedule"]), (2, 1, 0))


class RoomRuleTests(SchedulingRulesBase):
    def test_unusable_rooms_are_rejected_and_exact_capacity_is_accepted(self):
        item = self.new_class("Room rules")
        inactive, small = self.new_room("Inactive", status="inactive"), self.new_room("Small", capacity=19)
        deleted = self.new_room("Deleted")
        self.assertEqual(self.client.delete(f"/admin/rooms/{deleted['id']}", headers=self.headers).status_code, 204)
        self.assert_rejected(self.plan((item, inactive, MON)), "không hoạt động")
        self.assert_rejected(self.plan((item, deleted, MON)), "không hoạt động")
        self.assert_rejected(self.plan((item, small, MON)), "không đủ 20 chỗ")
        self.booked(item, self.new_room("Exact", capacity=20), MON)

    def test_two_classes_can_share_a_slot_in_different_rooms(self):
        first, second = self.new_class("Same slot A"), self.new_class("Same slot B")
        self.booked(first, self.new_room("Same slot one"), MON)
        self.booked(second, self.new_room("Same slot two"), MON)

    def test_one_room_can_be_used_in_two_shifts(self):
        first, second = self.new_class("Shift A"), self.new_class("Shift B", shift="evening_2")
        room = self.new_room("Two shifts")
        self.booked(first, room, MON)
        self.booked(second, room, MON)


class AvailabilityTests(SchedulingRulesBase):
    def check(self, item, room, day, shift=None):
        response = self.client.get("/scheduling/availability", headers=self.consultant_headers, params={
            "class_id": item["id"], "room_id": room["id"], "session_date": day.isoformat(),
            "shift_code": shift or item["shift_code"],
        })
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def assert_unavailable(self, result, reason_code):
        self.assertEqual((result["available"], result["reason_code"]), (False, reason_code), result)
        self.assertIsInstance(result["detail"], str)

    def test_valid_slot_keeps_existing_response_fields(self):
        result = self.check(self.new_class("Available"), self.new_room("Available room"), MON)
        self.assertEqual(result, {"available": True, "detail": "Có thể lập lịch", "reason_code": "AVAILABLE"})

    def test_timetable_problems_are_never_available(self):
        item = self.new_class("Timetable", start=MON, end=FRI)
        room = self.new_room("Timetable room")
        self.assert_unavailable(self.check(item, room, TUE), "WRONG_WEEKDAY")
        self.assert_unavailable(self.check(item, room, MON, "evening_2"), "WRONG_SHIFT")
        self.assert_unavailable(self.check(item, room, NEXT_MON), "OUTSIDE_CLASS_DATES")
        self.clock.return_value = moment(MON, 18)
        self.assert_unavailable(self.check(item, room, MON), "SLOT_STARTED")

    def test_room_problems_are_never_available(self):
        item, other = self.new_class("Room states"), self.new_class("Room owner")
        taken = self.new_room("Taken")
        self.booked(other, taken, MON)
        self.assert_unavailable(self.check(item, self.new_room("Off", status="inactive"), MON), "ROOM_UNAVAILABLE")
        self.assert_unavailable(self.check(item, self.new_room("Tiny", capacity=5), MON), "ROOM_TOO_SMALL")
        self.assert_unavailable(self.check(item, taken, MON), "ROOM_OCCUPIED")

    def test_class_teacher_and_target_problems_are_never_available(self):
        room, spare = self.new_room("Busy room"), self.new_room("Spare room")
        busy = self.new_class("Busy class")
        self.booked(busy, room, MON)
        self.assert_unavailable(self.check(busy, spare, MON), "CLASS_BUSY")
        rival = self.new_class("Busy teacher")
        self.share_teacher(rival, busy)
        self.assert_unavailable(self.check(rival, spare, MON), "TEACHER_BUSY")
        self.assert_unavailable(self.check(self.unassigned_class("No teacher"), spare, MON), "TEACHER_UNAVAILABLE")
        full = self.new_class("Full class", total_sessions=1)
        self.booked(full, spare, WED)
        self.assert_unavailable(self.check(full, spare, FRI), "TARGET_REACHED")
        finished = self.new_class("Finished class")
        with Session(self.engine) as db:
            db.get(EnglishClass, uuid.UUID(finished["id"])).status = "completed"
            db.commit()
        self.assert_unavailable(self.check(finished, spare, MON), "CLASS_COMPLETED")

    def test_room_allocation_does_not_mark_a_room_as_busy(self):
        owner, item = self.new_class("Allocation owner"), self.new_class("Allocation free")
        room = self.new_room("Preferred room")
        self.historical_allocation(owner, room)
        self.assertTrue(self.check(item, room, MON)["available"])


class RoomOptionsTests(SchedulingRulesBase):
    def options(self, item, day, shift=None, headers=None, **params):
        return self.client.get("/scheduling/room-options", headers=headers or self.consultant_headers, params={
            "class_id": item["id"], "session_date": day.isoformat(), "shift_code": shift or item["shift_code"], **params,
        })

    def body(self, *args, **kwargs):
        response = self.options(*args, **kwargs)
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    @staticmethod
    def by_name(body):
        return {row["room_name"]: row for row in body["items"]}

    def test_lists_each_room_with_capacity_availability_and_reason(self):
        item, other = self.new_class("Options"), self.new_class("Options owner")
        free, preferred = self.new_room("A free", capacity=25), self.new_room("B preferred")
        taken, small = self.new_room("C taken"), self.new_room("D small", capacity=10)
        off = self.new_room("E off", status="inactive")
        deleted = self.new_room("F deleted")
        self.client.delete(f"/admin/rooms/{deleted['id']}", headers=self.headers)
        self.client.post("/admin/room-allocations", headers=self.headers, json={"class_id": item["id"], "room_id": preferred["id"]})
        self.booked(other, taken, MON)
        body = self.body(item, MON)
        self.assertEqual((body["slot_valid"], body["slot_detail"], body["slot_reason_code"]), (True, None, None))
        rows = self.by_name(body)
        self.assertEqual(list(rows), ["A free", "B preferred", "C taken", "D small", "E off"])
        self.assertEqual(rows[off["name"]]["reason_code"], "ROOM_UNAVAILABLE")
        self.assertEqual(rows["A free"], {
            "room_id": free["id"], "room_name": "A free", "capacity": 25, "available": True,
            "reason_code": "AVAILABLE", "detail": None,
        })
        self.assertNotIn("is_default", rows["B preferred"])
        self.assertTrue(rows["B preferred"]["available"])
        self.assertEqual((rows["C taken"]["available"], rows["C taken"]["reason_code"], rows["C taken"]["detail"]),
                         (False, "ROOM_OCCUPIED", "Đang được lớp " + other["name"] + " sử dụng"))
        self.assertEqual((rows["D small"]["available"], rows["D small"]["reason_code"]), (False, "ROOM_TOO_SMALL"))
        self.assertEqual(small["capacity"], rows["D small"]["capacity"])

    def test_room_is_free_again_in_another_shift(self):
        owner, late = self.new_class("Early owner"), self.new_class("Late class", shift="evening_2")
        room = self.new_room("Reusable")
        self.booked(owner, room, MON)
        self.assertTrue(self.by_name(self.body(late, MON))["Reusable"]["available"])

    def test_invalid_regular_slot_offers_no_room(self):
        item = self.new_class("Invalid slot", start=MON, end=FRI)
        self.new_room("Invalid room")
        for day, shift, reason in ((TUE, None, "WRONG_WEEKDAY"), (MON, "evening_2", "WRONG_SHIFT"), (NEXT_MON, None, "OUTSIDE_CLASS_DATES")):
            with self.subTest(reason=reason):
                body = self.body(item, day, shift)
                self.assertEqual((body["slot_valid"], body["slot_reason_code"]), (False, reason))
                self.assertIsInstance(body["slot_detail"], str)
                self.assertEqual([(row["available"], row["reason_code"]) for row in body["items"]], [(False, "SLOT_INVALID")])

    def test_regular_slot_reports_busy_class_teacher_and_target(self):
        room, spare = self.new_room("Regular busy"), self.new_room("Regular spare")
        owner = self.new_class("Regular owner")
        self.booked(owner, room, MON)
        self.assertEqual(self.body(owner, MON)["slot_reason_code"], "CLASS_BUSY")
        rival = self.new_class("Regular rival")
        self.share_teacher(rival, owner)
        self.assertEqual(self.body(rival, MON)["slot_reason_code"], "TEACHER_BUSY")
        full = self.new_class("Regular full", total_sessions=1)
        self.booked(full, spare, WED)
        self.assertEqual(self.body(full, FRI)["slot_reason_code"], "TARGET_REACHED")
        self.assertEqual(self.body(self.unassigned_class("Regular none"), MON)["slot_reason_code"], "TEACHER_UNAVAILABLE")

    def test_makeup_purpose_skips_only_the_fixed_timetable(self):
        item = self.new_class("Makeup options", start=MON, end=FRI)
        room = self.new_room("Makeup options room")
        body = self.body(item, SUN, "evening_2", purpose="makeup")
        self.assertTrue(body["slot_valid"])
        self.assertTrue(self.by_name(body)[room["name"]]["available"])
        self.clock.return_value = moment(WED, 12)
        body = self.body(item, TUE, purpose="makeup")
        self.assertEqual((body["slot_valid"], body["slot_reason_code"]), (False, "SLOT_STARTED"))
        self.assertFalse(self.by_name(body)[room["name"]]["available"])

    def test_makeup_purpose_still_reports_conflicts(self):
        owner, item = self.new_class("Makeup owner"), self.new_class("Makeup class")
        room = self.new_room("Makeup conflict")
        self.booked(owner, room, WED)
        self.share_teacher(item, owner)
        self.assertEqual(self.body(item, WED, purpose="makeup")["slot_reason_code"], "TEACHER_BUSY")

    def test_room_change_excludes_only_its_own_session(self):
        item, other = self.new_class("Change class"), self.new_class("Change owner")
        current, free, taken = self.new_room("Change current"), self.new_room("Change free"), self.new_room("Change taken")
        session = self.booked(item, current, MON)
        self.booked(other, taken, MON)
        body = self.body(item, MON, purpose="room_change", session_id=session["id"])
        rows = self.by_name(body)
        self.assertTrue(body["slot_valid"])
        self.assertEqual((rows[current["name"]]["available"], rows[current["name"]]["reason_code"]), (False, "CURRENT_ROOM"))
        self.assertTrue(rows[free["name"]]["available"])
        self.assertEqual(rows[taken["name"]]["reason_code"], "ROOM_OCCUPIED")

    def test_room_change_input_must_identify_the_session(self):
        item, other = self.new_class("Change input"), self.new_class("Change other")
        room = self.new_room("Change input room")
        session = self.booked(item, room, MON)
        self.assertEqual(self.options(item, MON, purpose="room_change").status_code, 422)
        self.assertEqual(self.options(item, MON, session_id=session["id"]).status_code, 422)
        self.assertEqual(self.options(item, MON, purpose="makeup", session_id=session["id"]).status_code, 422)
        self.assertEqual(self.options(item, MON, purpose="room_change", session_id=str(uuid.uuid4())).status_code, 404)
        self.assertEqual(self.options(other, MON, purpose="room_change", session_id=session["id"]).status_code, 422)
        self.assertEqual(self.options(item, WED, purpose="room_change", session_id=session["id"]).status_code, 422)
        self.assertEqual(self.options(item, MON, "evening_2", purpose="room_change", session_id=session["id"]).status_code, 422)
        self.assertEqual(self.options(item, MON, purpose="other").status_code, 422)

    def test_room_change_time_and_attendance_rules(self):
        item = self.new_class("Change rules")
        room = self.new_room("Change rules room")
        self.new_room("Change target")
        session = self.booked(item, room, MON)
        params = {"purpose": "room_change", "session_id": session["id"]}
        self.clock.return_value = moment(MON, 18, 30)
        self.assertEqual(self.body(item, MON, **params)["slot_reason_code"], "SLOT_STARTED")
        admin_view = self.body(item, MON, headers=self.headers, **params)
        self.assertTrue(admin_view["slot_valid"])
        self.assertTrue(self.by_name(admin_view)["Change target"]["available"])
        student = self.add_user("student", "active")
        with Session(self.engine) as db:
            db.add(Attendance(session_id=uuid.UUID(session["id"]), student_id=student.id, status="present",
                              marked_by=self.teachers[item["id"]][0].id))
            db.commit()
        body = self.body(item, MON, headers=self.headers, **params)
        self.assertEqual((body["slot_valid"], body["slot_reason_code"]), (False, "SESSION_HAS_ATTENDANCE"))
        self.assertFalse(self.by_name(body)["Change target"]["available"])

    def test_room_change_rejects_cancelled_session(self):
        item, room = self.new_class("Change cancelled"), self.new_room("Change cancelled room")
        session = self.cancelled(item, room, MON)
        body = self.body(item, MON, purpose="room_change", session_id=session["id"])
        self.assertEqual((body["slot_valid"], body["slot_reason_code"]), (False, "SESSION_NOT_SCHEDULED"))

    def test_room_change_does_not_recheck_an_old_off_timetable_session(self):
        item, room = self.new_class("Old session"), self.new_room("Old room")
        self.new_room("Old target")
        teacher, assignment = self.teachers[item["id"]]
        with Session(self.engine) as db:
            session = ClassSession(class_id=uuid.UUID(item["id"]), teacher_assignment_id=uuid.UUID(assignment["id"]),
                                   teacher_id=teacher.id, room_id=uuid.UUID(room["id"]), session_date=TUE,
                                   shift_code="evening_2", start_time=time(20), end_time=time(21, 45), status="scheduled")
            db.add(session)
            db.commit()
            session_id = str(session.id)
        body = self.body(item, TUE, "evening_2", purpose="room_change", session_id=session_id)
        self.assertTrue(body["slot_valid"])
        self.assertTrue(self.by_name(body)["Old target"]["available"])

    def test_room_options_is_read_only(self):
        item, room = self.new_class("Read only"), self.new_room("Read only room")
        self.assertTrue(self.body(item, MON)["slot_valid"])
        self.assertEqual(self.live_sessions(), 0)
        with Session(self.engine) as db:
            self.assertIsNone(db.get(EnglishClass, uuid.UUID(item["id"])).total_sessions_snapshot)
        self.booked(item, room, MON)

    def test_room_allocation_is_not_a_booking(self):
        owner, item = self.new_class("Preference owner"), self.new_class("Preference other")
        room = self.new_room("Preference room")
        self.client.post("/admin/room-allocations", headers=self.headers, json={"class_id": owner["id"], "room_id": room["id"]})
        row = self.by_name(self.body(item, MON))[room["name"]]
        self.assertTrue(row["available"])
        self.assertNotIn("is_default", row)

    def test_only_admin_and_consultant_can_read_room_options(self):
        item = self.new_class("Options access")
        self.assertEqual(self.options(item, MON, headers=self.headers).status_code, 200)
        self.assertEqual(self.options(item, MON).status_code, 200)
        for role in ("teacher", "student"):
            with self.subTest(role=role):
                self.assertEqual(self.options(item, MON, headers=self.auth(self.add_user(role, "active"))).status_code, 403)
        anonymous = self.client.get("/scheduling/room-options", params={
            "class_id": item["id"], "session_date": MON.isoformat(), "shift_code": "evening_1",
        })
        self.assertEqual(anonymous.status_code, 401)


class SchedulingClassListTests(SchedulingRulesBase):
    def row(self, item, headers=None):
        response = self.client.get("/scheduling/classes", headers=headers or self.consultant_headers)
        self.assertEqual(response.status_code, 200, response.text)
        return next(row for row in response.json()["items"] if row["id"] == item["id"])

    def prefer(self, item, room):
        self.historical_allocation(item, room)

    def test_returns_timetable_and_keeps_existing_fields(self):
        item = self.new_class("Listed", pattern="357", shift="evening_2", max_students=15, start=MON, end=FRI)
        row = self.row(item)
        self.assertEqual(
            (row["study_pattern"], row["shift_code"], row["start_date"], row["end_date"], row["max_students"]),
            ("357", "evening_2", MON.isoformat(), FRI.isoformat(), 15),
        )
        self.assertNotIn("default_room_id", row)
        self.assertEqual(row["course_id"], item["course_id"])
        self.assertTrue({"name", "status", "teacher_name", "teacher_id", "snapshot_set", "total_sessions",
                         "available_to_schedule", "scheduled", "completed"} <= set(row))

    def test_default_room_reports_whether_it_is_usable(self):
        item, room = self.new_class("Preferred"), self.new_room("Preferred usable")
        self.prefer(item, room)
        row = self.row(item, self.headers)
        self.assertNotIn("default_room_id", row)
        self.assertEqual(row["course_id"], item["course_id"])
        with Session(self.engine) as db:
            db.execute(update(EnglishClass).where(EnglishClass.id == uuid.UUID(item["id"])).values(max_students=99))
            db.commit()
        self.assertNotIn("default_room_usable", self.row(item))
        self.assertEqual(self.row(item)["max_students"], 99)

    def test_student_and_teacher_cannot_read_scheduling_classes(self):
        for role in ("teacher", "student"):
            with self.subTest(role=role):
                response = self.client.get("/scheduling/classes", headers=self.auth(self.add_user(role, "active")))
                self.assertEqual(response.status_code, 403)


class SchedulingRulesPostgresTests(SchedulingRulesBase):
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

    def test_two_consultants_choosing_one_room_get_one_booking_postgres(self):
        first, second = self.new_class("Race first"), self.new_class("Race second")
        room = self.new_room("Race room")
        other = self.auth(self.add_user("consultant", "active"))
        responses = self.parallel(
            lambda client: self.plan((first, room, MON), client=client),
            lambda client: self.plan((second, room, MON), client=client, headers=other),
        )
        self.assertEqual(sorted(response.status_code for response in responses), [201, 409])
        loser = next(response for response in responses if response.status_code == 409)
        self.assertIn("đã được lớp", loser.json()["detail"])
        self.assertEqual(self.live_sessions(), 1)

    def test_two_consultants_choosing_different_rooms_both_succeed_postgres(self):
        first, second = self.new_class("Parallel first"), self.new_class("Parallel second")
        room_one, room_two = self.new_room("Parallel one"), self.new_room("Parallel two")
        responses = self.parallel(
            lambda client: self.plan((first, room_one, MON), client=client),
            lambda client: self.plan((second, room_two, MON), client=client),
        )
        self.assertEqual([response.status_code for response in responses], [201, 201])
        self.assertEqual(self.live_sessions(), 2)

    def test_database_rejects_duplicate_room_slot_inserts_postgres(self):
        first, second = self.new_class("Insert first"), self.new_class("Insert second")
        room = self.new_room("Insert room")
        barrier = Barrier(2)

        def insert(item):
            teacher, assignment = self.teachers[item["id"]]
            with Session(self.engine) as db:
                db.add(ClassSession(
                    class_id=uuid.UUID(item["id"]), teacher_assignment_id=uuid.UUID(assignment["id"]),
                    teacher_id=teacher.id, room_id=uuid.UUID(room["id"]), session_date=MON, shift_code="evening_1",
                    start_time=time(18), end_time=time(19, 45), status="scheduled",
                ))
                barrier.wait(timeout=10)
                try:
                    db.commit()
                    return "ok"
                except IntegrityError as exc:
                    db.rollback()
                    return exc.orig.sqlstate

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sorted(pool.map(insert, (first, second))), ["23505", "ok"])
        self.assertEqual(self.live_sessions(), 1)

    def test_concurrent_makeups_cannot_share_a_room_postgres(self):
        first, second = self.new_class("Makeup race first"), self.new_class("Makeup race second")
        room = self.new_room("Makeup race room")
        sessions = [self.cancelled(first, room, MON), self.cancelled(second, room, WED)]

        def request(session):
            return lambda client: client.post(
                f"/scheduling/sessions/{session['id']}/makeup", headers=self.consultant_headers,
                json={"session_date": SAT.isoformat(), "shift_code": "evening_2", "room_id": room["id"]},
            )

        responses = self.parallel(request(sessions[0]), request(sessions[1]))
        self.assertEqual(sorted(response.status_code for response in responses), [201, 409])
        self.assertEqual(self.live_sessions(), 1)
