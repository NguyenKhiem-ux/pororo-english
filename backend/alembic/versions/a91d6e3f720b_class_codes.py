"""Reserve class code sequences and preserve existing class names."""
from alembic import op
import sqlalchemy as sa

revision = "a91d6e3f720b"
down_revision = "f3a8b6d204ce"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        bind.execute(sa.text("LOCK TABLE english_classes IN ACCESS EXCLUSIVE MODE"))
    if bind.execute(sa.text("SELECT 1 FROM english_classes GROUP BY name HAVING count(*) > 1 LIMIT 1")).first():
        raise RuntimeError("Cannot add unique class codes: duplicate legacy names exist; report without renaming them")
    op.create_index("uq_classes_name", "english_classes", ["name"], unique=True)
    op.create_table(
        "class_code_counters",
        sa.Column("course_id", sa.UUID(), sa.ForeignKey("courses.id", ondelete="RESTRICT"), primary_key=True),
        sa.Column("study_pattern", sa.String(3), primary_key=True),
        sa.Column("shift_code", sa.String(20), primary_key=True),
        sa.Column("creation_month", sa.Date(), primary_key=True),
        sa.Column("last_value", sa.BigInteger(), nullable=False),
        sa.CheckConstraint("last_value > 0", name="ck_class_code_counter_positive"),
        sa.CheckConstraint("study_pattern IN ('246', '357')", name="ck_class_code_counter_pattern"),
        sa.CheckConstraint("shift_code IN ('evening_1', 'evening_2')", name="ck_class_code_counter_shift"),
    )


def downgrade() -> None:
    if op.get_bind().execute(sa.text("SELECT 1 FROM class_code_counters LIMIT 1")).first():
        raise RuntimeError("Cannot downgrade: reserved class code sequences exist")
    op.drop_table("class_code_counters")
    op.drop_index("uq_classes_name", table_name="english_classes")
