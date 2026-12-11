"""Create courses table.

Revision ID: a482c7e910bd
Revises: 6c9100fb5899
"""
from alembic import op
import sqlalchemy as sa


revision = "a482c7e910bd"
down_revision = "6c9100fb5899"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "courses",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("name", sa.String(150), nullable=False),
        sa.Column("program", sa.String(100), nullable=False),
        sa.Column("duration_months", sa.Integer(), nullable=False),
        sa.Column("standard_tuition", sa.Numeric(14, 2), nullable=False),
        sa.Column("status", sa.String(20), server_default=sa.text("'active'"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("length(trim(name)) > 0", name="ck_courses_name_not_blank"),
        sa.CheckConstraint("length(trim(program)) > 0", name="ck_courses_program_not_blank"),
        sa.CheckConstraint("duration_months BETWEEN 1 AND 120", name="ck_courses_duration"),
        sa.CheckConstraint("standard_tuition >= 0 AND standard_tuition <= 999999999999.99", name="ck_courses_tuition"),
        sa.CheckConstraint("status IN ('active', 'inactive')", name="ck_courses_status"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_courses_deleted_status", "courses", ["deleted_at", "status"])


def downgrade() -> None:
    op.drop_index("ix_courses_deleted_status", table_name="courses")
    op.drop_table("courses")
