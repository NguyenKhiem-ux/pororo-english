import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, func, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db_base import Base
from app.models.english_class import EnglishClass
from app.models.room import Room


class RoomAllocation(Base):
    __tablename__ = "room_allocations"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    room_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("rooms.id", ondelete="RESTRICT"), nullable=False)
    class_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("english_classes.id", ondelete="RESTRICT"), nullable=False)
    # Schedule copied only from the locked class; retained after cancellation as history.
    study_pattern: Mapped[str] = mapped_column(String(3), nullable=False)
    shift_code: Mapped[str] = mapped_column(String(20), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default=text("'active'"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    room: Mapped[Room] = relationship(lazy="joined")
    english_class: Mapped[EnglishClass] = relationship(lazy="joined")

    @property
    def room_name(self) -> str:
        return self.room.name

    @property
    def class_name(self) -> str:
        return self.english_class.name

    @property
    def room_usable(self) -> bool:
        """Report the room's basic fit only; a preferred room never confirms a free slot."""
        return self.status == "active" and self.room.is_usable_for(self.english_class.max_students)

    __table_args__ = (
        CheckConstraint("study_pattern IN ('246', '357')", name="ck_allocations_pattern"),
        CheckConstraint("shift_code IN ('evening_1', 'evening_2')", name="ck_allocations_shift"),
        CheckConstraint("(status = 'active' AND cancelled_at IS NULL) OR (status = 'cancelled' AND cancelled_at IS NOT NULL)", name="ck_allocations_status"),
        Index("ix_allocations_room_id", "room_id"),
        Index("ix_allocations_class_id", "class_id"),
        Index("uq_allocations_active_class", "class_id", unique=True,
              postgresql_where=text("status = 'active'"), sqlite_where=text("status = 'active'")),
    )
