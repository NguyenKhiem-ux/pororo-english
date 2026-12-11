import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db_base import Base
from app.models.class_session import ClassSession
from app.models.user import User


class Attendance(Base):
    __tablename__ = "attendance"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    session_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("class_sessions.id", ondelete="RESTRICT"), nullable=False)
    student_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    marked_by: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    marked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    class_session: Mapped[ClassSession] = relationship(lazy="joined")
    student: Mapped[User] = relationship(foreign_keys=[student_id], lazy="joined")
    marker: Mapped[User] = relationship(foreign_keys=[marked_by], lazy="joined")

    @property
    def student_name(self) -> str:
        return self.student.full_name

    @property
    def student_email(self) -> str:
        return self.student.email

    @property
    def marker_name(self) -> str:
        return self.marker.full_name

    @property
    def class_id(self):
        return self.class_session.class_id

    @property
    def class_name(self) -> str:
        return self.class_session.class_name

    @property
    def session_date(self):
        return self.class_session.session_date

    __table_args__ = (
        CheckConstraint("status IN ('present', 'absent', 'excused')", name="ck_attendance_status"),
        CheckConstraint("note IS NULL OR length(note) <= 500", name="ck_attendance_note_length"),
        UniqueConstraint("session_id", "student_id", name="uq_attendance_session_student"),
        Index("ix_attendance_student", "student_id"),
        Index("ix_attendance_marked_at", "marked_at"),
    )


class AttendanceChange(Base):
    __tablename__ = "attendance_changes"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    attendance_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("attendance.id", ondelete="RESTRICT"), nullable=False,
    )
    changed_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False,
    )
    changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    old_status: Mapped[str | None] = mapped_column(String(20))
    new_status: Mapped[str] = mapped_column(String(20), nullable=False)
    old_note: Mapped[str | None] = mapped_column(Text)
    new_note: Mapped[str | None] = mapped_column(Text)

    __table_args__ = (
        CheckConstraint("old_status IS NULL OR old_status IN ('present', 'absent', 'excused')", name="ck_attendance_changes_old_status"),
        CheckConstraint("new_status IN ('present', 'absent', 'excused')", name="ck_attendance_changes_new_status"),
        CheckConstraint("old_note IS NULL OR length(old_note) <= 500", name="ck_attendance_changes_old_note"),
        CheckConstraint("new_note IS NULL OR length(new_note) <= 500", name="ck_attendance_changes_new_note"),
        Index("ix_attendance_changes_attendance_changed_at", "attendance_id", "changed_at"),
    )
