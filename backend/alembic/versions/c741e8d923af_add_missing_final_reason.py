"""Record the teacher's explanation for a missing final score."""
from alembic import op
import sqlalchemy as sa

revision = "c741e8d923af"
down_revision = "b8d2f6a91c30"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("learning_results", sa.Column("missing_final_reason", sa.String(1000), nullable=True))


def downgrade() -> None:
    op.drop_column("learning_results", "missing_final_reason")
