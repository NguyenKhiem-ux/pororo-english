"""Create class sessions and optional class date range.

Revision ID: f259b7c643de
Revises: e148a6b532cd
"""
from alembic import op
import sqlalchemy as sa


revision = "f259b7c643de"
down_revision = "e148a6b532cd"
branch_labels = None
depends_on = None


def upgrade() -> None:
    date_check = (
        "(start_date IS NULL AND end_date IS NULL) OR "
        "(start_date IS NOT NULL AND end_date IS NOT NULL AND start_date <= end_date)"
    )
    if op.get_bind().dialect.name == "sqlite":
        with op.batch_alter_table("english_classes") as batch:
            batch.add_column(sa.Column("start_date", sa.Date(), nullable=True))
            batch.add_column(sa.Column("end_date", sa.Date(), nullable=True))
            batch.create_check_constraint("ck_classes_date_range", date_check)
    else:
        op.add_column("english_classes", sa.Column("start_date", sa.Date(), nullable=True))
        op.add_column("english_classes", sa.Column("end_date", sa.Date(), nullable=True))
        op.create_check_constraint("ck_classes_date_range", "english_classes", date_check)

    op.create_table(
        "class_sessions",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("class_id", sa.UUID(), nullable=False),
        sa.Column("teacher_assignment_id", sa.UUID(), nullable=False),
        sa.Column("room_allocation_id", sa.UUID(), nullable=False),
        sa.Column("teacher_id", sa.UUID(), nullable=False),
        sa.Column("room_id", sa.UUID(), nullable=False),
        sa.Column("session_date", sa.Date(), nullable=False),
        sa.Column("shift_code", sa.String(20), nullable=False),
        sa.Column("start_time", sa.Time(), nullable=False),
        sa.Column("end_time", sa.Time(), nullable=False),
        sa.Column("status", sa.String(20), server_default=sa.text("'scheduled'"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("shift_code IN ('evening_1', 'evening_2')", name="ck_class_sessions_shift"),
        sa.CheckConstraint("status IN ('scheduled', 'completed', 'cancelled')", name="ck_class_sessions_status"),
        sa.CheckConstraint(
            "(shift_code = 'evening_1' AND CAST(start_time AS TEXT) LIKE '18:00:00%' AND CAST(end_time AS TEXT) LIKE '19:45:00%') OR "
            "(shift_code = 'evening_2' AND CAST(start_time AS TEXT) LIKE '20:00:00%' AND CAST(end_time AS TEXT) LIKE '21:45:00%')",
            name="ck_class_sessions_shift_times",
        ),
        sa.ForeignKeyConstraint(["class_id"], ["english_classes.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["teacher_assignment_id"], ["teacher_assignments.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["room_allocation_id"], ["room_allocations.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["teacher_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["room_id"], ["rooms.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_class_sessions_class_date", "class_sessions", ["class_id", "session_date"])
    op.create_index("ix_class_sessions_teacher_date", "class_sessions", ["teacher_id", "session_date"])
    op.create_index("ix_class_sessions_room_date", "class_sessions", ["room_id", "session_date"])
    for name, column in (
        ("uq_class_sessions_live_class_slot", "class_id"),
        ("uq_class_sessions_live_teacher_slot", "teacher_id"),
        ("uq_class_sessions_live_room_slot", "room_id"),
    ):
        op.create_index(
            name,
            "class_sessions",
            [column, "session_date", "shift_code"],
            unique=True,
            postgresql_where=sa.text("status <> 'cancelled'"),
            sqlite_where=sa.text("status <> 'cancelled'"),
        )


def downgrade() -> None:
    op.drop_table("class_sessions")
    if op.get_bind().dialect.name == "sqlite":
        with op.batch_alter_table("english_classes") as batch:
            batch.drop_constraint("ck_classes_date_range", type_="check")
            batch.drop_column("end_date")
            batch.drop_column("start_date")
    else:
        op.drop_constraint("ck_classes_date_range", "english_classes", type_="check")
        op.drop_column("english_classes", "end_date")
        op.drop_column("english_classes", "start_date")
