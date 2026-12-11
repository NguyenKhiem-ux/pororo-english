"""Absolute session expiry and idempotent rotation during a short concurrent-refresh grace."""
import hashlib
import hmac
import os
import uuid
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit

from fastapi import HTTPException, Request, Response
from sqlalchemy import select, text, update
from sqlalchemy.orm import Session

from app.core.security import JWT_EXPIRE_MINUTES, JWT_SECRET_KEY, create_access_token
from app.core.transactions import database_write
from app.models.auth_session import AuthSession
from app.models.user import User
from app.schemas.auth import TokenResponse

SESSION_HOURS = int(os.getenv("AUTH_SESSION_MAX_HOURS", "12"))
COOKIE_SECURE = os.getenv("AUTH_COOKIE_SECURE", "false").lower()
COOKIE_NAME = "__Host-pororo_refresh" if COOKIE_SECURE == "true" else "pororo_refresh"
COOKIE_SAMESITE = os.getenv("AUTH_COOKIE_SAMESITE", "lax").lower()
ALLOWED_ORIGINS = frozenset(origin.strip().rstrip("/") for origin in os.getenv(
    "AUTH_ALLOWED_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000"
).split(",") if origin.strip())
ROTATION_GRACE = timedelta(seconds=10)
if SESSION_HOURS <= 0 or COOKIE_SECURE not in {"true", "false"} or COOKIE_SAMESITE not in {"lax", "strict", "none"}:
    raise RuntimeError("Invalid authentication session/cookie configuration")
if COOKIE_SAMESITE == "none" and COOKIE_SECURE != "true":
    raise RuntimeError("SameSite=None requires AUTH_COOKIE_SECURE=true")
if not ALLOWED_ORIGINS or any(urlsplit(o).scheme not in {"http", "https"} or not urlsplit(o).netloc or urlsplit(o).username or urlsplit(o).password or urlsplit(o).path or urlsplit(o).query or urlsplit(o).fragment for o in ALLOWED_ORIGINS):
    raise RuntimeError("AUTH_ALLOWED_ORIGINS must contain explicit HTTP(S) origins")


