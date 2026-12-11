import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, Text, func, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db_base import Base
from app.models.course import Course
from app.models.english_class import EnglishClass
from app.models.user import User


class RegistrationRequest(Base):
    __tablename__ = "registration_requests"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    student_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    requested_class_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("english_classes.id", ondelete="RESTRICT"))
    course_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("courses.id", ondelete="RESTRICT"))
    study_pattern: Mapped[str | None] = mapped_column(String(20))
    shift_code: Mapped[str | None] = mapped_column(String(20))
    proposed_class_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("english_classes.id", ondelete="RESTRICT"))
    status: Mapped[str] = mapped_column(String(40), nullable=False, server_default=text("'pending'"))
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    student: Mapped[User] = relationship(foreign_keys=[student_id], lazy="joined")
    requested_class: Mapped[EnglishClass | None] = relationship(foreign_keys=[requested_class_id], lazy="joined")
    course: Mapped[Course | None] = relationship(foreign_keys=[course_id], lazy="joined")
    proposed_class: Mapped[EnglishClass | None] = relationship(foreign_keys=[proposed_class_id], lazy="joined")
    reviewer: Mapped[User | None] = relationship(foreign_keys=[reviewed_by], lazy="joined")
    history: Mapped[list["RegistrationRequestHistory"]] = relationship(
        back_populates="request", order_by="RegistrationRequestHistory.created_at", lazy="selectin"
    )

    @property
    def student_name(self) -> str:
        return self.student.full_name

    @property
    def student_email(self) -> str:
        return self.student.email

    @property
    def student_phone(self) -> str | None:
        return self.student.phone

    @property
    def requested_class_name(self) -> str | None:
        return self.requested_class.name if self.requested_class else None

    @property
    def requested_course_id(self) -> uuid.UUID:
        return self.course_id if self.course_id is not None else self.requested_class.course_id

    @property
    def requested_course_name(self) -> str:
        return self.course.name if self.course else self.requested_class.course_name

    @property
    def proposed_class_name(self) -> str | None:
        return self.proposed_class.name if self.proposed_class else None

    @property
    def reviewer_name(self) -> str | None:
        return self.reviewer.full_name if self.reviewer else None

    __table_args__ = (
        CheckConstraint(
            "(course_id IS NULL AND requested_class_id IS NOT NULL AND study_pattern IS NULL AND shift_code IS NULL) OR "
            "(course_id IS NOT NULL AND study_pattern IS NOT NULL AND study_pattern IN ('246', '357') "
            "AND shift_code IS NOT NULL AND shift_code IN ('evening_1', 'evening_2'))",
            name="ck_registration_requests_course_demand",
        ),
        CheckConstraint(
            "status IN ('pending', 'awaiting_student_confirmation', 'student_confirmed', 'approved', 'rejected', 'cancelled')",
            name="ck_registration_requests_status",
        ),
        CheckConstraint(
            "status NOT IN ('awaiting_student_confirmation', 'student_confirmed') OR proposed_class_id IS NOT NULL",
            name="ck_registration_requests_proposal",
        ),
        CheckConstraint(
            "(reviewed_by IS NULL AND reviewed_at IS NULL) OR (reviewed_by IS NOT NULL AND reviewed_at IS NOT NULL)",
            name="ck_registration_requests_reviewer",
        ),
        Index("ix_registration_requests_student", "student_id"),
        Index("ix_registration_requests_status_created", "status", "created_at"),
        Index(
            "uq_registration_requests_open_student", "student_id", unique=True,
            postgresql_where=text("status IN ('pending', 'awaiting_student_confirmation', 'student_confirmed')"),
            sqlite_where=text("status IN ('pending', 'awaiting_student_confirmation', 'student_confirmed')"),
        ),
    )


class RegistrationRequestHistory(Base):
    __tablename__ = "registration_request_history"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    request_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("registration_requests.id", ondelete="RESTRICT"), nullable=False)
    actor_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    action: Mapped[str] = mapped_column(String(40), nullable=False)
    from_status: Mapped[str | None] = mapped_column(String(40))
    to_status: Mapped[str] = mapped_column(String(40), nullable=False)
    related_class_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("english_classes.id", ondelete="RESTRICT"))
    enrollment_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("enrollments.id", ondelete="RESTRICT"))
    note: Mapped[str | None] = mapped_column(Text)
    old_study_pattern: Mapped[str | None] = mapped_column(String(20))
    new_study_pattern: Mapped[str | None] = mapped_column(String(20))
    old_shift_code: Mapped[str | None] = mapped_column(String(20))
    new_shift_code: Mapped[str | None] = mapped_column(String(20))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    request: Mapped[RegistrationRequest] = relationship(back_populates="history")
    actor: Mapped[User] = relationship(lazy="joined")

    @property
    def actor_name(self) -> str:
        return self.actor.full_name

    __table_args__ = (
        CheckConstraint(
            "action IN ('submit', 'propose', 'confirm_proposal', 'reject_proposal', 'approve', 'reject', 'assign', 'adjust_preferences', 'cancel', 'class_cancelled', 'course_deactivated', 'reservation_requested', 'reservation_approved', 'reservation_rejected', 'reservation_resumed', 'reservation_closed', 'dropout_marked', 'dropout_reversed')",
            name="ck_registration_history_action",
        ),
        CheckConstraint(
            "to_status IN ('pending', 'awaiting_student_confirmation', 'student_confirmed', 'approved', 'rejected', 'cancelled')",
            name="ck_registration_history_to_status",
        ),
        CheckConstraint("note IS NULL OR length(note) <= 500", name="ck_registration_history_note"),
        CheckConstraint("action NOT IN ('dropout_marked','dropout_reversed') OR enrollment_id IS NOT NULL", name="ck_registration_history_dropout"),
        CheckConstraint(
            "(action = 'adjust_preferences' AND old_study_pattern IS NOT NULL AND new_study_pattern IS NOT NULL "
            "AND old_shift_code IS NOT NULL AND new_shift_code IS NOT NULL "
            "AND old_study_pattern IN ('246', '357') AND new_study_pattern IN ('246', '357') "
            "AND old_shift_code IN ('evening_1', 'evening_2') AND new_shift_code IN ('evening_1', 'evening_2')) OR "
            "(action <> 'adjust_preferences' AND old_study_pattern IS NULL AND new_study_pattern IS NULL "
            "AND old_shift_code IS NULL AND new_shift_code IS NULL)",
            name="ck_registration_history_preferences",
        ),
        Index("ix_registration_history_request", "request_id", "created_at"),
    )
