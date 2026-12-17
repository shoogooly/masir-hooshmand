"""Shared student school exam schedule."""
from alembic import op
import sqlalchemy as sa

revision = "20261217_0045"
down_revision = "20261207_0044"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("school_exams",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("student_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("exam_date", sa.String(10), nullable=False),
        sa.Column("subject", sa.String(100), nullable=False))
    op.create_index("ix_school_exams_student_id", "school_exams", ["student_id"])


def downgrade():
    op.drop_table("school_exams")
