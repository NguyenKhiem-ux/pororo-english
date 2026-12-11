import uuid
from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Text, func, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db_base import Base
from app.models.course import Course
from app.models.english_class import EnglishClass
from app.models.registration_request import RegistrationRequest
from app.models.user import User


class CourseReservation(Base):
    __tablename__ = "course_reservations"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    student_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"))
    course_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("courses.id", ondelete="RESTRICT"))
    request_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("registration_requests.id", ondelete="RESTRICT"))
    original_enrollment_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("enrollments.id", ondelete="RESTRICT"))
    original_class_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("english_classes.id", ondelete="RESTRICT"))
    new_enrollment_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("enrollments.id", ondelete="RESTRICT"))
    status: Mapped[str] = mapped_column(String(20), server_default=text("'pending'"))
    reason: Mapped[str] = mapped_column(Text)
    completed_sessions_at_request: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    review_note: Mapped[str | None] = mapped_column(Text)
    resumed_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"))
    resumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    closed_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"))
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    closure_reason: Mapped[str | None] = mapped_column(Text)
    refund_required: Mapped[bool | None] = mapped_column(Boolean)
    refund_completed: Mapped[bool | None] = mapped_column(Boolean)

    student: Mapped[User] = relationship(foreign_keys=[student_id], lazy="joined")
    course: Mapped[Course] = relationship(lazy="joined")
    original_class: Mapped[EnglishClass] = relationship(lazy="joined")
    request: Mapped[RegistrationRequest] = relationship(lazy="joined")

    @property
    def student_name(self):
        return self.student.full_name

    @property
    def student_email(self):
        return self.student.email

    @property
    def student_phone(self):
        return self.student.phone

    @property
    def course_name(self):
        return self.course.name

    @property
    def original_class_name(self):
        return self.original_class.name

    __table_args__ = (
        CheckConstraint("status IN ('pending','active','rejected','resumed','closed')", name="ck_reservations_status"),
        CheckConstraint("length(trim(reason)) BETWEEN 1 AND 500 AND completed_sessions_at_request >= 0", name="ck_reservations_request"),
        CheckConstraint("(status='pending' AND reviewed_by IS NULL AND reviewed_at IS NULL AND review_note IS NULL) OR "
                        "(status<>'pending' AND reviewed_by IS NOT NULL AND reviewed_at IS NOT NULL AND "
                        "(status<>'rejected' OR (review_note IS NOT NULL AND length(trim(review_note))>0)))", name="ck_reservations_review"),
        CheckConstraint("(status='resumed' AND new_enrollment_id IS NOT NULL AND resumed_by IS NOT NULL AND resumed_at IS NOT NULL) OR "
                        "(status<>'resumed' AND new_enrollment_id IS NULL AND resumed_by IS NULL AND resumed_at IS NULL)", name="ck_reservations_resume"),
        CheckConstraint("(status='closed' AND closed_by IS NOT NULL AND closed_at IS NOT NULL AND closure_reason IS NOT NULL "
                        "AND length(trim(closure_reason))>0 AND refund_required IS NOT NULL AND refund_completed IS NOT NULL "
                        "AND (NOT refund_required OR refund_completed)) OR "
                        "(status<>'closed' AND closed_by IS NULL AND closed_at IS NULL AND closure_reason IS NULL AND refund_required IS NULL AND refund_completed IS NULL)", name="ck_reservations_close"),
        Index("uq_reservations_effective_student", "student_id", unique=True,
              postgresql_where=text("status IN ('pending','active')"), sqlite_where=text("status IN ('pending','active')")),
        Index("ix_reservations_status_created", "status", "created_at"),
        Index("ix_reservations_original_enrollment", "original_enrollment_id"),
        Index("ix_reservations_request", "request_id"),
    )
