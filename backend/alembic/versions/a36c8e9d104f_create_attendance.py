"""Create student attendance records.

Revision ID: a36c8e9d104f
Revises: f259b7c643de
"""
from alembic import op
import sqlalchemy as sa


revision = "a36c8e9d104f"
down_revision = "f259b7c643de"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "attendance",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("session_id", sa.UUID(), nullable=False),
        sa.Column("student_id", sa.UUID(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("marked_by", sa.UUID(), nullable=False),
        sa.Column("marked_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("status IN ('present', 'absent', 'excused')", name="ck_attendance_status"),
        sa.CheckConstraint("note IS NULL OR length(note) <= 500", name="ck_attendance_note_length"),
        sa.ForeignKeyConstraint(["session_id"], ["class_sessions.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["student_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["marked_by"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("session_id", "student_id", name="uq_attendance_session_student"),
    )
    op.create_index("ix_attendance_student", "attendance", ["student_id"])
    op.create_index("ix_attendance_marked_at", "attendance", ["marked_at"])


def downgrade() -> None:
    op.drop_table("attendance")
