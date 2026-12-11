
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User

from app.core.dependencies import get_current_user


from app.schemas.auth import (
    RegisterRequest,
    UserResponse,
    LoginRequest,
    TokenResponse,
)

from app.core.security import (
    hash_password,
    verify_password,
)
from app.services.auth_sessions import check_csrf, check_origin, start_session, refresh_session, logout_session



router = APIRouter(
    prefix="/auth",
    tags=["Authentication"],
)


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
)
def register_user(
    data: RegisterRequest,
    db: Session = Depends(get_db),
):
    # 1. Chuan hoa email
    email = str(data.email).lower()

    # 2. Kiem tra email da ton tai
    existing_user = db.scalar(
        select(User.id).where(
            func.lower(User.email) == email
        )
    )

    if existing_user is not None:
        raise HTTPException(
            status_code=409,
            detail="Email da duoc su dung",
        )

    # 3. Xac dinh trang thai tai khoan
    account_status = (
        "active" if data.role == "student"
        else "pending"
    )

    # 4. Tao nguoi dung
    new_user = User(
        full_name=data.full_name,
        email=email,
        password_hash=hash_password(data.password),
        phone=data.phone,
        role=data.role,
        status=account_status,
    )

    db.add(new_user)

    try:
        db.commit()

    except IntegrityError as exc:
        db.rollback()

        # Bao ve truong hop hai yeu cau
        # dang ky cung email dong thoi
        constraint = getattr(
            getattr(exc.orig, "diag", None),
            "constraint_name",
            None,
        )

        if constraint == "uq_users_email_lower":
            raise HTTPException(
                status_code=409,
                detail="Email da duoc su dung",
            ) from exc

        raise

    db.refresh(new_user)

    return new_user

@router.post(
    "/login",
    response_model=TokenResponse,
)
def login_user(
    data: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    origin: None = Depends(check_origin),
):
    # 1. Tim tai khoan theo email
    user = db.scalar(
        select(User).where(
            func.lower(User.email) == str(data.email).lower()
        )
    )

    # 2. Xac minh thong tin dang nhap
    if user is None or not verify_password(
        data.password,
        user.password_hash,
    ):
        raise HTTPException(
            status_code=401,
            detail="Email hoac mat khau khong dung",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # 3. Kiem tra trang thai tai khoan
    if user.status == "pending":
        raise HTTPException(
            status_code=403,
            detail="Tai khoan dang cho phe duyet",
        )

    if user.status != "active":
        raise HTTPException(
            status_code=403,
            detail="Tai khoan khong hoat dong",
        )

    return start_session(db, user, request, response)


@router.post("/refresh", response_model=TokenResponse, dependencies=[Depends(check_csrf)])
def refresh_login(request: Request, response: Response, db: Session = Depends(get_db)):
    return refresh_session(db, request, response)


@router.post("/logout", status_code=204, dependencies=[Depends(check_csrf)])
def logout_login(request: Request, response: Response, db: Session = Depends(get_db)):
    logout_session(db, request, response)

@router.get(
    "/me",
    response_model=UserResponse,
)
def get_my_profile(
    response: Response,
    current_user: User = Depends(get_current_user),
):
    """Lay thong tin tai khoan dang dang nhap."""
    response.headers["Cache-Control"] = "no-store"
    return current_user
