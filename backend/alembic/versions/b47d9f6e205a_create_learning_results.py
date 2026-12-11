"""Create class-level student learning results.

Revision ID: b47d9f6e205a
Revises: a36c8e9d104f
"""
from alembic import op
import sqlalchemy as sa


revision = "b47d9f6e205a"
down_revision = "a36c8e9d104f"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "learning_results",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("class_id", sa.UUID(), nullable=False),
        sa.Column("student_id", sa.UUID(), nullable=False),
        sa.Column("midterm_score", sa.Numeric(), nullable=True),
        sa.Column("final_score", sa.Numeric(), nullable=True),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("updated_by", sa.UUID(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("midterm_score IS NULL OR (midterm_score >= 0 AND midterm_score <= 10)", name="ck_learning_results_midterm"),
        sa.CheckConstraint("final_score IS NULL OR (final_score >= 0 AND final_score <= 10)", name="ck_learning_results_final"),
        sa.CheckConstraint("comment IS NULL OR length(comment) <= 1000", name="ck_learning_results_comment_length"),
        sa.ForeignKeyConstraint(["class_id"], ["english_classes.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["student_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["updated_by"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("class_id", "student_id", name="uq_learning_results_class_student"),
    )
    op.create_index("ix_learning_results_student", "learning_results", ["student_id"])
    op.create_index("ix_learning_results_updated_at", "learning_results", ["updated_at"])


def downgrade() -> None:
    op.drop_table("learning_results")
