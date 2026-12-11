
from fastapi import Depends, HTTPException, status
from fastapi.security import (
    HTTPBearer,
    HTTPAuthorizationCredentials,
)
from sqlalchemy.orm import Session
from jwt import ExpiredSignatureError, InvalidTokenError
from uuid import UUID
from datetime import datetime, timezone

from app.database import get_db
from app.models.user import User
from app.core.security import decode_access_claims
from app.models.auth_session import AuthSession


bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(
        bearer_scheme
    ),
    db: Session = Depends(get_db),
) -> User:
    """Xac thuc JWT va lay nguoi dung hien tai."""

    auth_error = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Token khong hop le hoac da het han",
        headers={"WWW-Authenticate": "Bearer", "X-Pororo-Auth-Error": "invalid_access"},
    )

    # 1. Kiem tra Bearer Token
    if credentials is None:
        raise auth_error

    # 2. Giai ma va xac minh JWT
    try:
        claims = decode_access_claims(credentials.credentials)
        user_id = UUID(claims["sub"])
        session_id = UUID(claims["sid"])
    except ExpiredSignatureError:
        raise HTTPException(401, "Access Token đã hết hạn", headers={
            "WWW-Authenticate": "Bearer", "X-Pororo-Auth-Error": "access_expired",
        }) from None
    except (InvalidTokenError, KeyError, ValueError, TypeError):
        raise auth_error

    session = db.get(AuthSession, session_id)
    expiry = session.expires_at if session is not None else None
    if expiry is not None and expiry.tzinfo is None:
        expiry = expiry.replace(tzinfo=timezone.utc)
    if session is None or session.user_id != user_id or session.revoked_at or expiry <= datetime.now(timezone.utc):
        raise HTTPException(401, "Phiên đăng nhập đã hết hạn hoặc bị thu hồi", headers={
            "WWW-Authenticate": "Bearer", "X-Pororo-Auth-Error": "session_expired",
        })

    # 3. Tim tai khoan trong PostgreSQL
    user = db.get(User, user_id)

    if user is None:
        raise auth_error

    # 4. Kiem tra trang thai tai khoan
    if user.status != "active":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tai khoan khong duoc phep truy cap",
            headers={"X-Pororo-Auth-Error": "account_disabled"},
        )

    return user

def require_roles(*allowed_roles: str):
    """Kiem tra vai tro duoc phep truy cap API."""

    allowed = frozenset(allowed_roles)

    def role_checker(
        current_user: User = Depends(get_current_user),
    ) -> User:

        if current_user.role not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Ban khong co quyen thuc hien chuc nang nay",
            )

        return current_user

    return role_checker
