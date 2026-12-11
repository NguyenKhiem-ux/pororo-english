"""Remove course schedule offerings without discarding saved selections."""
from alembic import op
import sqlalchemy as sa

revision = "f3a8b6d204ce"
down_revision = "e62a9c47d105"
branch_labels = None
depends_on = None

# Frozen definition of the previous schema, used only when downgrading.
SCHEDULE = (
    "schedule_options IS NULL OR (jsonb_typeof(schedule_options::jsonb) = 'array' "
    "AND jsonb_array_length(schedule_options::jsonb) <= 4 "
    "AND schedule_options::jsonb <@ '[{\"study_pattern\":\"246\",\"shift_code\":\"evening_1\"},"
    "{\"study_pattern\":\"246\",\"shift_code\":\"evening_2\"},"
    "{\"study_pattern\":\"357\",\"shift_code\":\"evening_1\"},"
    "{\"study_pattern\":\"357\",\"shift_code\":\"evening_2\"}]'::jsonb "
    "AND jsonb_array_length(schedule_options::jsonb) = "
    "(schedule_options::jsonb @> '[{\"study_pattern\":\"246\",\"shift_code\":\"evening_1\"}]')::int + "
    "(schedule_options::jsonb @> '[{\"study_pattern\":\"246\",\"shift_code\":\"evening_2\"}]')::int + "
    "(schedule_options::jsonb @> '[{\"study_pattern\":\"357\",\"shift_code\":\"evening_1\"}]')::int + "
    "(schedule_options::jsonb @> '[{\"study_pattern\":\"357\",\"shift_code\":\"evening_2\"}]')::int)"
)


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        # Prevent a concurrent old client from adding selections after this check.
        bind.execute(sa.text("LOCK TABLE courses IN ACCESS EXCLUSIVE MODE"))
    if bind.execute(sa.text(
        "SELECT 1 FROM courses WHERE schedule_options IS NOT NULL "
        "AND json_array_length(schedule_options) > 0 LIMIT 1"
    )).first():
        raise RuntimeError("Cannot remove course schedule_options: saved selections exist; report and resolve them first")
    if bind.dialect.name == "postgresql":
        op.drop_constraint("ck_courses_schedule_options", "courses", type_="check")
    op.drop_column("courses", "schedule_options")


def downgrade() -> None:
    op.add_column("courses", sa.Column("schedule_options", sa.JSON(none_as_null=True), nullable=True))
    if op.get_bind().dialect.name == "postgresql":
        op.create_check_constraint("ck_courses_schedule_options", "courses", SCHEDULE)
