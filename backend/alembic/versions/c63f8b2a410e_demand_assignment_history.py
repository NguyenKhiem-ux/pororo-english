"""Track preference changes and distinguish cancelled course demands.

Revision ID: c63f8b2a410e
Revises: b52e7a9c301d
"""
from alembic import op
import sqlalchemy as sa

revision = "c63f8b2a410e"
down_revision = "b52e7a9c301d"
branch_labels = None
depends_on = None

OLD_STATUSES = "'pending', 'awaiting_student_confirmation', 'student_confirmed', 'approved', 'rejected'"
OLD_ACTIONS = "'submit', 'propose', 'confirm_proposal', 'reject_proposal', 'approve', 'reject'"
FIELDS = ("old_study_pattern", "new_study_pattern", "old_shift_code", "new_shift_code")
PREFERENCE_CHECK = (
    "(action = 'adjust_preferences' AND old_study_pattern IS NOT NULL AND new_study_pattern IS NOT NULL "
    "AND old_shift_code IS NOT NULL AND new_shift_code IS NOT NULL "
    "AND old_study_pattern IN ('246', '357') AND new_study_pattern IN ('246', '357') "
    "AND old_shift_code IN ('evening_1', 'evening_2') AND new_shift_code IN ('evening_1', 'evening_2')) OR "
    "(action <> 'adjust_preferences' AND old_study_pattern IS NULL AND new_study_pattern IS NULL "
    "AND old_shift_code IS NULL AND new_shift_code IS NULL)"
)


def upgrade():
    with op.batch_alter_table("registration_requests") as batch:
        batch.drop_constraint("ck_registration_requests_status", type_="check")
        batch.create_check_constraint("ck_registration_requests_status", f"status IN ({OLD_STATUSES}, 'cancelled')")
    with op.batch_alter_table("registration_request_history") as batch:
        for name in FIELDS:
            batch.add_column(sa.Column(name, sa.String(20), nullable=True))
        batch.drop_constraint("ck_registration_history_action", type_="check")
        batch.drop_constraint("ck_registration_history_to_status", type_="check")
        batch.create_check_constraint("ck_registration_history_action", f"action IN ({OLD_ACTIONS}, 'assign', 'adjust_preferences', 'cancel')")
        batch.create_check_constraint("ck_registration_history_to_status", f"to_status IN ({OLD_STATUSES}, 'cancelled')")
        batch.create_check_constraint("ck_registration_history_preferences", PREFERENCE_CHECK)


def downgrade():
    connection = op.get_bind()
    if connection.execute(sa.text("SELECT 1 FROM registration_requests WHERE status='cancelled' LIMIT 1")).first() or connection.execute(sa.text(
        "SELECT 1 FROM registration_request_history WHERE action IN ('assign', 'adjust_preferences', 'cancel') "
        "OR to_status='cancelled' OR old_study_pattern IS NOT NULL OR new_study_pattern IS NOT NULL "
        "OR old_shift_code IS NOT NULL OR new_shift_code IS NOT NULL LIMIT 1"
    )).first():
        raise RuntimeError("Cannot downgrade while Phase 4 history or cancelled demands exist; preserve these records.")
    with op.batch_alter_table("registration_request_history") as batch:
        batch.drop_constraint("ck_registration_history_preferences", type_="check")
        batch.drop_constraint("ck_registration_history_action", type_="check")
        batch.drop_constraint("ck_registration_history_to_status", type_="check")
        batch.create_check_constraint("ck_registration_history_action", f"action IN ({OLD_ACTIONS})")
        batch.create_check_constraint("ck_registration_history_to_status", f"to_status IN ({OLD_STATUSES})")
        for name in reversed(FIELDS):
            batch.drop_column(name)
    with op.batch_alter_table("registration_requests") as batch:
        batch.drop_constraint("ck_registration_requests_status", type_="check")
        batch.create_check_constraint("ck_registration_requests_status", f"status IN ({OLD_STATUSES})")
