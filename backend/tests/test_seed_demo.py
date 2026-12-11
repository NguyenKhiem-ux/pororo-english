import os
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from test_courses import CourseTestCase

from app.models.class_session import ClassSession
from app.models.class_session_room_change import ClassSessionRoomChange
from app.models.english_class import EnglishClass
from app.models.enrollment import Enrollment
from app.models.learning_result import LearningResult
from app.models.room import Room
from app.models.room_allocation import RoomAllocation
from app.models.user import User
from app.services.session_lifecycle import session_progress
from scripts import seed_demo


PASSWORD = "demo-seed-test-password"
URL_PREFIX = "postgresql+psycopg://seed:invalid@"
TEST_URL = f"{URL_PREFIX}127.0.0.1:5433/english_center_test"
DEMO_URL = "postgresql+psycopg://english_demo:invalid@127.0.0.1:5434/english_center_demo"


class SeedDemoBase(CourseTestCase):
    def setUp(self):
        super().setUp()
        for name, stub in (("hash_password", lambda value: f"hashed:{value}"),
                           ("verify_password", lambda value, hashed: hashed == f"hashed:{value}")):
            patcher = patch.object(seed_demo, name, stub)
            patcher.start()
            self.addCleanup(patcher.stop)

    def seed(self):
        self.empty_fixture()
        with Session(self.engine, autoflush=False) as db:
            seed_demo.create_demo(db, PASSWORD)
            db.commit()

    def empty_fixture(self):
        with Session(self.engine) as db:
            admin = db.get(User, self.admin.id)
            if admin is not None:
                db.delete(admin)
                db.commit()

    def validate(self):
        with Session(self.engine, autoflush=False) as db:
            seed_demo.validate(db, seed_demo.demo_state(db), PASSWORD)

    def assert_invalid(self, fragment):
        with self.assertRaises(seed_demo.SeedError) as caught:
            self.validate()
        self.assertIn(fragment, str(caught.exception))

    def class_id(self, key):
        return seed_demo.seed_id(EnglishClass, key)

    def room_id(self, key):
        with Session(self.engine) as db:
            return db.scalar(select(Room.id).where(Room.name == seed_demo.ROOMS[key][0]))

    def scheduled_session_id(self, key):
        class_id = self.class_id(key)
        with Session(self.engine) as db:
            return db.scalar(select(ClassSession.id).where(
                ClassSession.class_id == class_id, ClassSession.status == "scheduled",
            ).order_by(ClassSession.session_date).limit(1))

    def change_session(self, session_id, **values):
        with Session(self.engine) as db:
            session = db.get(ClassSession, session_id)
            for field, value in values.items():
                setattr(session, field, value)
            db.commit()

    def active_allocation(self, key):
        class_id = self.class_id(key)
        with Session(self.engine, expire_on_commit=False) as db:
            row = db.scalar(select(RoomAllocation).where(
                RoomAllocation.class_id == class_id, RoomAllocation.status == "active",
            ))
            if row is None:
                item = db.get(EnglishClass, class_id)
                row = RoomAllocation(class_id=class_id, room_id=self.room_id(seed_demo.CLASSES[key][3]),
                                     study_pattern=item.study_pattern, shift_code=item.shift_code)
                db.add(row); db.commit()
            return row

    def cancel_preference(self, key):
        allocation_id = self.active_allocation(key).id
        with Session(self.engine) as db:
            allocation = db.get(RoomAllocation, allocation_id)
            allocation.status, allocation.cancelled_at = "cancelled", datetime.now(timezone.utc)
            db.commit()


