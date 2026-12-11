"""Create English classes.

Revision ID: b715da809e23
Revises: a482c7e910bd
"""
from alembic import op
import sqlalchemy as sa

revision = "b715da809e23"
down_revision = "a482c7e910bd"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "english_classes",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("name", sa.String(150), nullable=False),
        sa.Column("course_id", sa.UUID(), nullable=False),
        sa.Column("min_students", sa.Integer(), nullable=False),
        sa.Column("max_students", sa.Integer(), nullable=False),
        sa.Column("study_pattern", sa.String(3), nullable=False),
        sa.Column("shift_code", sa.String(20), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default=sa.text("'pending'")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("length(trim(name)) > 0", name="ck_classes_name_not_blank"),
        sa.CheckConstraint("min_students > 0 AND max_students >= min_students", name="ck_classes_capacity"),
        sa.CheckConstraint("study_pattern IN ('246', '357')", name="ck_classes_study_pattern"),
        sa.CheckConstraint("shift_code IN ('evening_1', 'evening_2')", name="ck_classes_shift_code"),
        sa.CheckConstraint("status IN ('pending', 'ongoing', 'completed')", name="ck_classes_status"),
        sa.ForeignKeyConstraint(["course_id"], ["courses.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_classes_course_id", "english_classes", ["course_id"])
    op.create_index("ix_classes_status_created_at", "english_classes", ["status", "created_at"])


def downgrade() -> None:
    op.drop_index("ix_classes_status_created_at", table_name="english_classes")
    op.drop_index("ix_classes_course_id", table_name="english_classes")
    op.drop_table("english_classes")
