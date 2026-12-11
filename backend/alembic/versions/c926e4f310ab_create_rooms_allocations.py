"""Create rooms and room allocations.

Revision ID: c926e4f310ab
Revises: b715da809e23
"""
from alembic import op
import sqlalchemy as sa

revision = "c926e4f310ab"
down_revision = "b715da809e23"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "rooms",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("capacity", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default=sa.text("'active'")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint("length(trim(name)) > 0", name="ck_rooms_name"),
        sa.CheckConstraint("capacity > 0", name="ck_rooms_capacity"),
        sa.CheckConstraint("status IN ('active', 'inactive')", name="ck_rooms_status"),
    )
    op.create_index("uq_rooms_name_lower", "rooms", [sa.literal_column("lower(name)")], unique=True)
    op.create_table(
        "room_allocations",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("room_id", sa.UUID(), nullable=False),
        sa.Column("class_id", sa.UUID(), nullable=False),
        sa.Column("study_pattern", sa.String(3), nullable=False),
        sa.Column("shift_code", sa.String(20), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default=sa.text("'active'")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["room_id"], ["rooms.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["class_id"], ["english_classes.id"], ondelete="RESTRICT"),
        sa.CheckConstraint("study_pattern IN ('246', '357')", name="ck_allocations_pattern"),
        sa.CheckConstraint("shift_code IN ('evening_1', 'evening_2')", name="ck_allocations_shift"),
        sa.CheckConstraint("(status = 'active' AND cancelled_at IS NULL) OR (status = 'cancelled' AND cancelled_at IS NOT NULL)", name="ck_allocations_status"),
    )
    op.create_index("ix_allocations_room_id", "room_allocations", ["room_id"])
    op.create_index("ix_allocations_class_id", "room_allocations", ["class_id"])
    op.create_index("uq_allocations_active_class", "room_allocations", ["class_id"], unique=True,
                    postgresql_where=sa.text("status = 'active'"), sqlite_where=sa.text("status = 'active'"))
    op.create_index("uq_allocations_active_room_slot", "room_allocations", ["room_id", "study_pattern", "shift_code"], unique=True,
                    postgresql_where=sa.text("status = 'active'"), sqlite_where=sa.text("status = 'active'"))


def downgrade() -> None:
    op.drop_table("room_allocations")
    op.drop_table("rooms")
