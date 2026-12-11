from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.dependencies import require_roles
from app.database import get_db
from app.models.room_allocation import RoomAllocation
from app.schemas.room import AllocationCreate, AllocationUpdate, AllocationResponse, AllocationListResponse


router = APIRouter(prefix="/admin/room-allocations", tags=["Admin - Room Allocations"], dependencies=[Depends(require_roles("admin"))])
CLOSED = "Cơ chế phòng ưu tiên đã ngừng ghi; hãy chọn phòng từng buổi qua /scheduling/week"


def find_allocation(db: Session, allocation_id: UUID, *, lock: bool = False):
    statement = select(RoomAllocation).where(RoomAllocation.id == allocation_id)
    if lock:
        statement = statement.with_for_update(of=RoomAllocation).execution_options(populate_existing=True)
    item = db.scalar(statement)
    if item is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy phân bổ phòng")
    return item


@router.get("", response_model=AllocationListResponse)
def list_allocations(
    room_id: UUID | None = None, class_id: UUID | None = None,
    status: Literal["active", "cancelled"] | None = None,
    limit: int = Query(default=50, ge=1, le=100), offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    conditions = []
    for field, value in (("room_id", room_id), ("class_id", class_id), ("status", status)):
        if value is not None:
            conditions.append(getattr(RoomAllocation, field) == value)
    items = db.scalars(select(RoomAllocation).where(*conditions).order_by(RoomAllocation.created_at.desc(), RoomAllocation.id).offset(offset).limit(limit)).all()
    total = db.scalar(select(func.count()).select_from(RoomAllocation).where(*conditions))
    return {"items": items, "total": total}


@router.post("", response_model=AllocationResponse, status_code=201, deprecated=True)
def create_allocation(data: AllocationCreate, db: Session = Depends(get_db)):
    raise HTTPException(status_code=410, detail=CLOSED)


@router.put("/{allocation_id}", response_model=AllocationResponse, deprecated=True)
def update_allocation(allocation_id: UUID, data: AllocationUpdate, db: Session = Depends(get_db)):
    raise HTTPException(status_code=410, detail=CLOSED)


@router.post("/{allocation_id}/cancel", response_model=AllocationResponse, deprecated=True)
def cancel_allocation(allocation_id: UUID, db: Session = Depends(get_db)):
    raise HTTPException(status_code=410, detail=CLOSED)
