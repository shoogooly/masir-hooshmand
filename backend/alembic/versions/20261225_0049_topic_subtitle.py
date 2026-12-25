"""Optional subtitle for a book topic."""
from alembic import op
import sqlalchemy as sa

revision = "20261225_0049"
down_revision = "20261225_0048"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("book_topics", sa.Column("subtitle", sa.String(80), nullable=True))


def downgrade():
    op.drop_column("book_topics", "subtitle")
