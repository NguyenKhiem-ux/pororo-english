import uuid
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from test_scheduling_rules import FRI, MON, NEXT_MON, SUN, TUE, WED, SchedulingRulesBase, moment

from app.main import app
from app.models.class_session import ClassSession
from app.models.english_class import EnglishClass
from app.models.room import Room
from app.services import scheduling_rules


class LegacySessionBase(SchedulingRulesBase):
    def prefer(self, item, room):
        return self.historical_allocation(item, room)

    def legacy_class(self, name, room=None, **options):
        item = self.new_class(name, start=options.pop("start", MON), end=options.pop("end", FRI), **options)
        room = room or self.new_room(f"{name} room")
        self.rooms_for_class = {**getattr(self, "rooms_for_class", {}), item["id"]: room}
        return item, room, self.prefer(item, room)

    def create_legacy(self, item, day, client=None):
        return self.plan((item, self.rooms_for_class[item["id"]], day), client=client)

    def generate(self, item):
        days = [MON + timedelta(days=i) for i in range(7) if (MON + timedelta(days=i)).weekday() in scheduling_rules.PATTERN_WEEKDAYS[item["study_pattern"]]]
        existing = set(self.session_days(item))
        days = [day for day in days if day not in existing and moment(day, 18) > self.clock.return_value]
        return self.client.post("/scheduling/week", headers=self.consultant_headers, json={
            "week_start": MON.isoformat(), "items": [{"class_id": item["id"], "room_id": self.rooms_for_class[item["id"]]["id"],
                                                         "session_date": day.isoformat(), "shift_code": item["shift_code"]} for day in days],
        })

    def session_days(self, item):
        with Session(self.engine) as db:
            return sorted(db.scalars(select(ClassSession.session_date).where(ClassSession.class_id == uuid.UUID(item["id"]))).all())


class LegacyTimeRuleTests(LegacySessionBase):
    def test_create_rejects_a_slot_that_already_started(self):
        item, _, _ = self.legacy_class("Started slot")
        self.clock.return_value = moment(MON, 18)
        self.assert_rejected(self.create_legacy(item, MON), "đã qua giờ bắt đầu")
        self.assertEqual(self.live_sessions(item), 0)

    def test_create_accepts_the_last_minute_before_the_slot(self):
        item, _, _ = self.legacy_class("Last minute")
        self.clock.return_value = moment(MON, 17, 59, 59)
        self.assertEqual(self.create_legacy(item, MON).status_code, 201)

    def test_generate_reports_the_days_it_skipped(self):
        item, _, _ = self.legacy_class("Future selection")
        self.clock.return_value = moment(WED, 18)
        response = self.generate(item)
        self.assertEqual(response.status_code, 201, response.text)
        self.assertEqual(len(response.json()["items"]), 1)
        self.assertEqual(self.session_days(item), [FRI])

    def test_generate_reports_no_skipped_days_before_the_class_starts(self):
        item, _, _ = self.legacy_class("Whole selected week")
        response = self.generate(item)
        self.assertEqual(response.status_code, 201, response.text)
        self.assertEqual(len(response.json()["items"]), 3)
        self.assertEqual(self.session_days(item), [MON, WED, FRI])

    def test_generate_does_not_report_scheduled_days_as_skipped(self):
        item, _, _ = self.legacy_class("Existing selection")
        self.assertEqual(self.create_legacy(item, MON).status_code, 201)
        self.clock.return_value = moment(WED, 18)
        response = self.generate(item)
        self.assertEqual(response.status_code, 201, response.text)
        self.assertEqual(len(response.json()["items"]), 1)
        self.assertEqual(self.session_days(item), [MON, FRI])

    def test_generate_counts_only_future_days_against_the_target(self):
        item, _, _ = self.legacy_class("Future quota", total_sessions=2)
        self.clock.return_value = moment(MON, 18)
        response = self.generate(item)
        self.assertEqual(response.status_code, 201, response.text)
        self.assertEqual(len(response.json()["items"]), 2)
        self.assertEqual(self.session_days(item), [WED, FRI])

    def test_generate_never_exceeds_the_target_after_skipping(self):
        item, _, _ = self.legacy_class("Skip over target", total_sessions=1)
        self.clock.return_value = moment(MON, 18)
        self.assert_rejected(self.generate(item), "chỉ còn 1 buổi")
        self.assertEqual(self.session_days(item), [])

    def test_generate_checks_every_remaining_day_before_saving(self):
        item, room, _ = self.legacy_class("Last day busy")
        self.booked(self.new_class("Last day owner"), room, FRI)
        self.clock.return_value = moment(MON, 18)
        self.assert_rejected(self.generate(item), room["name"], "Last day owner")
        self.assertEqual(self.session_days(item), [])

    def test_generate_after_the_last_day_is_not_a_success(self):
        item, _, _ = self.legacy_class("No selected future days")
        self.clock.return_value = moment(SUN, 12)
        response = self.generate(item)
        self.assertEqual(response.status_code, 422, response.text)
        self.assertEqual(self.session_days(item), [])

    def test_generate_with_every_day_scheduled_is_not_a_success(self):
        item, _, _ = self.legacy_class("All selected already")
        self.assertEqual(self.generate(item).status_code, 201)
        self.assertEqual(self.generate(item).status_code, 422)
        self.assertEqual(self.session_days(item), [MON, WED, FRI])


