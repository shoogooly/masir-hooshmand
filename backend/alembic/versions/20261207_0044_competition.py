"""Student competition identities and study intervals."""
from alembic import op
import sqlalchemy as sa
revision = "20261207_0044"
down_revision = "20261125_0043"
branch_labels = None
depends_on = None

def upgrade():
    op.create_table("competition_members",
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("username", sa.String(32), nullable=False, unique=True),
        sa.Column("running_since", sa.DateTime(timezone=True), nullable=True))
    op.create_table("competition_intervals",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=False))
    op.create_index("ix_competition_intervals_user_id", "competition_intervals", ["user_id"])
    op.create_index("ix_competition_intervals_ended_at", "competition_intervals", ["ended_at"])

def downgrade():
    op.drop_table("competition_intervals")
    op.drop_table("competition_members")
