from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.dependencies import require_roles
from app.core.transactions import database_write
from app.database import get_db
from app.schemas.account import AccountProfileUpdate
from app.schemas.consultant import ConsultantListResponse, ConsultantProfileResponse
from app.services.account_management import find_account, list_accounts, set_account_status


router = APIRouter(prefix="/admin/consultants", tags=["Admin - Consultants"],
                   dependencies=[Depends(require_roles("admin"))])


@router.get("", response_model=ConsultantListResponse)
def list_consultants(
    q: str = Query(default="", max_length=150), status: Literal["active", "inactive"] | None = None,
    sort_by: Literal["created_at", "full_name"] = "created_at", sort_order: Literal["asc", "desc"] = "desc",
    limit: int = Query(default=10, ge=1, le=100), offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    users, total = list_accounts(db, "consultant", q, status, sort_by, sort_order, limit, offset)
    return {"items": users, "total": total}


@router.get("/{consultant_id}", response_model=ConsultantProfileResponse)
def get_consultant(consultant_id: UUID, db: Session = Depends(get_db)):
    return find_account(db, consultant_id, "consultant")


@router.put("/{consultant_id}", response_model=ConsultantProfileResponse)
def update_consultant(consultant_id: UUID, data: AccountProfileUpdate, db: Session = Depends(get_db)):
    with database_write(db, "Không thể cập nhật hồ sơ tư vấn viên"):
        consultant = find_account(db, consultant_id, "consultant", lock=True)
        consultant.full_name, consultant.phone = data.full_name, data.phone
        result = ConsultantProfileResponse.model_validate(consultant)
    return result


def change_consultant_status(db: Session, consultant_id: UUID, expected: str, target: str) -> ConsultantProfileResponse:
    with database_write(db, "Không thể thay đổi trạng thái tài khoản tư vấn viên"):
        consultant = find_account(db, consultant_id, "consultant", lock=True)
        set_account_status(db, consultant, expected, target)
        result = ConsultantProfileResponse.model_validate(consultant)
    return result


@router.post("/{consultant_id}/lock", response_model=ConsultantProfileResponse)
def lock_consultant(consultant_id: UUID, db: Session = Depends(get_db)):
    return change_consultant_status(db, consultant_id, "active", "inactive")


@router.post("/{consultant_id}/unlock", response_model=ConsultantProfileResponse)
def unlock_consultant(consultant_id: UUID, db: Session = Depends(get_db)):
    return change_consultant_status(db, consultant_id, "inactive", "active")
