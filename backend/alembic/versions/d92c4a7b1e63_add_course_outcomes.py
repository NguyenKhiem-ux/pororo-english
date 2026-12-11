"""Add course outcome configuration and completed-class snapshot.

Revision ID: d92c4a7b1e63
Revises: b47d9f6e205a
"""
from alembic import op
import sqlalchemy as sa


revision = "d92c4a7b1e63"
down_revision = "b47d9f6e205a"
branch_labels = None
depends_on = None


def upgrade() -> None:
    course_checks = (
        ("ck_courses_total_sessions", "total_sessions IS NULL OR total_sessions > 0"),
        ("ck_courses_passing_score", "passing_score IS NULL OR (passing_score >= 0 AND passing_score <= 10)"),
    )
    class_check = "passing_score_snapshot IS NULL OR (passing_score_snapshot >= 0 AND passing_score_snapshot <= 10)"
    if op.get_bind().dialect.name == "sqlite":
        with op.batch_alter_table("courses") as batch:
            batch.add_column(sa.Column("total_sessions", sa.Integer(), nullable=True))
            batch.add_column(sa.Column("passing_score", sa.Numeric(4, 2), nullable=True))
            for name, condition in course_checks:
                batch.create_check_constraint(name, condition)
        with op.batch_alter_table("english_classes") as batch:
            batch.add_column(sa.Column("passing_score_snapshot", sa.Numeric(4, 2), nullable=True))
            batch.create_check_constraint("ck_classes_passing_score_snapshot", class_check)
    else:
        op.add_column("courses", sa.Column("total_sessions", sa.Integer(), nullable=True))
        op.add_column("courses", sa.Column("passing_score", sa.Numeric(4, 2), nullable=True))
        for name, condition in course_checks:
            op.create_check_constraint(name, "courses", condition)
        op.add_column("english_classes", sa.Column("passing_score_snapshot", sa.Numeric(4, 2), nullable=True))
        op.create_check_constraint("ck_classes_passing_score_snapshot", "english_classes", class_check)


def downgrade() -> None:
    if op.get_bind().dialect.name == "sqlite":
        with op.batch_alter_table("english_classes") as batch:
            batch.drop_constraint("ck_classes_passing_score_snapshot", type_="check")
            batch.drop_column("passing_score_snapshot")
        with op.batch_alter_table("courses") as batch:
            batch.drop_constraint("ck_courses_passing_score", type_="check")
            batch.drop_constraint("ck_courses_total_sessions", type_="check")
            batch.drop_column("passing_score")
            batch.drop_column("total_sessions")
    else:
        op.drop_constraint("ck_classes_passing_score_snapshot", "english_classes", type_="check")
        op.drop_column("english_classes", "passing_score_snapshot")
        op.drop_constraint("ck_courses_passing_score", "courses", type_="check")
        op.drop_constraint("ck_courses_total_sessions", "courses", type_="check")
        op.drop_column("courses", "passing_score")
        op.drop_column("courses", "total_sessions")
