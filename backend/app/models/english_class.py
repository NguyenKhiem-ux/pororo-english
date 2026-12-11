import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import BigInteger, CheckConstraint, Date, DateTime, ForeignKey, Index, Integer, Numeric, String, Text, func, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db_base import Base
from app.models.course import Course


class EnglishClass(Base):
    __tablename__ = "english_classes"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    course_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("courses.id", ondelete="RESTRICT"), nullable=False)
    min_students: Mapped[int] = mapped_column(Integer, nullable=False)
    max_students: Mapped[int] = mapped_column(Integer, nullable=False)
    study_pattern: Mapped[str] = mapped_column(String(3), nullable=False)
    shift_code: Mapped[str] = mapped_column(String(20), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default=text("'pending'"))
    start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    passing_score_snapshot: Mapped[Decimal | None] = mapped_column(Numeric(4, 2), nullable=True)
    total_sessions_snapshot: Mapped[int | None] = mapped_column(Integer, nullable=True)
    completed_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"))
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cancellation_reason: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    course: Mapped[Course] = relationship(lazy="joined")

    @property
    def course_name(self) -> str:
        return self.course.name

    @property
    def evaluation_passing_score(self) -> Decimal | None:
        return self.passing_score_snapshot if self.status == "completed" else self.course.passing_score

    __table_args__ = (
        CheckConstraint("length(trim(name)) > 0", name="ck_classes_name_not_blank"),
        CheckConstraint("min_students > 0 AND max_students >= min_students", name="ck_classes_capacity"),
        CheckConstraint("study_pattern IN ('246', '357')", name="ck_classes_study_pattern"),
        CheckConstraint("shift_code IN ('evening_1', 'evening_2')", name="ck_classes_shift_code"),
        CheckConstraint("status IN ('pending', 'ongoing', 'completed', 'cancelled')", name="ck_classes_status"),
        CheckConstraint(
            "(status = 'cancelled' AND cancelled_by IS NOT NULL AND cancelled_at IS NOT NULL "
            "AND cancellation_reason IS NOT NULL AND length(trim(cancellation_reason)) BETWEEN 1 AND 500) OR "
            "(status <> 'cancelled' AND cancelled_by IS NULL AND cancelled_at IS NULL AND cancellation_reason IS NULL)",
            name="ck_classes_cancellation",
        ),
        CheckConstraint("total_sessions_snapshot IS NULL OR total_sessions_snapshot > 0", name="ck_classes_total_sessions_snapshot"),
        CheckConstraint(
            "passing_score_snapshot IS NULL OR (passing_score_snapshot >= 0 AND passing_score_snapshot <= 10)",
            name="ck_classes_passing_score_snapshot",
        ),
        CheckConstraint(
            "(start_date IS NULL AND end_date IS NULL) OR "
            "(start_date IS NOT NULL AND end_date IS NOT NULL AND start_date <= end_date)",
            name="ck_classes_date_range",
        ),
        Index("ix_classes_course_id", "course_id"),
        Index("ix_classes_status_created_at", "status", "created_at"),
        Index("uq_classes_name", "name", unique=True),
    )


class ClassCodeCounter(Base):
    __tablename__ = "class_code_counters"

    course_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("courses.id", ondelete="RESTRICT"), primary_key=True)
    study_pattern: Mapped[str] = mapped_column(String(3), primary_key=True)
    shift_code: Mapped[str] = mapped_column(String(20), primary_key=True)
    creation_month: Mapped[date] = mapped_column(Date, primary_key=True)
    last_value: Mapped[int] = mapped_column(BigInteger, nullable=False)

    __table_args__ = (
        CheckConstraint("last_value > 0", name="ck_class_code_counter_positive"),
        CheckConstraint("study_pattern IN ('246', '357')", name="ck_class_code_counter_pattern"),
        CheckConstraint("shift_code IN ('evening_1', 'evening_2')", name="ck_class_code_counter_shift"),
    )
