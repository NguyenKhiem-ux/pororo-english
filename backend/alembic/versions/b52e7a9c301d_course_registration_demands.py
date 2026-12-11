"""Allow course registration demands without assigning a class.

Revision ID: b52e7a9c301d
Revises: a91d6e3f720b
"""
from alembic import op
import sqlalchemy as sa

revision = "b52e7a9c301d"
down_revision = "a91d6e3f720b"
branch_labels = None
depends_on = None

DEMAND_CHECK = (
    "(course_id IS NULL AND requested_class_id IS NOT NULL AND study_pattern IS NULL AND shift_code IS NULL) OR "
    "(course_id IS NOT NULL AND study_pattern IS NOT NULL AND study_pattern IN ('246', '357') "
    "AND shift_code IS NOT NULL AND shift_code IN ('evening_1', 'evening_2'))"
)


def upgrade():
    with op.batch_alter_table("registration_requests") as batch:
        batch.add_column(sa.Column("course_id", sa.UUID(), nullable=True))
        batch.add_column(sa.Column("study_pattern", sa.String(20), nullable=True))
        batch.add_column(sa.Column("shift_code", sa.String(20), nullable=True))
        batch.alter_column("requested_class_id", existing_type=sa.UUID(), nullable=True)
        batch.create_foreign_key("fk_registration_requests_course", "courses", ["course_id"], ["id"], ondelete="RESTRICT")
        batch.create_check_constraint("ck_registration_requests_course_demand", DEMAND_CHECK)


def downgrade():
    if op.get_bind().execute(sa.text("SELECT 1 FROM registration_requests WHERE course_id IS NOT NULL LIMIT 1")).first():
        raise RuntimeError("Cannot downgrade while course registration demands exist; preserve these records.")
    with op.batch_alter_table("registration_requests") as batch:
        batch.drop_constraint("ck_registration_requests_course_demand", type_="check")
        batch.drop_constraint("fk_registration_requests_course", type_="foreignkey")
        batch.drop_column("shift_code")
        batch.drop_column("study_pattern")
        batch.drop_column("course_id")
        batch.alter_column("requested_class_id", existing_type=sa.UUID(), nullable=False)
