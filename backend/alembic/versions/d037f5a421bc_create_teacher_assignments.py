"""Create teacher assignments with protected history and active schedule indexes.

Revision ID: d037f5a421bc
Revises: c926e4f310ab
"""
from alembic import op
import sqlalchemy as sa

revision = "d037f5a421bc"
down_revision = "c926e4f310ab"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "teacher_assignments",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("teacher_id", sa.UUID(), nullable=False),
        sa.Column("class_id", sa.UUID(), nullable=False),
        sa.Column("study_pattern", sa.String(3), nullable=False),
        sa.Column("shift_code", sa.String(20), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default=sa.text("'active'")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["teacher_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["class_id"], ["english_classes.id"], ondelete="RESTRICT"),
        sa.CheckConstraint("study_pattern IN ('246', '357')", name="ck_assignments_pattern"),
        sa.CheckConstraint("shift_code IN ('evening_1', 'evening_2')", name="ck_assignments_shift"),
        sa.CheckConstraint("(status = 'active' AND cancelled_at IS NULL) OR (status = 'cancelled' AND cancelled_at IS NOT NULL)", name="ck_assignments_status"),
    )
    op.create_index("ix_assignments_teacher_id", "teacher_assignments", ["teacher_id"])
    op.create_index("ix_assignments_class_id", "teacher_assignments", ["class_id"])
    op.create_index("uq_assignments_active_class", "teacher_assignments", ["class_id"], unique=True,
                    postgresql_where=sa.text("status = 'active'"), sqlite_where=sa.text("status = 'active'"))
    op.create_index("uq_assignments_active_teacher_slot", "teacher_assignments", ["teacher_id", "study_pattern", "shift_code"], unique=True,
                    postgresql_where=sa.text("status = 'active'"), sqlite_where=sa.text("status = 'active'"))


def downgrade() -> None:
    op.drop_table("teacher_assignments")
