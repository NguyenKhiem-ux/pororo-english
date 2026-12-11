"""Add one historical course reservation record per reservation cycle.

Revision ID: e85b0d4f631a
Revises: d74a9c3e520f
"""
from alembic import op
import sqlalchemy as sa

revision = "e85b0d4f631a"
down_revision = "d74a9c3e520f"
branch_labels = None
depends_on = None

OLD_ACTIONS = "'submit','propose','confirm_proposal','reject_proposal','approve','reject','assign','adjust_preferences','cancel','class_cancelled','course_deactivated'"
NEW_ACTIONS = "'reservation_requested','reservation_approved','reservation_rejected','reservation_resumed','reservation_closed'"


def upgrade():
    op.create_table("course_reservations",
        sa.Column("id", sa.UUID(), primary_key=True),
        *(sa.Column(name, sa.UUID(), sa.ForeignKey(target + ".id", ondelete="RESTRICT"), nullable=nullable) for name, target, nullable in (
            ("student_id", "users", False), ("course_id", "courses", False), ("request_id", "registration_requests", False),
            ("original_enrollment_id", "enrollments", False), ("original_class_id", "english_classes", False),
            ("new_enrollment_id", "enrollments", True), ("reviewed_by", "users", True), ("resumed_by", "users", True), ("closed_by", "users", True),
        )),
        sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("completed_sessions_at_request", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        *(sa.Column(name, sa.DateTime(timezone=True), nullable=True) for name in ("reviewed_at", "resumed_at", "closed_at")),
        *(sa.Column(name, sa.Text(), nullable=True) for name in ("review_note", "closure_reason")),
        sa.Column("refund_required", sa.Boolean(), nullable=True), sa.Column("refund_completed", sa.Boolean(), nullable=True),
        sa.CheckConstraint("status IN ('pending','active','rejected','resumed','closed')", name="ck_reservations_status"),
        sa.CheckConstraint("length(trim(reason)) BETWEEN 1 AND 500 AND completed_sessions_at_request >= 0", name="ck_reservations_request"),
        sa.CheckConstraint("(status='pending' AND reviewed_by IS NULL AND reviewed_at IS NULL AND review_note IS NULL) OR "
                           "(status<>'pending' AND reviewed_by IS NOT NULL AND reviewed_at IS NOT NULL AND "
                           "(status<>'rejected' OR (review_note IS NOT NULL AND length(trim(review_note))>0)))", name="ck_reservations_review"),
        sa.CheckConstraint("(status='resumed' AND new_enrollment_id IS NOT NULL AND resumed_by IS NOT NULL AND resumed_at IS NOT NULL) OR "
                           "(status<>'resumed' AND new_enrollment_id IS NULL AND resumed_by IS NULL AND resumed_at IS NULL)", name="ck_reservations_resume"),
        sa.CheckConstraint("(status='closed' AND closed_by IS NOT NULL AND closed_at IS NOT NULL AND closure_reason IS NOT NULL "
                           "AND length(trim(closure_reason))>0 AND refund_required IS NOT NULL AND refund_completed IS NOT NULL "
                           "AND (NOT refund_required OR refund_completed)) OR "
                           "(status<>'closed' AND closed_by IS NULL AND closed_at IS NULL AND closure_reason IS NULL AND refund_required IS NULL AND refund_completed IS NULL)", name="ck_reservations_close"),
    )
    op.create_index("uq_reservations_effective_student", "course_reservations", ["student_id"], unique=True,
                    postgresql_where=sa.text("status IN ('pending','active')"), sqlite_where=sa.text("status IN ('pending','active')"))
    for name, columns in (("ix_reservations_status_created", ["status", "created_at"]),
                          ("ix_reservations_original_enrollment", ["original_enrollment_id"]), ("ix_reservations_request", ["request_id"])):
        op.create_index(name, "course_reservations", columns)
    with op.batch_alter_table("registration_request_history") as batch:
        batch.drop_constraint("ck_registration_history_action", type_="check")
        batch.create_check_constraint("ck_registration_history_action", f"action IN ({OLD_ACTIONS},{NEW_ACTIONS})")


def downgrade():
    connection = op.get_bind()
    if connection.execute(sa.text("SELECT 1 FROM course_reservations LIMIT 1")).first() or connection.execute(sa.text(
        f"SELECT 1 FROM registration_request_history WHERE action IN ({NEW_ACTIONS}) LIMIT 1"
    )).first():
        raise RuntimeError("Cannot downgrade while reservation history exists; preserve these records.")
    with op.batch_alter_table("registration_request_history") as batch:
        batch.drop_constraint("ck_registration_history_action", type_="check")
        batch.create_check_constraint("ck_registration_history_action", f"action IN ({OLD_ACTIONS})")
    op.drop_table("course_reservations")
