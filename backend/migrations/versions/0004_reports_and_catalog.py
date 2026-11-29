"""Add archived reports and versioned architectural constraints."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB


revision = "0004_reports_and_catalog"
down_revision = "0003_optimization_history"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("generation_runs", sa.Column("project_name", sa.String(120), nullable=True))
    op.create_table(
        "reports",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "alternative_id", sa.Uuid(),
            sa.ForeignKey("architectural_alternatives.id", ondelete="CASCADE"), nullable=False,
        ),
        sa.Column("template_version", sa.String(20), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("pdf", sa.LargeBinary(), nullable=False),
        sa.Column("checksum", sa.String(64), nullable=False),
        sa.Column("size", sa.Integer(), nullable=False),
        sa.UniqueConstraint("alternative_id", "template_version", name="uq_report_template"),
    )
    op.create_index("ix_reports_alternative_id", "reports", ["alternative_id"])
    op.create_table(
        "architectural_constraints",
        sa.Column("rule_id", sa.String(80), primary_key=True),
        sa.Column("version", sa.Integer(), primary_key=True),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("data", JSONB(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_table(
        "constraint_check_results",
        sa.Column(
            "alternative_id", sa.Uuid(),
            sa.ForeignKey("architectural_alternatives.id", ondelete="CASCADE"), primary_key=True,
        ),
        sa.Column("rule_id", sa.String(80), primary_key=True),
        sa.Column("rule_version", sa.Integer(), primary_key=True),
        sa.Column("result", JSONB(), nullable=False),
        sa.ForeignKeyConstraint(
            ["rule_id", "rule_version"],
            ["architectural_constraints.rule_id", "architectural_constraints.version"],
        ),
    )


def downgrade() -> None:
    op.drop_table("constraint_check_results")
    op.drop_table("architectural_constraints")
    op.drop_table("reports")
    op.drop_column("generation_runs", "project_name")
