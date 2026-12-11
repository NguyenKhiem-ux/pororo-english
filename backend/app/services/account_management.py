from typing import Literal
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import func, or_, select, text
from sqlalchemy.orm import Session

from app.models.user import User
from app.services.auth_sessions import revoke_user_sessions


AccountRole = Literal["student", "teacher", "consultant"]


def managed_accounts(role: AccountRole):
    # Registration/approval uses pending -> active; inactive is account locking, including legacy active imports.
    return select(User).where(User.role == role, User.status.in_(("active", "inactive")))


def find_account(db: Session, account_id: UUID, role: AccountRole, *, lock: bool = False) -> User:
    statement = managed_accounts(role).where(User.id == account_id)
    if lock:
        if db.get_bind().dialect.name == "postgresql":
            db.execute(text("SET LOCAL lock_timeout = '5s'"))
        statement = statement.with_for_update().execution_options(populate_existing=True)
    account = db.scalar(statement)
    if account is None:
        label = {"student": "học viên", "teacher": "giáo viên", "consultant": "tư vấn viên"}[role]
        raise HTTPException(404, f"Không tìm thấy {label} thuộc phạm vi quản lý")
    return account


def list_accounts(db: Session, role: AccountRole, q: str, status: str | None,
                  sort_by: str, sort_order: str, limit: int, offset: int):
    base = managed_accounts(role)
    if status:
        base = base.where(User.status == status)
    if q.strip():
        pattern = "%" + q.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        base = base.where(or_(User.full_name.ilike(pattern, escape="\\"), User.email.ilike(pattern, escape="\\"), User.phone.ilike(pattern, escape="\\")))
    column = getattr(User, sort_by)
    users = db.scalars(base.order_by(column.asc() if sort_order == "asc" else column.desc(), User.id).offset(offset).limit(limit)).all()
    total = db.scalar(select(func.count()).select_from(base.subquery()))
    return users, total


def set_account_status(db: Session, account: User, expected: str, target: str) -> None:
    """Called under the account lock, in the caller's write transaction after role-specific checks."""
    if account.status != expected:
        raise HTTPException(409, "Trạng thái tài khoản đã thay đổi. Vui lòng tải lại hồ sơ.")
    revoke_user_sessions(db, account.id)
    account.status = target
