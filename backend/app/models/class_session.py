import uuid
from datetime import date, datetime, time

from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, Index, String, Text, Time, func, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db_base import Base
from app.models.english_class import EnglishClass
from app.models.room import Room
from app.models.room_allocation import RoomAllocation
from app.models.teacher_assignment import TeacherAssignment
from app.models.user import User


class ClassSession(Base):
    __tablename__ = "class_sessions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    class_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("english_classes.id", ondelete="RESTRICT"), nullable=False)
    teacher_assignment_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("teacher_assignments.id", ondelete="RESTRICT"), nullable=False)
    room_allocation_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("room_allocations.id", ondelete="RESTRICT"), nullable=True)
    makeup_for_session_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("class_sessions.id", ondelete="RESTRICT"), nullable=True)
    teacher_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    room_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("rooms.id", ondelete="RESTRICT"), nullable=False)
    session_date: Mapped[date] = mapped_column(Date, nullable=False)
    shift_code: Mapped[str] = mapped_column(String(20), nullable=False)
    start_time: Mapped[time] = mapped_column(Time, nullable=False)
    end_time: Mapped[time] = mapped_column(Time, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default=text("'scheduled'"))
    cancellation_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    cancellation_exception_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    cancelled_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=True)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    confirmation_exception_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    confirmed_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=True)
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    english_class: Mapped[EnglishClass] = relationship(lazy="joined")
    teacher_assignment: Mapped[TeacherAssignment] = relationship()
    room_allocation: Mapped[RoomAllocation] = relationship()
    teacher: Mapped[User] = relationship(foreign_keys=[teacher_id], lazy="joined")
    room: Mapped[Room] = relationship(lazy="joined")

    @property
    def class_name(self) -> str:
        return self.english_class.name

    @property
    def teacher_name(self) -> str:
        return self.teacher.full_name

    @property
    def room_name(self) -> str:
        return self.room.name

    __table_args__ = (
        CheckConstraint("shift_code IN ('evening_1', 'evening_2')", name="ck_class_sessions_shift"),
        CheckConstraint("status IN ('scheduled', 'completed', 'cancelled')", name="ck_class_sessions_status"),
        CheckConstraint("makeup_for_session_id IS NULL OR makeup_for_session_id <> id", name="ck_class_sessions_no_self_makeup"),
        CheckConstraint("cancellation_reason IS NULL OR length(trim(cancellation_reason)) BETWEEN 5 AND 500", name="ck_class_sessions_cancellation_reason"),
        CheckConstraint("cancellation_exception_reason IS NULL OR length(trim(cancellation_exception_reason)) BETWEEN 5 AND 500", name="ck_class_sessions_cancel_exception_reason"),
        CheckConstraint("confirmation_exception_reason IS NULL OR length(trim(confirmation_exception_reason)) BETWEEN 5 AND 500", name="ck_class_sessions_confirm_exception_reason"),
        CheckConstraint("cancelled_at IS NULL OR status = 'cancelled'", name="ck_class_sessions_cancelled_status"),
        CheckConstraint("confirmed_at IS NULL OR status = 'completed'", name="ck_class_sessions_confirmed_status"),
        CheckConstraint(
            "(shift_code = 'evening_1' AND CAST(start_time AS TEXT) LIKE '18:00:00%' AND CAST(end_time AS TEXT) LIKE '19:45:00%') OR "
            "(shift_code = 'evening_2' AND CAST(start_time AS TEXT) LIKE '20:00:00%' AND CAST(end_time AS TEXT) LIKE '21:45:00%')",
            name="ck_class_sessions_shift_times",
        ),
        Index("ix_class_sessions_class_date", "class_id", "session_date"),
        Index("ix_class_sessions_teacher_date", "teacher_id", "session_date"),
        Index("ix_class_sessions_room_date", "room_id", "session_date"),
        Index("uq_class_sessions_makeup_parent", "makeup_for_session_id", unique=True),
        Index(
            "uq_class_sessions_live_class_slot", "class_id", "session_date", "shift_code", unique=True,
            postgresql_where=text("status <> 'cancelled'"), sqlite_where=text("status <> 'cancelled'"),
        ),
        Index(
            "uq_class_sessions_live_teacher_slot", "teacher_id", "session_date", "shift_code", unique=True,
            postgresql_where=text("status <> 'cancelled'"), sqlite_where=text("status <> 'cancelled'"),
        ),
        Index(
            "uq_class_sessions_live_room_slot", "room_id", "session_date", "shift_code", unique=True,
            postgresql_where=text("status <> 'cancelled'"), sqlite_where=text("status <> 'cancelled'"),
        ),
    )
