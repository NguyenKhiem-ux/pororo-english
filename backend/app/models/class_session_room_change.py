import uuid
from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Index, Text, false, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db_base import Base
from app.models.class_session import ClassSession
from app.models.room import Room
from app.models.user import User


class ClassSessionRoomChange(Base):
    """Append-only history of room changes for one class session."""

    __tablename__ = "class_session_room_changes"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    session_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey(ClassSession.id, ondelete="RESTRICT"), nullable=False)
    old_room_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey(Room.id, ondelete="RESTRICT"), nullable=False)
    new_room_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey(Room.id, ondelete="RESTRICT"), nullable=False)
    changed_by: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey(User.id, ondelete="RESTRICT"), nullable=False)
    changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    is_exception: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=false())

    old_room: Mapped[Room] = relationship(foreign_keys=[old_room_id], lazy="joined")
    new_room: Mapped[Room] = relationship(foreign_keys=[new_room_id], lazy="joined")
    actor: Mapped[User] = relationship(foreign_keys=[changed_by], lazy="joined")

    @property
    def old_room_name(self) -> str:
        return self.old_room.name

    @property
    def new_room_name(self) -> str:
        return self.new_room.name

    @property
    def changed_by_name(self) -> str:
        return self.actor.full_name

    __table_args__ = (
        CheckConstraint("old_room_id <> new_room_id", name="ck_room_changes_different_rooms"),
        CheckConstraint("length(trim(reason)) BETWEEN 5 AND 500", name="ck_room_changes_reason"),
        Index("ix_room_changes_session_changed_at", "session_id", "changed_at"),
    )
