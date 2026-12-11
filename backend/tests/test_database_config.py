"""Configuration of the application database target (primary or verified demo). No connection is made."""
import os
import unittest
from unittest.mock import MagicMock, patch

from app.database import DatabaseConfigError, PRIMARY_DATABASE_URL, configured_url, describe_url, engine, verify_database_connection
from conftest import require_isolated_postgres

DEMO = "postgresql+psycopg://english_demo:placeholder-secret@127.0.0.1:5434/english_center_demo"
KEYS = ("PORORO_DATABASE_URL", "PORORO_DATABASE_MODE", "DB_PASSWORD")


def environment(**values):
    return {**{key: value for key, value in os.environ.items() if key not in KEYS}, **values}


class DatabaseConfigTests(unittest.TestCase):
    def resolve(self, **values):
        with patch.dict(os.environ, environment(**values), clear=True), patch("app.database.dotenv_values", return_value={}):
            return configured_url()

    def test_direct_start_reads_demo_file_without_shell_variables(self):
        with patch.dict(os.environ, environment(), clear=True), patch("app.database.dotenv_values", return_value={
            "PORORO_DATABASE_MODE": "demo", "PORORO_DATABASE_URL": DEMO,
        }):
            mode, url = configured_url()
        self.assertEqual((mode, url.host, url.port, url.database, url.username),
                         ("demo", "127.0.0.1", 5434, "english_center_demo", "english_demo"))

    def test_missing_demo_file_never_uses_old_db_password(self):
        with self.assertRaises(DatabaseConfigError):
            self.resolve(DB_PASSWORD="placeholder")

    def test_verified_demo_database_is_used(self):
        for extra in ({}, {"PORORO_DATABASE_MODE": "demo"}, {"PORORO_DATABASE_MODE": "DEMO"}):
            with self.subTest(**extra):
                mode, url = self.resolve(PORORO_DATABASE_URL=DEMO, DB_PASSWORD="placeholder", **extra)
                self.assertEqual((mode, url.port, url.database), ("demo", 5434, "english_center_demo"))

    def test_demo_mode_never_falls_back_to_the_primary_database(self):
        for values in ({"PORORO_DATABASE_MODE": "demo"}, {"PORORO_DATABASE_MODE": "demo", "PORORO_DATABASE_URL": "  "}, {"PORORO_DATABASE_URL": ""}):
            with self.subTest(**values), self.assertRaises(DatabaseConfigError) as caught:
                self.resolve(DB_PASSWORD="placeholder", **values)
            self.assertIn("refusing to fall back", str(caught.exception))

    def test_unknown_mode_is_refused(self):
        with self.assertRaises(DatabaseConfigError):
            self.resolve(PORORO_DATABASE_MODE="production", DB_PASSWORD="placeholder")

    def test_unsafe_demo_urls_are_refused(self):
        prefix = "postgresql+psycopg://english_demo:placeholder-secret@"
        cases = (
            (f"{prefix}127.0.0.1:5432/english_center_demo", "primary PostgreSQL server"),
            (f"{prefix}localhost:5432/pororo_demo", "primary PostgreSQL server"),
            (f"{prefix}[::1]:5432/pororo_demo", "primary PostgreSQL server"),
            (f"{prefix}127.0.0.1:5434/english_center", "ending in _demo"),
            (f"{prefix}127.0.0.1:5433/english_center_test", "ending in _demo"),
            (f"{prefix}127.0.0.1/english_center_demo", "explicit port"),
            (f"{prefix}db.example.com:5434/english_center_demo", "local PostgreSQL host"),
            (f"{DEMO}?host=10.0.0.5", "connection overrides"),
            (f"{DEMO}?dbname=english_center", "connection overrides"),
            ("postgresql://english_demo:placeholder-secret@127.0.0.1:5434/english_center_demo", "postgresql+psycopg"),
            ("sqlite:///english_center_demo", "postgresql+psycopg"),
            ("not a database url", "valid database URL"),
            (f"{prefix}127.0.0.1:5435/english_center_demo", "must use english_demo"),
            ("postgresql+psycopg://wrong:secret@127.0.0.1:5434/english_center_demo", "must use english_demo"),
            ("postgresql+psycopg://english_demo@127.0.0.1:5434/english_center_demo", "with a password"),
        )
        for raw, fragment in cases:
            with self.subTest(target=raw.rsplit("@", 1)[-1]), self.assertRaises(DatabaseConfigError) as caught:
                self.resolve(PORORO_DATABASE_URL=raw, DB_PASSWORD="placeholder")
            self.assertIn(fragment, str(caught.exception))
            self.assertNotIn("placeholder-secret", str(caught.exception))

    def test_log_description_masks_the_password(self):
        _, url = self.resolve(PORORO_DATABASE_URL=DEMO)
        text = describe_url(url)
        self.assertNotIn("placeholder-secret", text)
        self.assertIn("127.0.0.1:5434/english_center_demo", text)

    def test_primary_reference_has_no_password(self):
        self.assertIsNone(PRIMARY_DATABASE_URL.password)

    def test_bad_credentials_stop_startup_without_exposing_password(self):
        with patch("app.database.engine.connect", side_effect=RuntimeError("secret credentials")):
            with self.assertRaises(DatabaseConfigError) as caught:
                verify_database_connection()
        self.assertNotIn("secret credentials", str(caught.exception))

    def test_connected_identity_must_match(self):
        connection = MagicMock()
        connection.execute.return_value.one.return_value = ("wrong_database", "english_demo")
        with patch("app.database.engine.connect") as connect:
            connect.return_value.__enter__.return_value = connection
            with self.assertRaises(DatabaseConfigError):
                verify_database_connection()

    def test_application_engine_cannot_connect_to_demo_during_pytest(self):
        with self.assertRaisesRegex(RuntimeError, "Automated tests"):
            with engine.connect():
                self.fail("The test engine connected to the persistent demo")

    def test_connection_guard_only_accepts_isolated_test_database(self):
        dialect = MagicMock(name="postgresql")
        dialect.name = "postgresql"
        require_isolated_postgres(dialect, None, [], {
            "host": "127.0.0.1", "port": 5433, "dbname": "english_center_test",
        })
        for port, name in ((5432, "english_center"), (5434, "english_center_demo")):
            with self.subTest(port=port), self.assertRaises(RuntimeError):
                require_isolated_postgres(dialect, None, [], {
                    "host": "127.0.0.1", "port": port, "dbname": name,
                })


if __name__ == "__main__":
    unittest.main()
