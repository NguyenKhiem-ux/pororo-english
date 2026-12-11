"""Audit attendance changes after session confirmation.

Revision ID: b93d8f4c2a61
Revises: f61e2d4c9a70
"""

from alembic import op
import sqlalchemy as sa


revision = "b93d8f4c2a61"
down_revision = "f61e2d4c9a70"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "attendance_changes",
        sa.Column("id", sa.UUID(), primary_key=True, nullable=False),
        sa.Column("attendance_id", sa.UUID(), sa.ForeignKey("attendance.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("changed_by", sa.UUID(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("changed_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("old_status", sa.String(20), nullable=True),
        sa.Column("new_status", sa.String(20), nullable=False),
        sa.Column("old_note", sa.Text(), nullable=True),
        sa.Column("new_note", sa.Text(), nullable=True),
        sa.CheckConstraint("old_status IS NULL OR old_status IN ('present', 'absent', 'excused')", name="ck_attendance_changes_old_status"),
        sa.CheckConstraint("new_status IN ('present', 'absent', 'excused')", name="ck_attendance_changes_new_status"),
        sa.CheckConstraint("old_note IS NULL OR length(old_note) <= 500", name="ck_attendance_changes_old_note"),
        sa.CheckConstraint("new_note IS NULL OR length(new_note) <= 500", name="ck_attendance_changes_new_note"),
    )
    op.create_index("ix_attendance_changes_attendance_changed_at", "attendance_changes", ["attendance_id", "changed_at"])


def downgrade() -> None:
    if op.get_bind().execute(sa.text("SELECT 1 FROM attendance_changes LIMIT 1")).first():
        raise RuntimeError("Cannot downgrade: attendance change history exists")
    op.drop_index("ix_attendance_changes_attendance_changed_at", table_name="attendance_changes")
    op.drop_table("attendance_changes")
