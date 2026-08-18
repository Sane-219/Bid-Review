"""0002: extracted_clauses（US2 条款提取）。"""
import sqlalchemy as sa
from alembic import op

revision = "0002_clauses"
down_revision = "0001_init"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "extracted_clauses",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "project_id",
            sa.String(36),
            sa.ForeignKey("review_projects.id"),
            nullable=False,
        ),
        sa.Column("document_id", sa.String(36), sa.ForeignKey("documents.id"), nullable=False),
        sa.Column("category", sa.String(20), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("excerpt", sa.Text(), nullable=False),
        sa.Column("page_no", sa.Integer(), nullable=False),
        sa.Column("source", sa.String(10), nullable=False, server_default="rules"),
        sa.Column("confidence", sa.Float(), nullable=False, server_default="1.0"),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
        sa.CheckConstraint(
            "category IN ('qualification','scoring','disqualification','timeline')",
            name="ck_clause_category",
        ),
        sa.CheckConstraint("source IN ('llm','rules')", name="ck_clause_source"),
    )
    op.create_index("ix_clauses_project_category", "extracted_clauses", ["project_id", "category"])
    op.create_index("ix_clauses_document", "extracted_clauses", ["document_id"])


def downgrade() -> None:
    op.drop_index("ix_clauses_document", table_name="extracted_clauses")
    op.drop_index("ix_clauses_project_category", table_name="extracted_clauses")
    op.drop_table("extracted_clauses")
