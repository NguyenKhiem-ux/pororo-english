"""Add nullable course configuration; leave legacy rows unchanged."""
from alembic import op
import sqlalchemy as sa

revision = "e62a9c47d105"
down_revision = "c741e8d923af"
branch_labels = None
depends_on = None

CAPACITY = (
    "(default_min_students IS NULL AND default_max_students IS NULL) OR "
    "(default_min_students IS NOT NULL AND default_max_students IS NOT NULL "
    "AND default_min_students > 0 AND default_max_students >= default_min_students)"
)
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
    sqlite = op.get_bind().dialect.name == "sqlite"
    code_check = "code IS NULL OR (length(code) BETWEEN 1 AND 50 AND code = upper(code) AND code NOT LIKE '% %')"
    op.add_column("courses", sa.Column("code", sa.String(50), *(
        [sa.CheckConstraint(code_check, name="ck_courses_code")] if sqlite else []
    ), nullable=True))
    op.add_column("courses", sa.Column("default_min_students", sa.Integer(), nullable=True))
    op.add_column("courses", sa.Column("default_max_students", sa.Integer(), *(
        [sa.CheckConstraint(CAPACITY, name="ck_courses_default_capacity")] if sqlite else []
    ), nullable=True))
    op.add_column("courses", sa.Column("schedule_options", sa.JSON(none_as_null=True), nullable=True))
    op.create_index("uq_courses_code", "courses", ["code"], unique=True)
    if not sqlite:
        op.create_check_constraint("ck_courses_code", "courses", "code IS NULL OR code ~ '^[A-Z0-9_-]{1,50}$'")
        op.create_check_constraint("ck_courses_default_capacity", "courses", CAPACITY)
        op.create_check_constraint("ck_courses_schedule_options", "courses", SCHEDULE)


def downgrade() -> None:
    if op.get_bind().execute(sa.text(
        "SELECT 1 FROM courses WHERE code IS NOT NULL OR default_min_students IS NOT NULL "
        "OR default_max_students IS NOT NULL OR schedule_options IS NOT NULL LIMIT 1"
    )).first():
        raise RuntimeError("Cannot downgrade: course configuration exists")
    if op.get_bind().dialect.name != "sqlite":
        for name in ("ck_courses_schedule_options", "ck_courses_default_capacity", "ck_courses_code"):
            op.drop_constraint(name, "courses", type_="check")
    op.drop_index("uq_courses_code", table_name="courses")
    for name in ("schedule_options", "default_max_students", "default_min_students", "code"):
        op.drop_column("courses", name)
