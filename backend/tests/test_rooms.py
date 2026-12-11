import unittest
import uuid
from datetime import timedelta
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest.mock import patch

from test_courses import CourseTestCase, load_migration

from alembic.migration import MigrationContext
from alembic.operations import Operations
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, delete, inspect, select
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

from app.main import app
from app.models.room import Room
from app.models.room_allocation import RoomAllocation


class RoomTests(CourseTestCase):
    def setUp(self):
        super().setUp()
        self.course = self.create()
        self.class_data = {"name": "Room Test Class", "course_id": self.course["id"], "min_students": 5, "max_students": 20, "study_pattern": "246", "shift_code": "evening_1"}
        self.first_class = self.new_class()
        self.second_class = self.new_class(name="Second class")
        self.room = self.new_room("A 101")
        self.other_room = self.new_room("A 102")

    def new_room(self, name, **changes):
        response = self.client.post("/admin/rooms", headers=self.headers, json={"name": name, "capacity": 30, "status": "active", **changes})
        self.assertEqual(response.status_code, 201)
        return response.json()

    def new_class(self, **changes):
        data = {**self.class_data, **changes}
        return self.class_fixture({"id": data["course_id"]}, min_students=data["min_students"], max_students=data["max_students"], study_pattern=data["study_pattern"], shift_code=data["shift_code"])

    def allocate(self, item=None, room=None):
        return self.client.post("/admin/room-allocations", headers=self.headers, json={"class_id": (item or self.first_class)["id"], "room_id": (room or self.room)["id"]})

    def change_class(self, item=None, **changes):
        item = item or self.first_class
        body = {key: item[key] for key in (*self.class_data.keys(), "status")}
        return self.client.put(f"/admin/classes/{item['id']}", headers=self.headers, json={**body, **changes})

    def change_room(self, room=None, **changes):
        room = room or self.room
        return self.client.put(f"/admin/rooms/{room['id']}", headers=self.headers, json={"name": room["name"], "capacity": room["capacity"], "status": room["status"], **changes})

    def cancel(self, allocation):
        return self.client.post(f"/admin/room-allocations/{allocation['id']}/cancel", headers=self.headers)

    def test_room_crud_uniqueness_and_soft_delete(self):
        room = self.new_room("  Room   B  ")
        self.assertEqual(room["name"], "Room B")
        self.assertEqual(self.client.get(f"/admin/rooms/{room['id']}", headers=self.headers).json(), room)
        duplicate = self.client.post("/admin/rooms", headers=self.headers, json={"name": "room b", "capacity": 10})
        self.assertEqual(duplicate.status_code, 409)
        self.assertEqual(self.change_room(room, name="a 101").status_code, 409)
        response = self.change_room(room, capacity=40, status="inactive")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["capacity"], 40)
        self.assertEqual(self.client.delete(f"/admin/rooms/{room['id']}", headers=self.headers).status_code, 204)
        self.assertEqual(self.client.get(f"/admin/rooms/{room['id']}", headers=self.headers).status_code, 404)
        self.assertEqual(self.change_room(room).status_code, 404)
        self.assertEqual(self.client.get("/admin/rooms", headers=self.headers).json()["total"], 2)
        with Session(self.engine) as db:
            self.assertIsNotNone(db.get(Room, uuid.UUID(room["id"])).deleted_at)

    def test_room_validation(self):
        for changes in [{"name": "\t "}, {"name": "x" * 101}, {"capacity": 0}, {"capacity": -1}, {"capacity": True}, {"capacity": 1.5}, {"capacity": "30"}, {"capacity": 2147483648}, {"status": "pending"}, {"deleted_at": "2026-01-01"}]:
            with self.subTest(changes=changes):
                body = {"name": "Valid", "capacity": 20, **changes}
                self.assertEqual(self.client.post("/admin/rooms", headers=self.headers, json=body).status_code, 422)
                self.assertEqual(self.change_room(**changes).status_code, 422)
        self.new_room("Minimum", capacity=1)

    def test_room_search_filters_sort_pagination(self):
        self.new_room("100%_room", status="inactive", capacity=50)
        for params, count in [({"q": " A 10 "}, 2), ({"q": "%"}, 1), ({"q": "_"}, 1), ({"status": "inactive"}, 1), ({"q": "' OR 1=1 --"}, 0)]:
            self.assertEqual(self.client.get("/admin/rooms", params=params, headers=self.headers).json()["total"], count)
        data = self.client.get("/admin/rooms", params={"sort_by": "capacity", "sort_order": "desc", "limit": 1}, headers=self.headers).json()
        self.assertEqual(data["items"][0]["capacity"], 50)
        self.assertEqual(data["total"], 3)
        pages = [self.client.get("/admin/rooms", params={"offset": n, "limit": 1}, headers=self.headers).json()["items"][0]["id"] for n in range(3)]
        self.assertEqual(len(set(pages)), 3)

    def test_allocation_success_conflicts_and_disjoint_slots(self):
        first = self.historical_allocation(self.first_class, self.room)
        second = self.historical_allocation(self.second_class, self.room)
        data = self.client.get("/admin/room-allocations", headers=self.headers).json()
        self.assertEqual(data["total"], 2)
        self.assertEqual({row["id"] for row in data["items"]}, {first["id"], second["id"]})
        for item, room in ((self.first_class, self.room), (self.second_class, self.other_room)):
            self.assertEqual(self.allocate(item, room).status_code, 410)
        self.assertEqual(self.client.get("/admin/room-allocations", headers=self.headers).json()["total"], 2)

    def test_allocation_capacity_inactive_completed_missing(self):
        for room in (self.new_room("Small", capacity=19), self.new_room("Off", status="inactive"), {"id": str(uuid.uuid4())}):
            self.assertEqual(self.allocate(room=room).status_code, 410)
        self.assertEqual(self.allocate(item={"id": str(uuid.uuid4())}).status_code, 410)
        self.assertEqual(self.client.get("/admin/room-allocations", headers=self.headers).json()["total"], 0)

    def test_room_capacity_and_status_protected(self):
        # D-01: a preferred room reserves nothing, so only its history still blocks deletion.
        allocation = self.historical_allocation(self.first_class, self.room)
        self.assertEqual(self.change_room(capacity=19).status_code, 200)
        self.assertEqual(self.change_room(status="inactive").status_code, 200)
        self.assertEqual(self.client.delete(f"/admin/rooms/{self.room['id']}", headers=self.headers).status_code, 409)
        self.assertEqual(self.client.get("/admin/room-allocations", headers=self.headers).json()["items"][0]["id"], allocation["id"])

    def test_class_schedule_capacity_and_delete_protected(self):
        allocation = self.historical_allocation(self.first_class, self.room)
        for changes in ({"study_pattern": "357"}, {"shift_code": "evening_2"}, {"name": "Disallowed rename"}):
            self.assertEqual(self.change_class(**changes).status_code, 409)
        for maximum in (21, 19):
            self.assertEqual(self.change_class(max_students=maximum).status_code, 200)
        self.assertEqual(self.cancel(allocation).status_code, 410)
        self.assertEqual(self.client.delete(f"/admin/classes/{self.first_class['id']}", headers=self.headers).status_code, 409)
        self.assertEqual(self.client.delete(f"/admin/rooms/{self.room['id']}", headers=self.headers).status_code, 409)
        self.assertEqual(self.change_room(status="inactive", capacity=1).status_code, 200)
        self.assertEqual(self.client.get("/admin/room-allocations", headers=self.headers).json()["items"][0]["id"], allocation["id"])

    def test_update_cancel_retains_history_and_atomic_failure(self):
        allocation = self.historical_allocation(self.first_class, self.room)
        other = self.historical_allocation(self.second_class, self.other_room)
        before = self.client.get("/admin/room-allocations", headers=self.headers).json()
        self.assertEqual(self.client.put(f"/admin/room-allocations/{allocation['id']}", headers=self.headers, json={"room_id": self.other_room["id"]}).status_code, 410)
        self.assertEqual(self.cancel(allocation).status_code, 410)
        self.assertEqual(self.cancel(other).status_code, 410)
        self.assertEqual(self.client.get("/admin/room-allocations", headers=self.headers).json(), before)

    def test_completion_releases_room_preserves_history(self):
        allocation = self.historical_allocation(self.first_class, self.room)
        start = self.past_class_day("246", 28)
        ongoing = self.start_class_fixture(self.first_class, start - timedelta(days=start.weekday()))
        self.prepare_one_confirmed_session(ongoing["id"], self.course["id"], room=self.room)
        response = self.complete_fixture(ongoing)
        self.assertEqual(response.status_code, 200, response.text)
        data = self.client.get("/admin/room-allocations", headers=self.headers, params={"class_id": ongoing["id"]}).json()
        self.assertEqual(data["items"][0]["id"], allocation["id"])
        self.assertEqual(data["items"][0]["status"], "active")
        self.assertEqual(self.cancel(allocation).status_code, 410)

    def test_allocation_validation_filters_and_missing_ids(self):
        item = self.historical_allocation(self.first_class, self.room)
        for extra in ({"study_pattern": "357"}, {"shift_code": "evening_2"}, {"status": "cancelled"}, {"class_id": "bad"}, {"room_id": "bad"}):
            self.assertEqual(self.client.post("/admin/room-allocations", headers=self.headers, json={"class_id": self.first_class["id"], "room_id": self.room["id"], **extra}).status_code, 422)
        for resource in ("rooms", "room-allocations"):
            for params in ({"limit": 0}, {"limit": 101}, {"offset": -1}, {"status": "bad"}):
                self.assertEqual(self.client.get(f"/admin/{resource}", headers=self.headers, params=params).status_code, 422)
        data = self.client.get("/admin/room-allocations", headers=self.headers, params={"room_id": self.room["id"], "class_id": self.first_class["id"], "status": "active", "limit": 1}).json()
        self.assertEqual(data["total"], 1)
        self.assertEqual(data["items"][0]["id"], item["id"])
        for value, code in ((str(uuid.uuid4()), 410), ("bad", 422)):
            self.assertEqual(self.client.post(f"/admin/room-allocations/{value}/cancel", headers=self.headers).status_code, code)
            self.assertEqual(self.client.put(f"/admin/room-allocations/{value}", headers=self.headers, json={"room_id": self.room["id"]}).status_code, code)
        self.assertEqual(self.client.delete(f"/admin/rooms/{uuid.uuid4()}", headers=self.headers).status_code, 404)

    def test_all_endpoints_require_active_admin(self):
        allocation = self.historical_allocation(self.first_class, self.room)
        cases = [({}, 401), ({"Authorization": "Bearer invalid"}, 401)]
        for role, status in [("student", "active"), ("teacher", "active"), ("consultant", "active"), ("admin", "pending"), ("admin", "inactive")]:
            cases.append((self.role_headers(role, status), 403))
        for index, (headers, expected) in enumerate(cases):
            with self.subTest(case=index):
                for method, path, body in [
                    ("GET", "/rooms", None), ("GET", f"/rooms/{self.room['id']}", None),
                    ("POST", "/rooms", {"name": "Denied", "capacity": 20}),
                    ("PUT", f"/rooms/{self.room['id']}", {"name": "Denied", "capacity": 20}),
                    ("DELETE", f"/rooms/{self.room['id']}", None), ("GET", "/room-allocations", None),
                    ("POST", "/room-allocations", {"room_id": self.room["id"], "class_id": self.first_class["id"]}),
                    ("PUT", f"/room-allocations/{allocation['id']}", {"room_id": self.other_room["id"]}),
                    ("POST", f"/room-allocations/{allocation['id']}/cancel", None),
                ]:
                    self.assertEqual(self.client.request(method, "/admin" + path, headers=headers, **({"json": body} if body else {})).status_code, expected)

    def test_database_constraints_and_error_rollback(self):
        for model in (Room, RoomAllocation):
            columns = inspect(self.engine).get_columns(model.__tablename__, schema=self.schema if self.postgres else None)
            self.assertEqual({c["name"] for c in columns}, set(model.__table__.columns.keys()))
        self.historical_allocation(self.first_class, self.room)
        for changes in [{"room_id": uuid.UUID(self.other_room["id"])}, {"room_id": uuid.uuid4()}, {"study_pattern": "bad"}]:
            with Session(self.engine) as db:
                db.add(RoomAllocation(**{
                    "class_id": uuid.UUID(self.first_class["id"]), "room_id": uuid.UUID(self.room["id"]), "study_pattern": "246", "shift_code": "evening_1", "status": "active", **changes,
                }))
                with self.assertRaises(IntegrityError): db.commit()
        with Session(self.engine) as db:
            with self.assertRaises(IntegrityError):
                db.execute(delete(Room).where(Room.id == uuid.UUID(self.room["id"])))
                db.commit()
        with patch.object(Session, "commit", side_effect=OperationalError("private", {}, Exception("private"))):
            response = self.client.post("/admin/rooms", headers=self.headers, json={"name": "Uncommitted", "capacity": 20})
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("private", response.text)
        self.assertEqual(self.client.get("/admin/rooms", headers=self.headers, params={"q": "Uncommitted"}).json()["total"], 0)

    def parallel_requests(self, callbacks):
        barrier = Barrier(len(callbacks))
        def run(callback):
            with TestClient(app) as client:
                barrier.wait(timeout=10)
                return callback(client).status_code
        with ThreadPoolExecutor(max_workers=len(callbacks)) as executor:
            return list(executor.map(run, callbacks))

    def test_concurrent_allocation_same_room_or_same_class_postgres(self):
        if not self.postgres: self.skipTest("PostgreSQL required")
        from datetime import date
        first = self.start_class_fixture(self.first_class, date(2026, 11, 2))
        second = self.start_class_fixture(self.second_class, date(2026, 11, 2))
        headers = self.role_headers("consultant", "active")
        def book(client, item, room, day):
            return client.post("/scheduling/week", headers=headers, json={"week_start": "2026-11-02", "items": [{"class_id": item["id"], "room_id": room["id"], "session_date": day, "shift_code": "evening_1"}]})
        with self.clock_before(date(2026, 11, 2)):
            result = self.parallel_requests([lambda client: book(client, first, self.room, "2026-11-02"), lambda client: book(client, second, self.room, "2026-11-02")])
            self.assertEqual(sorted(result), [201, 409])
            result = self.parallel_requests([lambda client: book(client, first, self.room, "2026-11-04"), lambda client: book(client, first, self.other_room, "2026-11-04")])
            self.assertEqual(sorted(result), [201, 409])
        self.assertEqual(self.client.get("/class-sessions", headers=self.headers).json()["total"], 2)

    def test_database_unique_indexes_under_concurrent_inserts_postgres(self):
        if not self.postgres: self.skipTest("PostgreSQL required")
        for same_class in (False, True):
            with Session(self.engine) as db:
                db.execute(delete(RoomAllocation)); db.commit()
            barrier = Barrier(2)
            def insert(index):
                with Session(self.engine) as db:
                    db.add(RoomAllocation(
                        class_id=uuid.UUID((self.first_class if index == 0 or same_class else self.second_class)["id"]),
                        room_id=uuid.UUID((self.other_room if same_class and index == 1 else self.room)["id"]),
                        study_pattern="246", shift_code="evening_1", status="active",
                    ))
                    barrier.wait(timeout=10)
                    try:
                        db.commit(); return "ok"
                    except IntegrityError as exc:
                        db.rollback(); return exc.orig.sqlstate
            with ThreadPoolExecutor(max_workers=2) as executor:
                self.assertEqual(sorted(executor.map(insert, [0, 1])), ["23505", "ok"] if same_class else ["ok", "ok"])

    def test_concurrent_allocation_and_room_capacity_reduction_postgres(self):
        if not self.postgres: self.skipTest("PostgreSQL required")
        results = self.parallel_requests([lambda client: client.post("/admin/room-allocations", headers=self.headers, json={"class_id": self.first_class["id"], "room_id": self.room["id"]}),
                                          lambda client: client.put(f"/admin/rooms/{self.room['id']}", headers=self.headers, json={"name": self.room["name"], "capacity": 19, "status": "active"})])
        self.assertEqual(results, [410, 200])
        self.assertEqual(self.client.get("/admin/room-allocations", headers=self.headers).json()["total"], 0)
        self.assertEqual(self.client.get(f"/admin/rooms/{self.room['id']}", headers=self.headers).json()["capacity"], 19)

    def test_concurrent_allocation_and_schedule_change_postgres(self):
        if not self.postgres: self.skipTest("PostgreSQL required")
        body = {**{key: self.first_class[key] for key in (*self.class_data.keys(), "status")}, "study_pattern": "357"}
        results = self.parallel_requests([lambda client: client.post("/admin/room-allocations", headers=self.headers, json={"class_id": self.first_class["id"], "room_id": self.room["id"]}),
                                          lambda client: client.put(f"/admin/classes/{self.first_class['id']}", headers=self.headers, json=body)])
        self.assertEqual(results, [410, 409])
        self.assertEqual(self.client.get(f"/admin/classes/{self.first_class['id']}", headers=self.headers).json()["study_pattern"], "246")
        self.assertEqual(self.client.get("/admin/room-allocations", headers=self.headers).json()["total"], 0)

    def test_migration_upgrade_downgrade_in_temporary_database(self):
        temporary = create_engine("sqlite://")
        self.addCleanup(temporary.dispose)
        with temporary.begin() as connection, Operations.context(MigrationContext.configure(connection)):
            load_migration().upgrade()
            load_migration("b715da809e23_create_english_classes.py").upgrade()
            migration = load_migration("c926e4f310ab_create_rooms_allocations.py")
            migration.upgrade(); migration.downgrade()
            self.assertNotIn("rooms", inspect(connection).get_table_names())
            self.assertIn("english_classes", inspect(connection).get_table_names())
            migration.upgrade()


if __name__ == "__main__":
    unittest.main()
