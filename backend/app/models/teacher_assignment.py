import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, func, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db_base import Base
from app.models.english_class import EnglishClass
from app.models.user import User


class TeacherAssignment(Base):
    __tablename__ = "teacher_assignments"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    teacher_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    class_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("english_classes.id", ondelete="RESTRICT"), nullable=False)
    # Copied from the locked class; these values become history after cancellation.
    study_pattern: Mapped[str] = mapped_column(String(3), nullable=False)
    shift_code: Mapped[str] = mapped_column(String(20), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default=text("'active'"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    teacher: Mapped[User] = relationship(lazy="joined")
    english_class: Mapped[EnglishClass] = relationship(lazy="joined")

    @property
    def teacher_name(self) -> str:
        return self.teacher.full_name

    @property
    def teacher_email(self) -> str:
        return self.teacher.email

    @property
    def class_name(self) -> str:
        return self.english_class.name

    __table_args__ = (
        CheckConstraint("study_pattern IN ('246', '357')", name="ck_assignments_pattern"),
        CheckConstraint("shift_code IN ('evening_1', 'evening_2')", name="ck_assignments_shift"),
        CheckConstraint("(status = 'active' AND cancelled_at IS NULL) OR (status = 'cancelled' AND cancelled_at IS NOT NULL)", name="ck_assignments_status"),
        Index("ix_assignments_teacher_id", "teacher_id"),
        Index("ix_assignments_class_id", "class_id"),
        Index("uq_assignments_active_class", "class_id", unique=True,
              postgresql_where=text("status = 'active'"), sqlite_where=text("status = 'active'")),
    )
