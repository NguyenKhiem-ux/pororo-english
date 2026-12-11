import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Numeric, String, Text, UniqueConstraint, case, func, or_
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db_base import Base
from app.models.english_class import EnglishClass
from app.models.user import User


def evaluate_course_outcome(
    class_status: str,
    final_score: Decimal | None,
    passing_score: Decimal | None,
) -> str:
    if class_status != "completed":
        return "in_progress"
    if final_score is None or passing_score is None:
        return "not_evaluated"
    return "passed" if final_score >= passing_score else "failed"


def course_outcome_expression(class_status, final_score, passing_score):
    """SQL counterpart of evaluate_course_outcome, shared by filtered statistics."""
    return case(
        (class_status != "completed", "in_progress"),
        (or_(final_score.is_(None), passing_score.is_(None)), "not_evaluated"),
        (final_score >= passing_score, "passed"),
        else_="failed",
    )


class LearningResult(Base):
    __tablename__ = "learning_results"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    class_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("english_classes.id", ondelete="RESTRICT"), nullable=False)
    student_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    midterm_score: Mapped[Decimal | None] = mapped_column(Numeric(), nullable=True)
    final_score: Mapped[Decimal | None] = mapped_column(Numeric(), nullable=True)
    missing_final_reason: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_by: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    english_class: Mapped[EnglishClass] = relationship(lazy="joined")
    student: Mapped[User] = relationship(foreign_keys=[student_id], lazy="joined")
    updater: Mapped[User] = relationship(foreign_keys=[updated_by], lazy="joined")

    @property
    def class_name(self) -> str:
        return self.english_class.name

    @property
    def student_name(self) -> str:
        return self.student.full_name

    @property
    def student_email(self) -> str:
        return self.student.email

    @property
    def updater_name(self) -> str:
        return self.updater.full_name

    @property
    def average_score(self) -> Decimal | None:
        # Deprecated read field retained for old clients; KQ02 has no average score.
        return None

    @property
    def passing_score(self) -> Decimal | None:
        return self.english_class.evaluation_passing_score

    @property
    def outcome_status(self) -> str:
        return evaluate_course_outcome(self.english_class.status, self.final_score, self.passing_score)

    __table_args__ = (
        CheckConstraint("midterm_score IS NULL OR (midterm_score >= 0 AND midterm_score <= 10)", name="ck_learning_results_midterm"),
        CheckConstraint("final_score IS NULL OR (final_score >= 0 AND final_score <= 10)", name="ck_learning_results_final"),
        CheckConstraint("comment IS NULL OR length(comment) <= 1000", name="ck_learning_results_comment_length"),
        UniqueConstraint("class_id", "student_id", name="uq_learning_results_class_student"),
        Index("ix_learning_results_student", "student_id"),
        Index("ix_learning_results_updated_at", "updated_at"),
    )
