"""Book chapters and per-topic quantities in a study interval."""
from alembic import op
import sqlalchemy as sa

revision = "20261224_0047"
down_revision = "20261221_0046"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("books", sa.Column("grade", sa.String(40), nullable=False, server_default=""))
    op.add_column("book_topics", sa.Column("chapter", sa.String(80), nullable=False, server_default=""))
    op.add_column("activities", sa.Column("book_allocations_json", sa.Text(), nullable=False, server_default="[]"))


def downgrade():
    op.drop_column("books", "grade")
    op.drop_column("activities", "book_allocations_json")
    op.drop_column("book_topics", "chapter")
