"""Allow per-session rooms and lock the class session target.

Revision ID: e8a4f1c2b903
Revises: d92c4a7b1e63
"""
from alembic import op
import sqlalchemy as sa

revision = "e8a4f1c2b903"
down_revision = "d92c4a7b1e63"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if op.get_bind().dialect.name == "sqlite":
        with op.batch_alter_table("english_classes") as batch:
            batch.add_column(sa.Column("total_sessions_snapshot", sa.Integer(), nullable=True))
            batch.create_check_constraint("ck_classes_total_sessions_snapshot", "total_sessions_snapshot IS NULL OR total_sessions_snapshot > 0")
        with op.batch_alter_table("class_sessions") as batch:
            batch.alter_column("room_allocation_id", existing_type=sa.UUID(), nullable=True)
    else:
        op.add_column("english_classes", sa.Column("total_sessions_snapshot", sa.Integer(), nullable=True))
        op.create_check_constraint("ck_classes_total_sessions_snapshot", "english_classes", "total_sessions_snapshot IS NULL OR total_sessions_snapshot > 0")
        op.alter_column("class_sessions", "room_allocation_id", existing_type=sa.UUID(), nullable=True)
    op.drop_index("uq_assignments_active_teacher_slot", table_name="teacher_assignments")
    op.drop_index("uq_allocations_active_room_slot", table_name="room_allocations")


def downgrade() -> None:
    if op.get_bind().dialect.name == "sqlite":
        with op.batch_alter_table("class_sessions") as batch:
            batch.alter_column("room_allocation_id", existing_type=sa.UUID(), nullable=False)
        with op.batch_alter_table("english_classes") as batch:
            batch.drop_constraint("ck_classes_total_sessions_snapshot", type_="check")
            batch.drop_column("total_sessions_snapshot")
    else:
        op.alter_column("class_sessions", "room_allocation_id", existing_type=sa.UUID(), nullable=False)
        op.drop_constraint("ck_classes_total_sessions_snapshot", "english_classes", type_="check")
        op.drop_column("english_classes", "total_sessions_snapshot")
    op.create_index("uq_assignments_active_teacher_slot", "teacher_assignments", ["teacher_id", "study_pattern", "shift_code"], unique=True, postgresql_where=sa.text("status = 'active'"), sqlite_where=sa.text("status = 'active'"))
    op.create_index("uq_allocations_active_room_slot", "room_allocations", ["room_id", "study_pattern", "shift_code"], unique=True, postgresql_where=sa.text("status = 'active'"), sqlite_where=sa.text("status = 'active'"))
