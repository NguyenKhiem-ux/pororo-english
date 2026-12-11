
import os
import uuid
from pathlib import Path
from datetime import datetime, timedelta, timezone

import jwt
from dotenv import load_dotenv
from pwdlib import PasswordHash


# 1. Doc cau hinh tu file .env
ROOT_DIR = Path(__file__).resolve().parents[3]
load_dotenv(ROOT_DIR / ".env")

JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY")
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
JWT_EXPIRE_MINUTES = int(
    os.getenv("JWT_ACCESS_TOKEN_EXPIRE_MINUTES", "30")
)

if not JWT_SECRET_KEY or len(JWT_SECRET_KEY) < 48:
    raise RuntimeError("JWT_SECRET_KEY chua hop le")

if JWT_ALGORITHM != "HS256":
    raise RuntimeError("JWT algorithm khong duoc ho tro")

if JWT_EXPIRE_MINUTES <= 0:
    raise RuntimeError("JWT_ACCESS_TOKEN_EXPIRE_MINUTES must be positive")


# 2. Bao mat mat khau bang Argon2
password_hasher = PasswordHash.recommended()


def hash_password(password: str) -> str:
    return password_hasher.hash(password)


def verify_password(
    plain_password: str,
    hashed_password: str,
) -> bool:
    return password_hasher.verify(
        plain_password,
        hashed_password,
    )


# 3. Tao JWT Access Token
def create_access_token(user_id: uuid.UUID, session_id: uuid.UUID | None = None, *, expires_at: datetime | None = None) -> str:
    now = datetime.now(timezone.utc)

    payload = {
        "sub": str(user_id),
        "type": "access",
        "iat": now,
        "exp": min(now + timedelta(minutes=JWT_EXPIRE_MINUTES), expires_at) if expires_at else now + timedelta(minutes=JWT_EXPIRE_MINUTES),
    }
    if session_id is not None:
        payload["sid"] = str(session_id)

    return jwt.encode(
        payload,
        JWT_SECRET_KEY,
        algorithm=JWT_ALGORITHM,
    )


# 4. Xac minh JWT Access Token
def decode_access_claims(token: str) -> dict:
    payload = jwt.decode(
        token,
        JWT_SECRET_KEY,
        algorithms=["HS256"],
        options={
            "require": ["sub", "iat", "exp"]
        },
    )

    if payload.get("type") != "access":
        raise jwt.InvalidTokenError(
            "Token type khong hop le"
        )

    if not isinstance(payload.get("sub"), str) or ("sid" in payload and not isinstance(payload["sid"], str)):
        raise jwt.InvalidTokenError("Token subject/session khong hop le")

    try:
        uuid.UUID(payload["sub"])
        if "sid" in payload:
            uuid.UUID(payload["sid"])
        return payload

    except (ValueError, TypeError, KeyError) as exc:
        raise jwt.InvalidTokenError(
            "Token subject khong hop le"
        ) from exc


def decode_access_token(token: str) -> uuid.UUID:
    return uuid.UUID(decode_access_claims(token)["sub"])
