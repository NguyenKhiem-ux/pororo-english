"""Pure policy checks; no database, account or persistent fixture. Not run during implementation."""
import unittest
from datetime import datetime, time
from types import SimpleNamespace
from unittest.mock import patch

from app.services.scheduling_rules import cancellation_issue, room_change_issue
from app.services.session_lifecycle import LOCAL_TIMEZONE


class SessionPolicyTests(unittest.TestCase):
    def test_cancellation_boundaries_and_attendance_protection(self):
        # Evaluate exact boundaries using only in-memory attributes read by the policy.
        at = datetime(2030, 1, 7, 18, 0, tzinfo=LOCAL_TIMEZONE)
        session = SimpleNamespace(
            english_class=SimpleNamespace(status="pending"), confirmed_at=None,
            status="scheduled", session_date=at.date(), shift_code="evening_1",
            start_time=time(18), end_time=time(19, 45),
        )
        for role in ("admin", "consultant"):
            for hour, minute in ((17, 59), (18, 0), (19, 44)):
                with self.subTest(role=role, hour=hour, minute=minute):
                    self.assertIsNone(cancellation_issue(session, role, False, at.replace(hour=hour, minute=minute)))
            self.assertIsNotNone(cancellation_issue(session, role, True, at))
        self.assertIsNotNone(cancellation_issue(session, "consultant", False, at.replace(hour=19, minute=45)))
        self.assertIsNone(cancellation_issue(session, "admin", False, at.replace(hour=19, minute=45)))
        for role in ("teacher", "student"):
            self.assertIsNotNone(cancellation_issue(session, role, False, at))
        session.confirmed_at = at
        self.assertIsNotNone(cancellation_issue(session, "admin", False, at))
        session.confirmed_at = None
        session.status = "cancelled"
        self.assertIsNotNone(cancellation_issue(session, "admin", False, at))
        session.status = "completed"  # Legacy completed without confirmation is not proof of teaching.
        self.assertIsNone(cancellation_issue(session, "admin", False, at.replace(hour=20)))
        session.english_class.status = "completed"
        self.assertIsNotNone(cancellation_issue(session, "admin", False, at))

    def test_room_change_keeps_admin_exception_and_confirmation_lock(self):
        at = datetime(2030, 1, 7, 18, 0, tzinfo=LOCAL_TIMEZONE)
        session = SimpleNamespace(
            english_class=SimpleNamespace(status="ongoing"), confirmed_at=None,
            status="scheduled", session_date=at.date(), shift_code="evening_1",
        )
        with patch("app.services.scheduling_rules.current_time", return_value=at):
            self.assertIsNotNone(room_change_issue(session, "consultant", False))
            self.assertIsNone(room_change_issue(session, "admin", False))
            self.assertIsNotNone(room_change_issue(session, "admin", True))
            session.confirmed_at = at
            self.assertIsNotNone(room_change_issue(session, "admin", False))


if __name__ == "__main__":
    unittest.main()