class SeedDemoDataTests(SeedDemoBase):
    def test_empty_database_gets_one_natural_admin(self):
        with Session(self.engine) as db:
            db.delete(db.get(User, self.admin.id))
            db.commit()
        self.seed()
        with Session(self.engine) as db:
            state = seed_demo.demo_state(db)
            seed_demo.validate(db, state, PASSWORD, strict=True, verify_admin=True)
            self.assertEqual(state[0]["admin"].full_name, "Quản trị viên")
            self.assertEqual(state[0]["admin"].email, "admin@pororo.demo")
            self.assertEqual(db.scalar(select(func.count()).select_from(User).where(User.role == "admin")), 1)

    def test_existing_admin_identity_and_password_are_preserved(self):
        original = (self.admin.id, self.admin.email, self.admin.password_hash)
        with Session(self.engine) as db:
            with self.assertRaisesRegex(seed_demo.SeedError, "not empty"):
                seed_demo.create_demo(db, PASSWORD)
            db.rollback()
        with Session(self.engine) as db:
            admin = db.scalar(select(User).where(User.role == "admin"))
            self.assertEqual((admin.id, admin.email, admin.password_hash), original)
            self.assertEqual(db.scalar(select(func.count()).select_from(User).where(User.role == "admin")), 1)
            self.assertEqual(db.scalar(select(func.count()).select_from(User)), 1)

    def test_seed_creates_a_dataset_that_passes_validation(self):
        self.seed()
        self.validate()
        with Session(self.engine) as db:
            statuses = dict(db.execute(select(ClassSession.status, func.count()).group_by(ClassSession.status)).all())
            self.assertEqual(statuses["cancelled"], 2)
            self.assertEqual(statuses["completed"], 47)
            self.assertEqual(statuses["scheduled"], 5)
            anchor = seed_demo.monday_today()
            # A weekend run can place all five unconfirmed lessons in the following week.
            self.assertTrue(all(seed_demo.slot_start(row.session_date, row.shift_code) > datetime.now(seed_demo.LOCAL_TIMEZONE)
                                for row in db.scalars(select(ClassSession).where(ClassSession.status == "scheduled")).unique()))
            self.assertEqual(db.scalar(select(func.count()).select_from(User).where(User.email.like("%@" + seed_demo.DOMAIN))), 47)
            self.assertEqual(db.scalar(select(func.count()).select_from(Enrollment)), len(seed_demo.ENROLLMENTS) + 1)
            self.assertEqual(db.scalar(select(func.count()).select_from(RoomAllocation)), 0)
            for key, spec in seed_demo.CLASSES.items():
                item = db.get(EnglishClass, self.class_id(key))
                if item.status == "pending":
                    self.assertEqual(db.scalar(select(func.count()).select_from(ClassSession).where(ClassSession.class_id == item.id)), 0)
                else:
                    if item.status != "cancelled":
                        self.assertEqual(item.start_date, anchor + timedelta(days=spec[7] + (1 if item.study_pattern == "357" else 0)))
            finished = db.get(EnglishClass, self.class_id("h"))
            self.assertEqual(session_progress(db, finished).completed_sessions, finished.total_sessions_snapshot)
            self.assertEqual({row.outcome_status for row in db.scalars(select(LearningResult).where(
                LearningResult.class_id == finished.id)).unique()}, {"passed", "failed"})
            self.assertTrue(all(row.final_score is not None for row in db.scalars(select(LearningResult).where(LearningResult.class_id == finished.id)).unique()))
            self.assertEqual(db.scalar(select(func.count()).select_from(ClassSessionRoomChange)), 1)
            makeup = db.scalar(select(ClassSession).where(ClassSession.makeup_for_session_id.is_not(None)))
            self.assertEqual(db.get(ClassSession, makeup.makeup_for_session_id).status, "cancelled")

    def test_new_sessions_do_not_depend_on_the_preferred_room(self):
        self.seed()
        with Session(self.engine) as db:
            sessions = db.scalars(select(ClassSession)).unique().all()
            self.assertEqual(db.scalar(select(func.count()).select_from(RoomAllocation)), 0)
            self.assertTrue(all(session.room_allocation_id is None for session in sessions))
            change = db.scalar(select(ClassSessionRoomChange))
            self.assertNotEqual(change.old_room_id, change.new_room_id)
            self.assertEqual(db.get(ClassSession, change.session_id).room_id, change.new_room_id)

    def test_replacing_the_preferred_room_keeps_the_demo_valid(self):
        self.seed()
        old, room_id = self.active_allocation("a"), self.room_id("room3")
        self.cancel_preference("a")
        with Session(self.engine) as db:
            db.add(RoomAllocation(room_id=room_id, class_id=old.class_id, study_pattern=old.study_pattern,
                                  shift_code=old.shift_code, status="active"))
            db.commit()
        self.validate()

    def test_cancelling_the_preferred_room_keeps_the_demo_valid(self):
        self.seed()
        self.cancel_preference("b")
        self.validate()

    def test_changing_the_room_of_a_session_keeps_the_demo_valid(self):
        self.seed()
        self.change_session(self.scheduled_session_id("c"), room_id=self.room_id("room1"))
        self.validate()

    def test_older_sessions_may_keep_their_allocation_link(self):
        self.seed()
        self.change_session(self.scheduled_session_id("a"), room_allocation_id=self.active_allocation("a").id)
        self.validate()

    def test_link_to_the_preferred_room_of_another_class_is_invalid(self):
        self.seed()
        self.change_session(self.scheduled_session_id("a"), room_allocation_id=self.active_allocation("b").id)
        self.assert_invalid("another class's preferred room")

    def test_room_change_history_must_match_the_current_room(self):
        self.seed()
        with Session(self.engine) as db:
            room = Room(name="Not a demo room", capacity=30, status="active")
            db.add(room)
            db.commit()
            room_id = room.id
        self.change_session(self.scheduled_session_id("a"), room_id=room_id)
        self.assert_invalid("Current room differs from room change history")

    def test_reapply_preserves_edits_and_intentional_deletions(self):
        self.seed()
        with Session(self.engine) as db:
            item = db.get(EnglishClass, self.class_id("b"))
            item.name = "A1-02 điều chỉnh"
            student = db.scalar(select(User).where(User.email == seed_demo.address("student40")))
            db.delete(student)
            db.commit()
        with Session(self.engine) as db:
            state = seed_demo.demo_state(db)
            self.assertIsNotNone(state)
            self.assertEqual(state[3]["b"].name, "A1-02 điều chỉnh")
            self.assertIsNone(state[0]["student40"])
            seed_demo.validate(db, state, PASSWORD)
            self.assertEqual(db.scalar(select(func.count()).select_from(User).where(User.email.like("%@" + seed_demo.DOMAIN))), 46)

    def test_apply_twice_does_not_duplicate_or_reset_data(self):
        self.empty_fixture()
        with patch.dict(os.environ, {"DEMO_SEED_PASSWORD": PASSWORD}), \
                patch("sys.argv", ["seed_demo", "--apply"]), \
                patch.object(seed_demo, "database_engine", return_value=self.engine), \
                patch.object(seed_demo, "check_revision", return_value="head"), \
                patch.object(seed_demo, "require_connected_target"), \
                patch.object(self.engine, "dispose"), patch("builtins.print"):
            self.assertEqual(seed_demo.main(), 0)
            with Session(self.engine) as db:
                original_a = db.get(EnglishClass, self.class_id("a")).name
                item = db.get(EnglishClass, self.class_id("b"))
                item.name = "A1-02 đã chỉnh sửa"
                db.commit()
            self.assertEqual(seed_demo.main(), 0)
        with Session(self.engine) as db:
            self.assertEqual(db.scalar(select(func.count()).select_from(User).where(
                User.email.like("%@" + seed_demo.DOMAIN))), 47)
            self.assertEqual(db.scalar(select(func.count()).select_from(EnglishClass)), 8)
            self.assertEqual(db.get(EnglishClass, self.class_id("a")).name, original_a)
            self.assertEqual(db.scalar(select(EnglishClass.name).where(
                EnglishClass.name == "A1-02 đã chỉnh sửa")), "A1-02 đã chỉnh sửa")


