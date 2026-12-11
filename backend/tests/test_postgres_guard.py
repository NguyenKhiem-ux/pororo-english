import os
import unittest
from unittest.mock import patch

from sqlalchemy.engine import make_url

from postgres_guard import require_test_database_url


PRIMARY = make_url("postgresql+psycopg://app:placeholder@127.0.0.1:5432/english_center")


class PostgresGuardTests(unittest.TestCase):
    def resolve(self, url):
        with patch.dict(os.environ, {"TEST_DATABASE_URL": url}):
            return require_test_database_url(PRIMARY)

    def test_accepts_database_on_separate_server(self):
        url = self.resolve("postgresql+psycopg://tester:placeholder@127.0.0.1:5433/english_center_test")
        self.assertEqual((url.port, url.database), (5433, "english_center_test"))

    def test_requires_explicit_url(self):
        with patch.dict(os.environ):
            os.environ.pop("TEST_DATABASE_URL", None)
            with self.assertRaises(RuntimeError):
                require_test_database_url(PRIMARY)

    def test_rejects_primary_database(self):
        with self.assertRaises(RuntimeError):
            self.resolve("postgresql+psycopg://app:placeholder@127.0.0.1:5432/english_center")

    def test_rejects_any_database_on_primary_server(self):
        for host in ("127.0.0.1:5432", "localhost:5432", "[::1]:5432", "localhost"):
            with self.subTest(host=host), self.assertRaises(RuntimeError):
                self.resolve(f"postgresql+psycopg://tester:placeholder@{host}/english_center_test")

    def test_demo_application_url_does_not_unlock_the_primary_server(self):
        # When the backend runs on the demo database, the guard still refuses the fixed primary server.
        demo = make_url("postgresql+psycopg://demo:placeholder@127.0.0.1:5434/english_center_demo")
        for target in ("127.0.0.1:5432/english_center_test", "127.0.0.1:5434/english_center_test"):
            with self.subTest(target=target), patch.dict(os.environ, {"TEST_DATABASE_URL": f"postgresql+psycopg://tester:placeholder@{target}"}), \
                    self.assertRaises(RuntimeError):
                require_test_database_url(demo)

    def test_rejects_database_name_without_test(self):
        with self.assertRaises(RuntimeError):
            self.resolve("postgresql+psycopg://tester:placeholder@127.0.0.1:5433/english_center")

    def test_rejects_demo_port_and_connection_overrides(self):
        for url in (
            "postgresql+psycopg://tester:placeholder@127.0.0.1:5434/english_center_test",
            "postgresql+psycopg://tester:placeholder@127.0.0.1:5433/english_center_test?dbname=english_center_demo",
            "postgresql+psycopg://tester:placeholder@127.0.0.1:5433/english_center_test?port=5434",
            "postgresql+psycopg://tester:placeholder@127.0.0.1:5433/english_center_test?service=demo",
        ):
            with self.subTest(url=url), self.assertRaises(RuntimeError):
                self.resolve(url)


if __name__ == "__main__":
    unittest.main()
