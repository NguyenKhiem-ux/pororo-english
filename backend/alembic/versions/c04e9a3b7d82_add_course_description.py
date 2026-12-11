"""Add nullable plain-text course description without backfilling legacy rows.

Revision ID: c04e9a3b7d82
Revises: b93d8f4c2a61
"""
from alembic import op
import sqlalchemy as sa


revision = "c04e9a3b7d82"
down_revision = "b93d8f4c2a61"
branch_labels = None
depends_on = None

CHECK = "ck_courses_description_length"
CONDITION = "description IS NULL OR length(description) <= 1000"


def upgrade() -> None:
    if op.get_bind().dialect.name == "sqlite":
        # An inline check avoids rebuilding a table referenced by existing classes.
        op.add_column("courses", sa.Column("description", sa.Text(), sa.CheckConstraint(CONDITION, name=CHECK), nullable=True))
    else:
        op.add_column("courses", sa.Column("description", sa.Text(), nullable=True))
        op.create_check_constraint(CHECK, "courses", CONDITION)


def downgrade() -> None:
    if op.get_bind().execute(sa.text("SELECT 1 FROM courses WHERE description IS NOT NULL LIMIT 1")).first():
        raise RuntimeError("Cannot downgrade: course descriptions exist")
    if op.get_bind().dialect.name == "sqlite":
        op.drop_column("courses", "description")
    else:
        op.drop_constraint(CHECK, "courses", type_="check")
        op.drop_column("courses", "description")
