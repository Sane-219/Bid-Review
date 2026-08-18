"""0004: review_reports（US5 报告导出）。"""
import sqlalchemy as sa
from alembic import op

revision = "0004_reports"
down_revision = "0003_matching"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "review_reports",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("project_id", sa.String(36), sa.ForeignKey("review_projects.id"), nullable=False),
        sa.Column("format", sa.String(10), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="queued"),
        sa.Column("file_path", sa.String(500), nullable=True),
        sa.Column("content_hash", sa.String(64), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
        sa.CheckConstraint("format IN ('docx','pdf','xlsx')", name="ck_report_format"),
    )
    op.create_index("ix_reports_project", "review_reports", ["project_id"])


def downgrade() -> None:
    op.drop_index("ix_reports_project", table_name="review_reports")
    op.drop_table("review_reports")
