
from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.schemas.auth import UserResponse
from app.core.dependencies import require_roles


router = APIRouter(
    prefix="/admin/staff",
    tags=["Admin - Staff Approval"],
)


@router.get(
    "/pending",
    response_model=list[UserResponse],
)
def get_pending_staff(
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles("admin")),
):
    """Lay danh sach giao vien, tu van vien cho duyet."""

    statement = (
        select(User)
        .where(
            User.status == "pending",
            User.role.in_(["teacher", "consultant"]),
        )
        .order_by(User.created_at.asc())
    )

    return db.scalars(statement).all()


@router.post("/{staff_id}/approve", response_model=UserResponse)
def approve_staff(
    staff_id: UUID,
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles("admin")),
):
    # Serialize approvals so a second request cannot overwrite the audit fields.
    staff = db.scalar(
        select(User).where(User.id == staff_id).with_for_update()
    )

    if staff is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Khong tim thay tai khoan",
        )

    if staff.role not in ("teacher", "consultant") or staff.status != "pending":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Chi duoc phe duyet giao vien hoac tu van vien dang cho duyet",
        )

    staff.status = "active"
    staff.approved_by = admin.id
    staff.approved_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(staff)
    return staff
