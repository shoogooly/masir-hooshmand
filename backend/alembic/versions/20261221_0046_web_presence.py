"""Keep one latest web heartbeat per account."""
from alembic import op
import sqlalchemy as sa

revision = "20261221_0046"
down_revision = "20261217_0045"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("web_presence",
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("seen_at", sa.DateTime(timezone=True), nullable=False))
    op.create_index("ix_web_presence_seen_at", "web_presence", ["seen_at"])


def downgrade():
    op.drop_table("web_presence")
