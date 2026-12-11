import os
from pathlib import Path

from dotenv import dotenv_values, load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL, make_url
from sqlalchemy.exc import ArgumentError

# Đọc file .env ở thư mục gốc dự án
ROOT_DIR = Path(__file__).resolve().parents[2]
load_dotenv(ROOT_DIR / ".env")

LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}
# The primary database. It is the reference every safety check compares against, whatever the
# application is currently connected to, so switching to the demo database never weakens a guard.
PRIMARY_DATABASE_URL = URL.create(
    drivername="postgresql+psycopg",
    username="english_app",
    host="127.0.0.1",
    port=5432,
    database="english_center",
)
DEMO_URL_ENV = "PORORO_DATABASE_URL"
DEMO_MODE_ENV = "PORORO_DATABASE_MODE"
DEMO_DATABASE_SUFFIX = "_demo"
# URL options that could send the driver to a different server or database than the URL names.
REDIRECTING_URL_OPTIONS = {"host", "hostaddr", "port", "dbname", "service", "servicefile"}


class DatabaseConfigError(RuntimeError):
    """The database configuration is unsafe or incomplete; the application must not start."""


def server_address(url: URL) -> tuple[str, int]:
    host = (url.host or "localhost").lower()
    return ("loopback" if host in LOOPBACK_HOSTS else host, url.port or 5432)


def describe_url(url: URL) -> str:
    """A log-safe description of a database target (the password is masked)."""
    return url.render_as_string(hide_password=True)


def verified_demo_url(raw_url: str) -> URL:
    """Accept only a local demo database that is provably not the primary PostgreSQL server."""
    try:
        url = make_url(raw_url)
    except (ArgumentError, ValueError):
        raise DatabaseConfigError(f"{DEMO_URL_ENV} is not a valid database URL") from None
    if url.drivername != "postgresql+psycopg":
        raise DatabaseConfigError(f"{DEMO_URL_ENV} must use postgresql+psycopg")
    if (url.host or "").lower() not in LOOPBACK_HOSTS:
        raise DatabaseConfigError(f"{DEMO_URL_ENV} must point to a local PostgreSQL host")
    if url.port is None:
        raise DatabaseConfigError(f"{DEMO_URL_ENV} must name an explicit port")
    if REDIRECTING_URL_OPTIONS & {key.lower() for key in url.query}:
        raise DatabaseConfigError(f"{DEMO_URL_ENV} must not contain connection overrides")
    if not (url.database or "").lower().endswith(DEMO_DATABASE_SUFFIX):
        raise DatabaseConfigError(f"{DEMO_URL_ENV} must name a database ending in {DEMO_DATABASE_SUFFIX}")
    if server_address(url) == server_address(PRIMARY_DATABASE_URL):
        raise DatabaseConfigError(f"{DEMO_URL_ENV} must not point to the primary PostgreSQL server")
    if ((url.host or "").lower() not in LOOPBACK_HOSTS or url.port != 5434 or
            url.database != "english_center_demo" or url.username != "english_demo" or not url.password):
        raise DatabaseConfigError(f"{DEMO_URL_ENV} must use english_demo on 127.0.0.1:5434/english_center_demo with a password")
    return url


def configured_url() -> tuple[str, URL]:
    """Direct Uvicorn startup uses .env.demo; an invalid demo target never falls back."""
    demo = dotenv_values(ROOT_DIR / ".env.demo")
    raw_url = os.getenv(DEMO_URL_ENV, demo.get(DEMO_URL_ENV))
    mode = os.getenv(DEMO_MODE_ENV, demo.get(DEMO_MODE_ENV))
    if mode is not None and mode.strip().lower() != "demo":
        raise DatabaseConfigError(f"{DEMO_MODE_ENV} only accepts 'demo'")
    if not (raw_url or "").strip():
        raise DatabaseConfigError(f".env.demo requires {DEMO_URL_ENV}; refusing to fall back to the primary database")
    return "demo", verified_demo_url(raw_url.strip())


DATABASE_MODE, DATABASE_URL = configured_url()

engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
    connect_args={"connect_timeout": 5},
)


def verify_database_connection() -> None:
    """Fail startup for a stopped container, wrong credentials or a mismatched database."""
    try:
        with engine.connect() as connection:
            database, username = connection.execute(text("SELECT current_database(), current_user")).one()
            if (database, username) != (DATABASE_URL.database, DATABASE_URL.username):
                raise DatabaseConfigError("The connected database or user does not match .env.demo")
    except Exception:
        raise DatabaseConfigError("Cannot verify demo PostgreSQL at 127.0.0.1:5434; check Docker Desktop, pororo_demo_db and .env.demo") from None

from sqlalchemy.orm import sessionmaker

# Tạo phiên làm việc với database
SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    expire_on_commit=False,
)


def get_db():
    """Cung cấp database session cho FastAPI."""
    with SessionLocal() as db:
        yield db
