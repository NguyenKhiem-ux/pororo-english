"""Track cancellation, make-up, confirmation, and class completion.

Revision ID: f61e2d4c9a70
Revises: e8a4f1c2b903
"""
from alembic import op
import sqlalchemy as sa

revision = "f61e2d4c9a70"
down_revision = "e8a4f1c2b903"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("class_sessions") as batch:
        batch.add_column(sa.Column("makeup_for_session_id", sa.UUID(), nullable=True))
        batch.add_column(sa.Column("cancellation_reason", sa.Text(), nullable=True))
        batch.add_column(sa.Column("cancellation_exception_reason", sa.Text(), nullable=True))
        batch.add_column(sa.Column("cancelled_by", sa.UUID(), nullable=True))
        batch.add_column(sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True))
        batch.add_column(sa.Column("confirmation_exception_reason", sa.Text(), nullable=True))
        batch.add_column(sa.Column("confirmed_by", sa.UUID(), nullable=True))
        batch.add_column(sa.Column("confirmed_at", sa.DateTime(timezone=True), nullable=True))
        batch.create_foreign_key("fk_sessions_makeup_for", "class_sessions", ["makeup_for_session_id"], ["id"], ondelete="RESTRICT")
        batch.create_foreign_key("fk_sessions_cancelled_by", "users", ["cancelled_by"], ["id"], ondelete="RESTRICT")
        batch.create_foreign_key("fk_sessions_confirmed_by", "users", ["confirmed_by"], ["id"], ondelete="RESTRICT")
        batch.create_check_constraint("ck_class_sessions_no_self_makeup", "makeup_for_session_id IS NULL OR makeup_for_session_id <> id")
        batch.create_check_constraint("ck_class_sessions_cancellation_reason", "cancellation_reason IS NULL OR length(trim(cancellation_reason)) BETWEEN 5 AND 500")
        batch.create_check_constraint("ck_class_sessions_cancel_exception_reason", "cancellation_exception_reason IS NULL OR length(trim(cancellation_exception_reason)) BETWEEN 5 AND 500")
        batch.create_check_constraint("ck_class_sessions_confirm_exception_reason", "confirmation_exception_reason IS NULL OR length(trim(confirmation_exception_reason)) BETWEEN 5 AND 500")
        batch.create_check_constraint("ck_class_sessions_cancelled_status", "cancelled_at IS NULL OR status = 'cancelled'")
        batch.create_check_constraint("ck_class_sessions_confirmed_status", "confirmed_at IS NULL OR status = 'completed'")
    op.create_index("uq_class_sessions_makeup_parent", "class_sessions", ["makeup_for_session_id"], unique=True)
    with op.batch_alter_table("english_classes") as batch:
        batch.add_column(sa.Column("completed_by", sa.UUID(), nullable=True))
        batch.add_column(sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True))
        batch.create_foreign_key("fk_classes_completed_by", "users", ["completed_by"], ["id"], ondelete="RESTRICT")


def downgrade() -> None:
    bind = op.get_bind()
    used = bind.execute(sa.text("SELECT 1 FROM class_sessions WHERE makeup_for_session_id IS NOT NULL OR cancelled_at IS NOT NULL OR confirmed_at IS NOT NULL LIMIT 1")).first()
    completed = bind.execute(sa.text("SELECT 1 FROM english_classes WHERE completed_at IS NOT NULL LIMIT 1")).first()
    if used or completed:
        raise RuntimeError("Cannot downgrade: lifecycle history exists")
    with op.batch_alter_table("english_classes") as batch:
        batch.drop_constraint("fk_classes_completed_by", type_="foreignkey")
        batch.drop_column("completed_at")
        batch.drop_column("completed_by")
    op.drop_index("uq_class_sessions_makeup_parent", table_name="class_sessions")
    with op.batch_alter_table("class_sessions") as batch:
        for name in (
            "ck_class_sessions_no_self_makeup", "ck_class_sessions_cancellation_reason",
            "ck_class_sessions_cancel_exception_reason", "ck_class_sessions_confirm_exception_reason",
            "ck_class_sessions_cancelled_status", "ck_class_sessions_confirmed_status",
        ):
            batch.drop_constraint(name, type_="check")
        for name in ("fk_sessions_makeup_for", "fk_sessions_cancelled_by", "fk_sessions_confirmed_by"):
            batch.drop_constraint(name, type_="foreignkey")
        for name in (
            "makeup_for_session_id", "cancellation_reason", "cancellation_exception_reason",
            "cancelled_by", "cancelled_at", "confirmation_exception_reason", "confirmed_by", "confirmed_at",
        ):
            batch.drop_column(name)
