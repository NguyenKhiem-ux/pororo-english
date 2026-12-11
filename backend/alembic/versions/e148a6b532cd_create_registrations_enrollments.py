"""Create registration workflow, history and enrollments.

Revision ID: e148a6b532cd
Revises: d037f5a421bc
"""
from alembic import op
import sqlalchemy as sa

revision = "e148a6b532cd"
down_revision = "d037f5a421bc"
branch_labels = None
depends_on = None


def upgrade() -> None:
    statuses = "'pending', 'awaiting_student_confirmation', 'student_confirmed', 'approved', 'rejected'"
    op.create_table(
        "registration_requests",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("student_id", sa.UUID(), nullable=False),
        sa.Column("requested_class_id", sa.UUID(), nullable=False),
        sa.Column("proposed_class_id", sa.UUID(), nullable=True),
        sa.Column("status", sa.String(40), server_default=sa.text("'pending'"), nullable=False),
        sa.Column("reviewed_by", sa.UUID(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint(f"status IN ({statuses})", name="ck_registration_requests_status"),
        sa.CheckConstraint("status NOT IN ('awaiting_student_confirmation', 'student_confirmed') OR proposed_class_id IS NOT NULL", name="ck_registration_requests_proposal"),
        sa.CheckConstraint("(reviewed_by IS NULL AND reviewed_at IS NULL) OR (reviewed_by IS NOT NULL AND reviewed_at IS NOT NULL)", name="ck_registration_requests_reviewer"),
        sa.ForeignKeyConstraint(["student_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["requested_class_id"], ["english_classes.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["proposed_class_id"], ["english_classes.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["reviewed_by"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_registration_requests_student", "registration_requests", ["student_id"])
    op.create_index("ix_registration_requests_status_created", "registration_requests", ["status", "created_at"])
    op.create_index("uq_registration_requests_open_student", "registration_requests", ["student_id"], unique=True,
                    postgresql_where=sa.text("status IN ('pending', 'awaiting_student_confirmation', 'student_confirmed')"),
                    sqlite_where=sa.text("status IN ('pending', 'awaiting_student_confirmation', 'student_confirmed')"))
    op.create_table(
        "registration_request_history",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("request_id", sa.UUID(), nullable=False),
        sa.Column("actor_id", sa.UUID(), nullable=False),
        sa.Column("action", sa.String(40), nullable=False),
        sa.Column("from_status", sa.String(40), nullable=True),
        sa.Column("to_status", sa.String(40), nullable=False),
        sa.Column("related_class_id", sa.UUID(), nullable=True),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("action IN ('submit', 'propose', 'confirm_proposal', 'reject_proposal', 'approve', 'reject')", name="ck_registration_history_action"),
        sa.CheckConstraint(f"to_status IN ({statuses})", name="ck_registration_history_to_status"),
        sa.CheckConstraint("note IS NULL OR length(note) <= 500", name="ck_registration_history_note"),
        sa.ForeignKeyConstraint(["request_id"], ["registration_requests.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["actor_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["related_class_id"], ["english_classes.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_registration_history_request", "registration_request_history", ["request_id", "created_at"])
    op.create_table(
        "enrollments",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("request_id", sa.UUID(), nullable=False),
        sa.Column("student_id", sa.UUID(), nullable=False),
        sa.Column("class_id", sa.UUID(), nullable=False),
        sa.Column("status", sa.String(20), server_default=sa.text("'active'"), nullable=False),
        sa.Column("cancelled_by", sa.UUID(), nullable=True),
        sa.Column("enrolled_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("(status = 'active' AND cancelled_at IS NULL AND cancelled_by IS NULL) OR (status = 'cancelled' AND cancelled_at IS NOT NULL AND cancelled_by IS NOT NULL)", name="ck_enrollments_status"),
        sa.ForeignKeyConstraint(["request_id"], ["registration_requests.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["student_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["class_id"], ["english_classes.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["cancelled_by"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("request_id"),
    )
    op.create_index("ix_enrollments_class", "enrollments", ["class_id"])
    op.create_index("ix_enrollments_student", "enrollments", ["student_id"])
    op.create_index("uq_enrollments_active_student_class", "enrollments", ["student_id", "class_id"], unique=True,
                    postgresql_where=sa.text("status = 'active'"), sqlite_where=sa.text("status = 'active'"))


def downgrade() -> None:
    op.drop_table("enrollments")
    op.drop_table("registration_request_history")
    op.drop_table("registration_requests")
