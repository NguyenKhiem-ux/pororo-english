import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, DateTime, Index, Integer, Numeric, String, Text, func, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db_base import Base


class Course(Base):
    __tablename__ = "courses"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    code: Mapped[str | None] = mapped_column(String(50), nullable=True)
    default_min_students: Mapped[int | None] = mapped_column(Integer, nullable=True)
    default_max_students: Mapped[int | None] = mapped_column(Integer, nullable=True)
    program: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    duration_months: Mapped[int] = mapped_column(Integer, nullable=False)
    standard_tuition: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    total_sessions: Mapped[int | None] = mapped_column(Integer, nullable=True)
    passing_score: Mapped[Decimal | None] = mapped_column(Numeric(4, 2), nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default=text("'active'"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        CheckConstraint("length(trim(name)) > 0", name="ck_courses_name_not_blank"),
        CheckConstraint("length(trim(program)) > 0", name="ck_courses_program_not_blank"),
        CheckConstraint("description IS NULL OR length(description) <= 1000", name="ck_courses_description_length"),
        CheckConstraint("duration_months BETWEEN 1 AND 120", name="ck_courses_duration"),
        CheckConstraint("standard_tuition >= 0 AND standard_tuition <= 999999999999.99", name="ck_courses_tuition"),
        CheckConstraint("total_sessions IS NULL OR total_sessions > 0", name="ck_courses_total_sessions"),
        CheckConstraint("passing_score IS NULL OR (passing_score >= 0 AND passing_score <= 10)", name="ck_courses_passing_score"),
        CheckConstraint("status IN ('active', 'inactive')", name="ck_courses_status"),
        Index("ix_courses_deleted_status", "deleted_at", "status"),
        Index("uq_courses_code", "code", unique=True),
        CheckConstraint("code IS NULL OR code ~ '^[A-Z0-9_-]{1,50}$'", name="ck_courses_code").ddl_if(dialect="postgresql"),
        CheckConstraint(
            "(default_min_students IS NULL AND default_max_students IS NULL) OR "
            "(default_min_students IS NOT NULL AND default_max_students IS NOT NULL "
            "AND default_min_students > 0 AND default_max_students >= default_min_students)",
            name="ck_courses_default_capacity",
        ),
    )
