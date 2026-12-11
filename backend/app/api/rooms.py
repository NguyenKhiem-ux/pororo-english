from datetime import datetime, timezone
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.dependencies import require_roles
from app.core.transactions import database_write
from app.database import get_db
from app.models.class_session import ClassSession
from app.models.class_session_room_change import ClassSessionRoomChange
from app.models.english_class import EnglishClass
from app.models.room import Room
from app.models.room_allocation import RoomAllocation
from app.schemas.room import RoomInput, RoomListResponse, RoomResponse
from app.services.scheduling_rules import schedule_write


router = APIRouter(prefix="/admin/rooms", tags=["Admin - Rooms"], dependencies=[Depends(require_roles("admin"))])


def find_room(db: Session, room_id: UUID, *, lock: bool = False) -> Room:
    statement = select(Room).where(Room.id == room_id, Room.deleted_at.is_(None))
    if lock:
        statement = statement.with_for_update().execution_options(populate_existing=True)
    room = db.scalar(statement)
    if room is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy phòng học")
    return room


def require_scheduled_sessions_kept(db: Session, room: Room, data: RoomInput) -> None:
    """Only scheduled sessions hold a room; a preferred room never blocks room management."""
    if room.status == "active" and data.status != "active":
        scheduled = db.scalar(select(func.count()).select_from(ClassSession).where(
            ClassSession.room_id == room.id, ClassSession.status == "scheduled",
        ))
        if scheduled:
            raise HTTPException(status_code=409, detail=(
                f"Phòng còn {scheduled} buổi đã xếp lịch. Hãy đổi phòng hoặc xử lý các buổi này trước khi ngừng hoạt động"
            ))
    if data.capacity < room.capacity:
        required = db.scalar(select(func.max(EnglishClass.max_students)).join(
            ClassSession, ClassSession.class_id == EnglishClass.id,
        ).where(ClassSession.room_id == room.id, ClassSession.status == "scheduled"))
        if required is not None and data.capacity < required:
            raise HTTPException(status_code=409, detail=f"Các buổi đã xếp lịch cần phòng có ít nhất {required} chỗ")


@router.get("", response_model=RoomListResponse)
def list_rooms(
    q: str = Query(default="", max_length=100),
    status: Literal["active", "inactive"] | None = None,
    sort_by: Literal["name", "capacity", "created_at"] = "name",
    sort_order: Literal["asc", "desc"] = "asc",
    limit: int = Query(default=50, ge=1, le=100), offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    conditions = [Room.deleted_at.is_(None)]
    if q.strip():
        search = q.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        conditions.append(Room.name.ilike(f"%{search}%", escape="\\"))
    if status:
        conditions.append(Room.status == status)
    column = getattr(Room, sort_by)
    items = db.scalars(select(Room).where(*conditions).order_by(
        column.asc() if sort_order == "asc" else column.desc(), Room.id,
    ).offset(offset).limit(limit)).all()
    total = db.scalar(select(func.count()).select_from(Room).where(*conditions))
    return {"items": items, "total": total}


@router.get("/{room_id}", response_model=RoomResponse)
def get_room(room_id: UUID, db: Session = Depends(get_db)):
    return find_room(db, room_id)


@router.post("", response_model=RoomResponse, status_code=201)
def create_room(data: RoomInput, db: Session = Depends(get_db)):
    with database_write(db, "Tên/mã phòng đã tồn tại (không phân biệt hoa/thường)"):
        room = Room(**data.model_dump())
        db.add(room)
    db.refresh(room)
    return room


@router.put("/{room_id}", response_model=RoomResponse)
def update_room(room_id: UUID, data: RoomInput, db: Session = Depends(get_db)):
    with schedule_write(db, "Tên/mã phòng đã tồn tại hoặc dữ liệu đang được tham chiếu"):
        room = find_room(db, room_id, lock=True)
        require_scheduled_sessions_kept(db, room, data)
        for field, value in data.model_dump().items():
            setattr(room, field, value)
    db.refresh(room)
    return room


@router.delete("/{room_id}", status_code=204)
def delete_room(room_id: UUID, db: Session = Depends(get_db)):
    with schedule_write(db, "Phòng đang được tham chiếu, không thể xóa"):
        room = find_room(db, room_id, lock=True)
        if db.scalar(select(RoomAllocation.id).where(RoomAllocation.room_id == room.id).limit(1)) or db.scalar(select(ClassSession.id).where(ClassSession.room_id == room.id).limit(1)) or db.scalar(select(ClassSessionRoomChange.id).where(or_(
            ClassSessionRoomChange.old_room_id == room.id, ClassSessionRoomChange.new_room_id == room.id,
        )).limit(1)):
            raise HTTPException(status_code=409, detail="Phòng đã có lịch sử phòng ưu tiên, buổi học hoặc đổi phòng, chỉ có thể ngừng hoạt động")
        room.deleted_at = datetime.now(timezone.utc)
        room.status = "inactive"
    return Response(status_code=204)
