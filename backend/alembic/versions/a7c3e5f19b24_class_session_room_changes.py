"""Record the history of room changes for class sessions.

Revision ID: a7c3e5f19b24
Revises: c04e9a3b7d82
"""

from alembic import op
import sqlalchemy as sa


revision = "a7c3e5f19b24"
down_revision = "c04e9a3b7d82"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "class_session_room_changes",
        sa.Column("id", sa.UUID(), primary_key=True, nullable=False),
        sa.Column("session_id", sa.UUID(), sa.ForeignKey("class_sessions.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("old_room_id", sa.UUID(), sa.ForeignKey("rooms.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("new_room_id", sa.UUID(), sa.ForeignKey("rooms.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("changed_by", sa.UUID(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("changed_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("is_exception", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.CheckConstraint("old_room_id <> new_room_id", name="ck_room_changes_different_rooms"),
        sa.CheckConstraint("length(trim(reason)) BETWEEN 5 AND 500", name="ck_room_changes_reason"),
    )
    op.create_index("ix_room_changes_session_changed_at", "class_session_room_changes", ["session_id", "changed_at"])


def downgrade() -> None:
    if op.get_bind().execute(sa.text("SELECT 1 FROM class_session_room_changes LIMIT 1")).first():
        raise RuntimeError("Cannot downgrade: class session room change history exists")
    op.drop_index("ix_room_changes_session_changed_at", table_name="class_session_room_changes")
    op.drop_table("class_session_room_changes")
