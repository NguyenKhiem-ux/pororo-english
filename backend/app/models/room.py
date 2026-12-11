import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, Index, Integer, String, func, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db_base import Base


class Room(Base):
    __tablename__ = "rooms"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    capacity: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default=text("'active'"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    def is_usable_for(self, max_students: int) -> bool:
        return self.status == "active" and self.deleted_at is None and self.capacity >= max_students

    __table_args__ = (
        CheckConstraint("length(trim(name)) > 0", name="ck_rooms_name"),
        CheckConstraint("capacity > 0", name="ck_rooms_capacity"),
        CheckConstraint("status IN ('active', 'inactive')", name="ck_rooms_status"),
        Index("uq_rooms_name_lower", func.lower(name), unique=True),
    )
