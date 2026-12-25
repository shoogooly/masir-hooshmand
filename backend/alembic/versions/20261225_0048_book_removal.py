"""Retain historical references when removing books and topics."""
from alembic import op
import sqlalchemy as sa

revision = "20261225_0048"
down_revision = "20261224_0047"
branch_labels = None
depends_on = None


def upgrade():
    for table in ("books", "book_topics"):
        op.add_column(table, sa.Column("deleted", sa.Boolean(), nullable=False, server_default=sa.false()))


def downgrade():
    for table in ("book_topics", "books"):
        op.drop_column(table, "deleted")