class LegacyPlacementRuleTests(LegacySessionBase):
    def test_timetable_and_date_range_are_enforced(self):
        item, _, _ = self.legacy_class("Timetable rules")
        self.assert_rejected(self.create_legacy(item, TUE), "thứ 2, 4, 6")
        self.assert_rejected(self.create_legacy(item, NEXT_MON), "nằm ngoài thời gian")

    def test_completed_class_is_rejected(self):
        item, _, _ = self.legacy_class("Finished legacy")
        with Session(self.engine) as db:
            db.execute(update(EnglishClass).where(EnglishClass.id == uuid.UUID(item["id"])).values(status="completed"))
            db.commit()
        self.assertEqual(self.create_legacy(item, MON).status_code, 409)
        self.assertEqual(self.generate(item).status_code, 409)

    def test_inactive_preferred_room_is_rejected(self):
        item, room, _ = self.legacy_class("Inactive preferred")
        with Session(self.engine) as db:
            db.execute(update(Room).where(Room.id == uuid.UUID(room["id"])).values(status="inactive"))
            db.commit()
        self.assert_rejected(self.create_legacy(item, MON), "không hoạt động")
        self.assert_rejected(self.generate(item), "không hoạt động")

    def test_small_preferred_room_is_rejected(self):
        item, room, _ = self.legacy_class("Small preferred")
        with Session(self.engine) as db:
            db.execute(update(Room).where(Room.id == uuid.UUID(room["id"])).values(capacity=10))
            db.commit()
        self.assert_rejected(self.create_legacy(item, MON), "không đủ 20 chỗ")

    def test_busy_preferred_room_is_rejected_for_that_slot_only(self):
        item, room, _ = self.legacy_class("Busy preferred")
        self.booked(self.new_class("Busy preferred owner"), room, MON)
        self.assert_rejected(self.create_legacy(item, MON), room["name"], "Busy preferred owner")
        self.assertEqual(self.create_legacy(item, WED).status_code, 201)

    def test_busy_teacher_is_rejected(self):
        owner = self.new_class("Teacher owner")
        item, _, _ = self.legacy_class("Teacher shared")
        self.share_teacher(item, owner)
        self.booked(owner, self.new_room("Teacher owner room"), MON)
        self.assert_rejected(self.create_legacy(item, MON), "Giáo viên đã dạy lớp Teacher owner")

    def test_class_without_a_teacher_is_rejected(self):
        item, _, _ = self.legacy_class("No teacher legacy", teacher=False)
        self.assertEqual(self.create_legacy(item, MON).status_code, 409)

    def test_session_target_is_enforced(self):
        item, _, _ = self.legacy_class("Target legacy", total_sessions=1)
        self.assertEqual(self.create_legacy(item, MON).status_code, 201)
        self.assert_rejected(self.create_legacy(item, WED), "chỉ còn 0 buổi")

    def test_class_without_a_preferred_room_is_sent_to_weekly_scheduling(self):
        item = self.new_class("Explicit room required", start=MON, end=FRI)
        for path, body in (("/admin/class-sessions", {"class_id": item["id"], "session_date": MON.isoformat()}),
                           ("/admin/class-sessions/generate", {"class_id": item["id"]})):
            self.assertEqual(self.client.post(path, headers=self.headers, json=body).status_code, 410)
        self.assertEqual(self.live_sessions(item), 0)
        self.assertEqual(self.plan((item, self.new_room("Explicit choice"), MON)).status_code, 201)

    def test_preferred_room_only_supplies_the_room_of_a_new_session(self):
        item, room, allocation = self.legacy_class("Historical origin")
        first_response = self.create_legacy(item, MON)
        self.assertEqual(first_response.status_code, 201, first_response.text)
        first = first_response.json()["items"][0]
        self.assertEqual(first["room_id"], room["id"])
        self.assertIsNone(first["room_allocation_id"])
        with Session(self.engine) as db:
            db.get(ClassSession, uuid.UUID(first["id"])).room_allocation_id = uuid.UUID(allocation["id"])
            db.commit()
        target = self.new_room("Explicit later choice")
        self.assertEqual(self.client.put(f"/admin/room-allocations/{allocation['id']}", headers=self.headers, json={"room_id": target["id"]}).status_code, 410)
        self.rooms_for_class[item["id"]] = target
        second = self.create_legacy(item, WED)
        self.assertEqual(second.status_code, 201, second.text)
        self.assertEqual(second.json()["items"][0]["room_id"], target["id"])
        self.assertIsNone(second.json()["items"][0]["room_allocation_id"])
        kept = self.client.get(f"/class-sessions/{first['id']}", headers=self.headers).json()
        self.assertEqual((kept["room_id"], kept["room_allocation_id"]), (room["id"], allocation["id"]))


