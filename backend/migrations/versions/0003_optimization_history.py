"""Store optimization runs, generated plans, and their evaluations."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB


revision = "0003_optimization_history"
down_revision = "0002_project_requirements"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "generation_runs",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("project_id", sa.Uuid(), sa.ForeignKey("projects.id"), nullable=False),
        sa.Column("project_version", sa.Integer(), nullable=False),
        sa.Column("request_key", sa.String(64), nullable=False),
        sa.Column("requirements", JSONB(), nullable=False),
        sa.Column("summary", JSONB(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("project_id", "project_version", "request_key", name="uq_generation_request"),
    )
    op.create_index("ix_generation_runs_project_id", "generation_runs", ["project_id"])
    op.create_table(
        "architectural_alternatives",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("run_id", sa.Uuid(), sa.ForeignKey("generation_runs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("fingerprint", sa.String(64), nullable=False),
        sa.Column("geometry", JSONB(), nullable=False),
        sa.Column("objectives", JSONB(), nullable=False),
        sa.UniqueConstraint("run_id", "fingerprint", name="uq_alternative_run_fingerprint"),
        sa.UniqueConstraint("run_id", "position", name="uq_alternative_run_position"),
    )
    op.create_index("ix_architectural_alternatives_run_id", "architectural_alternatives", ["run_id"])
    op.create_table(
        "evaluations",
        sa.Column(
            "alternative_id", sa.Uuid(),
            sa.ForeignKey("architectural_alternatives.id", ondelete="CASCADE"), primary_key=True,
        ),
        sa.Column("data", JSONB(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("evaluations")
    op.drop_table("architectural_alternatives")
    op.drop_table("generation_runs")