def utc(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def now() -> datetime:
    return datetime.now(timezone.utc)


def check_origin(request: Request) -> None:
    origin = request.headers.get("origin")
    if origin is not None and origin not in ALLOWED_ORIGINS:
        raise HTTPException(403, "Nguồn yêu cầu xác thực không được phép")


def check_csrf(request: Request) -> None:
    check_origin(request)
    # A cross-site browser cannot send this custom header without a successful CORS preflight.
    if request.headers.get("x-pororo-csrf") != "1":
        raise HTTPException(403, "Thiếu xác nhận CSRF cho yêu cầu phiên đăng nhập")


def refresh_value(session_id: uuid.UUID, generation: int) -> str:
    message = f"pororo-refresh-v1:{session_id}:{generation}".encode()
    signature = hmac.new(JWT_SECRET_KEY.encode(), message, hashlib.sha256).hexdigest()
    return f"{session_id}.{generation}.{signature}"


def digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def parse_refresh(value: str | None) -> tuple[uuid.UUID, int] | None:
    try:
        sid, generation, _ = (value or "").split(".")
        session_id, count = uuid.UUID(sid), int(generation)
        if count < 0 or count > 2147483647 or not hmac.compare_digest(value or "", refresh_value(session_id, count)):
            return None
        return session_id, count
    except (ValueError, TypeError):
        return None


def auth_error() -> HTTPException:
    return HTTPException(401, "Phiên đăng nhập đã hết hạn hoặc bị thu hồi", headers={"X-Pororo-Auth-Error": "session_expired"})


def cookie(response: Response, session: AuthSession) -> None:
    response.set_cookie(COOKIE_NAME, refresh_value(session.id, session.generation),
                        max_age=max(1, int((utc(session.expires_at) - now()).total_seconds())),
                        expires=utc(session.expires_at), httponly=True, secure=COOKIE_SECURE == "true",
                        samesite=COOKIE_SAMESITE, path="/")
    response.headers["Cache-Control"] = "no-store"


def token_response(session: AuthSession) -> TokenResponse:
    expiry = min(now() + timedelta(minutes=JWT_EXPIRE_MINUTES), utc(session.expires_at))
    return TokenResponse(access_token=create_access_token(session.user_id, session.id, expires_at=expiry),
                         expires_in=max(1, int((expiry - now()).total_seconds())),
                         session_id=session.id, session_expires_at=utc(session.expires_at))


def locked_session(db: Session, sid: uuid.UUID) -> AuthSession | None:
    if db.get_bind().dialect.name == "postgresql":
        db.execute(text("SET LOCAL lock_timeout = '5s'"))
    return db.scalar(select(AuthSession).where(AuthSession.id == sid).with_for_update())


def start_session(db: Session, user: User, request: Request, response: Response) -> TokenResponse:
    with database_write(db, "Không thể tạo phiên đăng nhập"):
        # Serialize with account locking, including a login that verified its password just before the lock.
        if db.get_bind().dialect.name == "postgresql":
            db.execute(text("SET LOCAL lock_timeout = '5s'"))
        user = db.scalar(select(User).where(User.id == user.id).with_for_update().execution_options(populate_existing=True))
        if user is None or user.status != "active":
            raise HTTPException(403, "Tài khoản hiện không được phép truy cập", headers={"X-Pororo-Auth-Error": "account_disabled"})
        previous = parse_refresh(request.cookies.get(COOKIE_NAME))
        if previous:
            old = locked_session(db, previous[0])
            if old is not None and old.revoked_at is None:
                old.revoked_at = now()
        sid = uuid.uuid4()
        session = AuthSession(id=sid, user_id=user.id, generation=0,
                              refresh_hash=digest(refresh_value(sid, 0)), created_at=now(),
                              expires_at=now() + timedelta(hours=SESSION_HOURS))
        db.add(session)
    cookie(response, session)
    return token_response(session)


def revoke_user_sessions(db: Session, user_id: uuid.UUID) -> None:
    """The caller holds the user lock and commits this with the account-status update."""
    db.execute(update(AuthSession).where(
        AuthSession.user_id == user_id, AuthSession.revoked_at.is_(None),
    ).values(revoked_at=now()).execution_options(synchronize_session=False))


def refresh_session(db: Session, request: Request, response: Response) -> TokenResponse:
    parsed = parse_refresh(request.cookies.get(COOKIE_NAME))
    if not parsed:
        raise auth_error()
    invalid = False
    disabled = False
    with database_write(db, "Không thể gia hạn phiên đăng nhập"):
        session = locked_session(db, parsed[0])
        expected = request.headers.get("x-pororo-session")
        if expected and expected != str(parsed[0]):
            raise HTTPException(409, "Phiên đăng nhập đã thay đổi")
        if session is None or session.revoked_at or utc(session.expires_at) <= now():
            invalid = True
        else:
            user = db.get(User, session.user_id)
            incoming = digest(request.cookies[COOKIE_NAME])
            if user is None or user.status != "active":
                session.revoked_at = now()
                invalid = True
                disabled = True
            elif parsed[1] == session.generation and hmac.compare_digest(incoming, session.refresh_hash):
                session.previous_refresh_hash = session.refresh_hash
                session.previous_valid_until = now() + ROTATION_GRACE
                session.generation += 1
                session.refresh_hash = digest(refresh_value(session.id, session.generation))
            elif (parsed[1] == session.generation - 1 and session.previous_refresh_hash
                  and hmac.compare_digest(incoming, session.previous_refresh_hash)
                  and session.previous_valid_until and utc(session.previous_valid_until) > now()):
                pass  # Reissue the current generation; never extend the grace or absolute expiry.
            else:
                session.revoked_at = now()
                invalid = True
    # Raise after commit so replay/disabled-user revocation is not rolled back.
    if disabled:
        raise HTTPException(403, "Tài khoản hiện không được phép truy cập", headers={"X-Pororo-Auth-Error": "account_disabled"})
    if invalid:
        raise auth_error()
    cookie(response, session)
    return token_response(session)


def logout_session(db: Session, request: Request, response: Response) -> None:
    parsed = parse_refresh(request.cookies.get(COOKIE_NAME))
    if parsed:
        expected = request.headers.get("x-pororo-session")
        if expected and expected != str(parsed[0]):
            raise HTTPException(409, "Phiên đăng nhập đã thay đổi")
        with database_write(db, "Không thể thu hồi phiên đăng nhập"):
            session = locked_session(db, parsed[0])
            if session is not None:
                session.revoked_at = now()
    response.delete_cookie(COOKIE_NAME, path="/", secure=COOKIE_SECURE == "true", httponly=True, samesite=COOKIE_SAMESITE)
    response.headers["Cache-Control"] = "no-store"
