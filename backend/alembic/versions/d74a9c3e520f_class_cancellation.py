"""Preserve cancelled classes and allow enrollment history per request.

Revision ID: d74a9c3e520f
Revises: c63f8b2a410e
"""
from alembic import op
import sqlalchemy as sa

revision = "d74a9c3e520f"
down_revision = "c63f8b2a410e"
branch_labels = None
depends_on = None

OLD_ACTIONS = "'submit', 'propose', 'confirm_proposal', 'reject_proposal', 'approve', 'reject', 'assign', 'adjust_preferences', 'cancel'"
CANCELLATION_CHECK = (
    "(status = 'cancelled' AND cancelled_by IS NOT NULL AND cancelled_at IS NOT NULL "
    "AND cancellation_reason IS NOT NULL AND length(trim(cancellation_reason)) BETWEEN 1 AND 500) OR "
    "(status <> 'cancelled' AND cancelled_by IS NULL AND cancelled_at IS NULL AND cancellation_reason IS NULL)"
)


def upgrade():
    unique = [c for c in sa.inspect(op.get_bind()).get_unique_constraints("enrollments") if c["column_names"] == ["request_id"]]
    if len(unique) != 1:
        raise RuntimeError("Unexpected enrollment request constraint; inspect it before migrating.")
    with op.batch_alter_table("enrollments", naming_convention={"uq": "uq_%(table_name)s_%(column_0_name)s"}) as batch:
        batch.drop_constraint(unique[0]["name"] or "uq_enrollments_request_id", type_="unique")
        batch.create_index("uq_enrollments_active_request", ["request_id"], unique=True,
                           postgresql_where=sa.text("status = 'active'"), sqlite_where=sa.text("status = 'active'"))
    with op.batch_alter_table("english_classes") as batch:
        batch.add_column(sa.Column("cancelled_by", sa.UUID(), nullable=True))
        batch.add_column(sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True))
        batch.add_column(sa.Column("cancellation_reason", sa.Text(), nullable=True))
        batch.create_foreign_key("fk_classes_cancelled_by", "users", ["cancelled_by"], ["id"], ondelete="RESTRICT")
        batch.drop_constraint("ck_classes_status", type_="check")
        batch.create_check_constraint("ck_classes_status", "status IN ('pending', 'ongoing', 'completed', 'cancelled')")
        batch.create_check_constraint("ck_classes_cancellation", CANCELLATION_CHECK)
    with op.batch_alter_table("registration_request_history") as batch:
        batch.drop_constraint("ck_registration_history_action", type_="check")
        batch.create_check_constraint("ck_registration_history_action", f"action IN ({OLD_ACTIONS}, 'class_cancelled', 'course_deactivated')")


def downgrade():
    connection = op.get_bind()
    if connection.execute(sa.text("SELECT 1 FROM english_classes WHERE status='cancelled' LIMIT 1")).first() or connection.execute(sa.text(
        "SELECT 1 FROM registration_request_history WHERE action IN ('class_cancelled', 'course_deactivated') LIMIT 1"
    )).first() or connection.execute(sa.text("SELECT 1 FROM enrollments GROUP BY request_id HAVING count(*) > 1 LIMIT 1")).first():
        raise RuntimeError("Cannot downgrade while Phase 5 history or repeated enrollments exist; preserve these records.")
    with op.batch_alter_table("registration_request_history") as batch:
        batch.drop_constraint("ck_registration_history_action", type_="check")
        batch.create_check_constraint("ck_registration_history_action", f"action IN ({OLD_ACTIONS})")
    with op.batch_alter_table("english_classes") as batch:
        batch.drop_constraint("ck_classes_cancellation", type_="check")
        batch.drop_constraint("ck_classes_status", type_="check")
        batch.create_check_constraint("ck_classes_status", "status IN ('pending', 'ongoing', 'completed')")
        batch.drop_constraint("fk_classes_cancelled_by", type_="foreignkey")
        for name in ("cancellation_reason", "cancelled_at", "cancelled_by"):
            batch.drop_column(name)
    with op.batch_alter_table("enrollments") as batch:
        batch.drop_index("uq_enrollments_active_request")
        batch.create_unique_constraint("enrollments_request_id_key", ["request_id"])
