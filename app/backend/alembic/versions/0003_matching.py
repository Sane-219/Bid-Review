"""0003: 资质库 / 清单 / 结论（US3）。"""
import sqlalchemy as sa
from alembic import op

revision = "0003_matching"
down_revision = "0002_clauses"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "qualification_items",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("project_id", sa.String(36), sa.ForeignKey("review_projects.id"), nullable=False),
        sa.Column("document_id", sa.String(36), sa.ForeignKey("documents.id"), nullable=False),
        sa.Column("name", sa.String(300), nullable=False),
        sa.Column("issuer", sa.String(200), nullable=True),
        sa.Column("valid_from", sa.Date(), nullable=True),
        sa.Column("valid_until", sa.Date(), nullable=True),
        sa.Column("evidence_excerpt", sa.Text(), nullable=False),
        sa.Column("evidence_page", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
    )
    op.create_index("ix_qual_project", "qualification_items", ["project_id"])

    op.create_table(
        "review_checklists",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("project_id", sa.String(36), sa.ForeignKey("review_projects.id"), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("degraded", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column("degraded_note", sa.Text(), nullable=True),
        sa.Column("generated_at", sa.DateTime(), server_default=sa.func.now()),
    )
    op.create_index("ix_checklist_project_version", "review_checklists", ["project_id", "version"])

    op.create_table(
        "match_conclusions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("checklist_id", sa.String(36), sa.ForeignKey("review_checklists.id"), nullable=False),
        sa.Column("project_id", sa.String(36), sa.ForeignKey("review_projects.id"), nullable=False),
        sa.Column("clause_id", sa.String(36), sa.ForeignKey("extracted_clauses.id"), nullable=False),
        sa.Column("qualification_id", sa.String(36), sa.ForeignKey("qualification_items.id"), nullable=True),
        sa.Column("result", sa.String(20), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("requirement_excerpt", sa.Text(), nullable=False),
        sa.Column("evidence_excerpt", sa.Text(), nullable=True),
        sa.Column("needs_human_review", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column("human_override", sa.String(20), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
        sa.CheckConstraint(
            "result IN ('satisfied','missing','at_risk')", name="ck_conclusion_result"
        ),
    )
    op.create_index("ix_conclusion_project", "match_conclusions", ["project_id"])


def downgrade() -> None:
    op.drop_index("ix_conclusion_project", table_name="match_conclusions")
    op.drop_table("match_conclusions")
    op.drop_index("ix_checklist_project_version", table_name="review_checklists")
    op.drop_table("review_checklists")
    op.drop_index("ix_qual_project", table_name="qualification_items")
    op.drop_table("qualification_items")
