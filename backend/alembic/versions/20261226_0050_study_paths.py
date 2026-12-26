"""One rolling learning path per student and academic year."""
from alembic import op
import sqlalchemy as sa

revision = "20261226_0050"
down_revision = "20261225_0049"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("student_study_paths",
        sa.Column("student_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("year", sa.Integer(), primary_key=True),
        sa.Column("as_of", sa.Date(), nullable=False),
        sa.Column("data_json", sa.Text(), nullable=False))


def downgrade():
    op.drop_table("student_study_paths")
