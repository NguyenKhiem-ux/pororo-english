"""Safety check shared by every test module that writes to PostgreSQL."""
import os

from sqlalchemy.engine import URL, make_url


LOOPBACK_HOSTS = {"localhost", "127.0.0.1", "::1"}


def server_address(url: URL) -> tuple[str, int]:
    host = (url.host or "localhost").lower()
    return ("loopback" if host in LOOPBACK_HOSTS else host, url.port or 5432)


def require_test_database_url(primary: URL) -> URL:
    """Return TEST_DATABASE_URL only when it targets a separate PostgreSQL server.

    `primary` is the URL the application is configured with. The fixed primary server is refused as
    well, so pointing the application at the demo database (PORORO_DATABASE_URL) never lets a writing
    test reach the primary PostgreSQL server.
    """
    from app.database import PRIMARY_DATABASE_URL

    raw_url = os.getenv("TEST_DATABASE_URL")
    if not raw_url:
        raise RuntimeError("PostgreSQL tests require a separate TEST_DATABASE_URL")
    test_url = make_url(raw_url)
    if test_url.drivername != "postgresql+psycopg" or test_url.query:
        raise RuntimeError("Refusing PostgreSQL tests: use postgresql+psycopg without connection overrides")
    if (test_url.host not in LOOPBACK_HOSTS or test_url.port != 5433 or
            test_url.database != "english_center_test"):
        raise RuntimeError("Refusing PostgreSQL tests: only english_center_test on local port 5433 is allowed")
    if not test_url.database or "test" not in test_url.database.lower():
        raise RuntimeError("Refusing PostgreSQL tests: the database name must contain 'test'")
    if server_address(test_url) in {server_address(primary), server_address(PRIMARY_DATABASE_URL)}:
        raise RuntimeError("Refusing PostgreSQL tests on the primary PostgreSQL server")
    return test_url