class LegacyFreezeTests(LegacySessionBase):
    def test_only_the_two_creation_routes_are_marked_deprecated(self):
        paths = app.openapi()["paths"]
        self.assertTrue(paths["/admin/class-sessions"]["post"]["deprecated"])
        self.assertTrue(paths["/admin/class-sessions/generate"]["post"]["deprecated"])
        for path, method in (("/admin/class-sessions/{session_id}/status", "patch"), ("/admin/class-sessions/{session_id}/room", "patch"),
                             ("/scheduling/week", "post")):
            self.assertNotIn("deprecated", paths[path][method], path)

    def test_generate_stays_admin_only(self):
        item, _, _ = self.legacy_class("Admin only")
        body = {"class_id": item["id"]}
        self.assertEqual(self.client.post("/admin/class-sessions/generate", json=body).status_code, 401)
        for role in ("consultant", "teacher", "student"):
            headers = self.auth(self.add_user(role, "active"))
            self.assertEqual(self.client.post("/admin/class-sessions/generate", headers=headers, json=body).status_code, 403)
        self.assertEqual(self.live_sessions(item), 0)


class LegacyConcurrencyPostgresTests(LegacySessionBase):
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

    def test_legacy_create_and_weekly_booking_cannot_share_a_room_postgres(self):
        item, room, _ = self.legacy_class("Legacy race")
        rival = self.new_class("Weekly race")
        responses = self.parallel(lambda client: self.create_legacy(item, MON, client),
                                  lambda client: self.plan((rival, room, MON), client=client))
        self.assertEqual(sorted(response.status_code for response in responses), [201, 409], [response.text for response in responses])
        with Session(self.engine) as db:
            self.assertEqual(db.scalar(select(func.count()).select_from(ClassSession).where(ClassSession.room_id == uuid.UUID(room["id"]))), 1)

    def test_legacy_create_and_room_deactivation_cannot_both_win_postgres(self):
        item, room, _ = self.legacy_class("Legacy inactive race")
        body = {"name": room["name"], "capacity": room["capacity"], "status": "inactive"}
        created, deactivated = self.parallel(
            lambda client: self.create_legacy(item, MON, client),
            lambda client: client.put(f"/admin/rooms/{room['id']}", headers=self.headers, json=body),
        )
        self.assertEqual(sorted((created.status_code, deactivated.status_code)), [200, 409] if created.status_code == 409 else [201, 409])
        with Session(self.engine) as db:
            status = db.get(Room, uuid.UUID(room["id"])).status
        self.assertEqual(status, "active" if created.status_code == 201 else "inactive")
