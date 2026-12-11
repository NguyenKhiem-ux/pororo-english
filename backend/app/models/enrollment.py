import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, func, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db_base import Base
from app.models.english_class import EnglishClass
from app.models.registration_request import RegistrationRequest
from app.models.user import User


class Enrollment(Base):
    __tablename__ = "enrollments"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    request_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("registration_requests.id", ondelete="RESTRICT"), nullable=False)
    student_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    class_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("english_classes.id", ondelete="RESTRICT"), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default=text("'active'"))
    cancelled_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"))
    enrolled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    dropped_out_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    dropped_out_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"))

    student: Mapped[User] = relationship(foreign_keys=[student_id], lazy="joined")
    english_class: Mapped[EnglishClass] = relationship(lazy="joined")
    request: Mapped[RegistrationRequest] = relationship()

    @property
    def student_name(self) -> str:
        return self.student.full_name

    @property
    def student_email(self) -> str:
        return self.student.email

    @property
    def class_name(self) -> str:
        return self.english_class.name

    @property
    def is_dropped_out(self) -> bool:
        return self.dropped_out_at is not None

    __table_args__ = (
        CheckConstraint("(dropped_out_at IS NULL AND dropped_out_by IS NULL) OR (dropped_out_at IS NOT NULL AND dropped_out_by IS NOT NULL)", name="ck_enrollments_dropout"),
        CheckConstraint(
            "(status = 'active' AND cancelled_at IS NULL AND cancelled_by IS NULL) OR "
            "(status = 'cancelled' AND cancelled_at IS NOT NULL AND cancelled_by IS NOT NULL)",
            name="ck_enrollments_status",
        ),
        Index("ix_enrollments_class", "class_id"),
        Index("ix_enrollments_student", "student_id"),
        Index("uq_enrollments_active_request", "request_id", unique=True,
              postgresql_where=text("status = 'active'"), sqlite_where=text("status = 'active'")),
        Index(
            "uq_enrollments_active_student_class", "student_id", "class_id", unique=True,
            postgresql_where=text("status = 'active'"), sqlite_where=text("status = 'active'"),
        ),
    )