class SeedDemoRuleTests(SeedDemoBase):
    def assert_rejected_plan(self, plan, reason_code):
        with patch.object(seed_demo, "SESSIONS", plan), self.assertRaises(HTTPException) as caught:
            self.seed()
        self.assertEqual(caught.exception.reason_code, reason_code)

    def test_wrong_weekday_is_rejected(self):
        self.assert_rejected_plan({"a": ((1, False, "room1"),)}, "WRONG_WEEKDAY")

    def test_confirmed_lesson_must_still_follow_the_timetable(self):
        self.assert_rejected_plan({"a": ((1, True, "room1"),)}, "WRONG_WEEKDAY")

    def test_past_unconfirmed_session_is_rejected(self):
        self.assert_rejected_plan({"a": ((2, False, "room1"),)}, "SLOT_STARTED")

    def test_two_sessions_of_a_class_cannot_share_a_slot(self):
        self.assert_rejected_plan({"a": ((35, False, "room1"), (35, False, "room2"))}, "CLASS_BUSY")


class SeedDemoTargetTests(SeedDemoBase):
    @staticmethod
    def seed_environment(**values):
        keys = ("DEMO_SEED_ENV", "DEMO_SEED_DATABASE_URL", "DEMO_SEED_PASSWORD")
        return {**{key: value for key, value in os.environ.items() if key not in keys}, **values}

    def engine_for(self, *, write=False, **environment):
        with patch.dict(os.environ, self.seed_environment(**environment), clear=True), patch.object(seed_demo, "create_engine") as create:
            try:
                return seed_demo.database_engine(write=write), create
            except seed_demo.SeedError as exc:
                create.assert_not_called()
                return str(exc), create

    def test_unsafe_targets_are_refused_before_connecting(self):
        cases = (
            ({}, "DEMO_SEED_ENV"),
            ({"DEMO_SEED_ENV": "production", "DEMO_SEED_DATABASE_URL": TEST_URL}, "DEMO_SEED_ENV"),
            ({"DEMO_SEED_ENV": "test"}, "DEMO_SEED_DATABASE_URL"),
            ({"DEMO_SEED_ENV": "test", "DEMO_SEED_DATABASE_URL": "postgresql+psycopg://seed:invalid@127.0.0.1:5433/english_center"}, "_test"),
            ({"DEMO_SEED_ENV": "test", "DEMO_SEED_DATABASE_URL": "postgresql+psycopg://seed:invalid@db.example.com:5432/demo_test"}, "local"),
            ({"DEMO_SEED_ENV": "test", "DEMO_SEED_DATABASE_URL": "sqlite:///demo_test"}, "PostgreSQL"),
        )
        for environment, fragment in cases:
            with self.subTest(environment=environment.get("DEMO_SEED_ENV"), fragment=fragment):
                message, _ = self.engine_for(**environment)
                self.assertIn(fragment, message)

    def test_separate_test_database_is_accepted(self):
        _, create = self.engine_for(DEMO_SEED_ENV="test", DEMO_SEED_DATABASE_URL=TEST_URL)
        create.assert_called_once()
        self.assertEqual(create.call_args.args[0].database, "english_center_test")

    def test_apply_requires_an_explicitly_named_database(self):
        for environment in ("local", "development", "test"):
            with self.subTest(environment=environment):
                message, create = self.engine_for(write=True, DEMO_SEED_ENV=environment)
                self.assertIn("DEMO_SEED_DATABASE_URL", message)
                create.assert_not_called()

    def test_apply_refuses_the_primary_database_and_unverifiable_targets(self):
        cases = (
            (f"{URL_PREFIX}127.0.0.1:5432/english_center", "_demo or _test"),
            (f"{URL_PREFIX}127.0.0.1:5432/pororo_demo", "primary"),
            (f"{URL_PREFIX}localhost:5432/pororo_test", "primary"),
            (f"{URL_PREFIX}[::1]:5432/pororo_demo", "primary"),
            (f"{URL_PREFIX}127.0.0.1/pororo_demo", "explicit port"),
            (f"{URL_PREFIX}127.0.0.1:5433", "_demo or _test"),
            (f"{URL_PREFIX}127.0.0.1:5433/english_center_copy", "_demo or _test"),
            (f"{DEMO_URL}?host=db.example.com", "connection overrides"),
            (f"{DEMO_URL}?service=production", "connection overrides"),
            (f"{URL_PREFIX}db.example.com:5433/pororo_demo", "local"),
            (f"{URL_PREFIX}/pororo_demo", "local"),
            ("sqlite:///pororo_demo", "PostgreSQL"),
            ("not a database url", "valid database URL"),
        )
        for url, fragment in cases:
            with self.subTest(fragment=fragment, target=url.rsplit("@", 1)[-1]):
                message, create = self.engine_for(write=True, DEMO_SEED_ENV="local", DEMO_SEED_DATABASE_URL=url)
                self.assertIn(fragment, message)
                self.assertNotIn("invalid", message)
                create.assert_not_called()

    def test_apply_accepts_a_separate_demo_or_test_database(self):
        for environment, url in (("local", DEMO_URL), ("test", TEST_URL)):
            with self.subTest(target=url.rsplit("/", 1)[-1]):
                _, create = self.engine_for(write=True, DEMO_SEED_ENV=environment, DEMO_SEED_DATABASE_URL=url)
                create.assert_called_once()

    def test_read_only_modes_require_an_explicit_database(self):
        # Decision of 22/11/2026: --dry-run and --validate no longer fall back to the application database.
        for environment in ("local", "development", "test"):
            with self.subTest(environment=environment):
                message, create = self.engine_for(DEMO_SEED_ENV=environment)
                self.assertIn("DEMO_SEED_DATABASE_URL", message)
                create.assert_not_called()

    def test_read_only_modes_refuse_the_primary_server(self):
        for url in (f"{URL_PREFIX}127.0.0.1:5432/english_center", f"{URL_PREFIX}localhost:5432/pororo_demo", f"{URL_PREFIX}127.0.0.1/pororo_demo"):
            with self.subTest(target=url.rsplit("@", 1)[-1]):
                message, create = self.engine_for(DEMO_SEED_ENV="local", DEMO_SEED_DATABASE_URL=url)
                self.assertIn("primary", message)
                self.assertNotIn("invalid", message)
                create.assert_not_called()

    def test_demo_database_on_its_own_port_is_accepted_in_every_mode(self):
        url = DEMO_URL
        for write in (False, True):
            with self.subTest(write=write):
                _, create = self.engine_for(write=write, DEMO_SEED_ENV="development", DEMO_SEED_DATABASE_URL=url)
                create.assert_called_once()
                self.assertEqual((create.call_args.args[0].port, create.call_args.args[0].database), (5434, "english_center_demo"))

    def test_local_mode_refuses_another_demo_database(self):
        message, create = self.engine_for(write=True, DEMO_SEED_ENV="local",
                                          DEMO_SEED_DATABASE_URL=f"{URL_PREFIX}127.0.0.1:5433/pororo_demo")
        self.assertIn("english_center_demo", message)
        create.assert_not_called()

    def test_dry_run_stops_before_connecting_without_a_named_database(self):
        environment = self.seed_environment(DEMO_SEED_ENV="local")
        with patch.dict(os.environ, environment, clear=True), patch("sys.argv", ["seed_demo", "--dry-run"]), \
                patch.object(seed_demo, "create_engine") as create, patch("builtins.print") as output:
            self.assertEqual(seed_demo.main(), 1)
        create.assert_not_called()
        self.assertIn("DEMO_SEED_DATABASE_URL", output.call_args.args[0])

    def test_apply_stops_before_connecting_without_a_named_database(self):
        environment = self.seed_environment(DEMO_SEED_ENV="local", DEMO_SEED_PASSWORD=PASSWORD)
        with patch.dict(os.environ, environment, clear=True), patch("sys.argv", ["seed_demo", "--apply"]), \
                patch.object(seed_demo, "create_engine") as create, patch("builtins.print") as output:
            self.assertEqual(seed_demo.main(), 1)
        create.assert_not_called()
        self.assertIn("DEMO_SEED_DATABASE_URL", output.call_args.args[0])

    def test_apply_checks_the_connected_database_before_writing(self):
        engine, session = MagicMock(url=make_url(DEMO_URL)), MagicMock()
        session.__enter__.return_value = session
        session.scalar.return_value = "english_center"
        with patch.dict(os.environ, {"DEMO_SEED_PASSWORD": PASSWORD}), patch("sys.argv", ["seed_demo", "--apply"]), \
                patch.object(seed_demo, "database_engine", return_value=engine) as target, \
                patch.object(seed_demo, "check_revision", return_value="head"), patch.object(seed_demo, "Session", return_value=session), \
                patch.object(seed_demo, "demo_state") as state, patch.object(seed_demo, "create_demo") as create, patch("builtins.print"):
            self.assertEqual(seed_demo.main(), 1)
        target.assert_called_once_with(write=True)
        state.assert_not_called()
        create.assert_not_called()

    def test_connected_database_may_match_the_named_target(self):
        session = MagicMock()
        session.scalar.return_value = "english_center_demo"
        seed_demo.require_connected_target(session, make_url(DEMO_URL))
