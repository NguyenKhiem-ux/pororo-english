"""Keep dropout on each enrollment and retain mark/reversal history.

Revision ID: f96c1e5a742b
Revises: e85b0d4f631a
"""
from alembic import op
import sqlalchemy as sa

revision = "f96c1e5a742b"
down_revision = "e85b0d4f631a"
branch_labels = None
depends_on = None

OLD_ACTIONS = "'submit','propose','confirm_proposal','reject_proposal','approve','reject','assign','adjust_preferences','cancel','class_cancelled','course_deactivated','reservation_requested','reservation_approved','reservation_rejected','reservation_resumed','reservation_closed'"


def upgrade():
    with op.batch_alter_table("enrollments") as batch:
        batch.add_column(sa.Column("dropped_out_at", sa.DateTime(timezone=True), nullable=True))
        batch.add_column(sa.Column("dropped_out_by", sa.UUID(), nullable=True))
        batch.create_foreign_key("fk_enrollments_dropped_out_by", "users", ["dropped_out_by"], ["id"], ondelete="RESTRICT")
        batch.create_check_constraint("ck_enrollments_dropout", "(dropped_out_at IS NULL AND dropped_out_by IS NULL) OR (dropped_out_at IS NOT NULL AND dropped_out_by IS NOT NULL)")
    with op.batch_alter_table("registration_request_history") as batch:
        batch.add_column(sa.Column("enrollment_id", sa.UUID(), nullable=True))
        batch.create_foreign_key("fk_registration_history_enrollment", "enrollments", ["enrollment_id"], ["id"], ondelete="RESTRICT")
        batch.drop_constraint("ck_registration_history_action", type_="check")
        batch.create_check_constraint("ck_registration_history_action", f"action IN ({OLD_ACTIONS},'dropout_marked','dropout_reversed')")
        batch.create_check_constraint("ck_registration_history_dropout", "action NOT IN ('dropout_marked','dropout_reversed') OR enrollment_id IS NOT NULL")


def downgrade():
    c = op.get_bind()
    if c.execute(sa.text("SELECT 1 FROM enrollments WHERE dropped_out_at IS NOT NULL OR dropped_out_by IS NOT NULL LIMIT 1")).first() or c.execute(sa.text("SELECT 1 FROM registration_request_history WHERE enrollment_id IS NOT NULL OR action IN ('dropout_marked','dropout_reversed') LIMIT 1")).first():
        raise RuntimeError("Cannot downgrade while dropout state or enrollment history exists; preserve these records.")
    with op.batch_alter_table("registration_request_history") as batch:
        batch.drop_constraint("ck_registration_history_dropout", type_="check")
        batch.drop_constraint("ck_registration_history_action", type_="check")
        batch.create_check_constraint("ck_registration_history_action", f"action IN ({OLD_ACTIONS})")
        batch.drop_constraint("fk_registration_history_enrollment", type_="foreignkey")
        batch.drop_column("enrollment_id")
    with op.batch_alter_table("enrollments") as batch:
        batch.drop_constraint("ck_enrollments_dropout", type_="check")
        batch.drop_constraint("fk_enrollments_dropped_out_by", type_="foreignkey")
        batch.drop_column("dropped_out_by")
        batch.drop_column("dropped_out_at")
