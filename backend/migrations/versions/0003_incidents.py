"""Add incidents with an active deduplication key."""

import sqlalchemy as sa
from alembic import op

revision = "0003_incidents"
down_revision = "0002_drift_runs"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "incidents",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("dataset_id", sa.Uuid(), nullable=False),
        sa.Column("contract_id", sa.Uuid(), nullable=False),
        sa.Column("first_quality_run_id", sa.Uuid(), nullable=False),
        sa.Column("latest_quality_run_id", sa.Uuid(), nullable=False),
        sa.Column("check_name", sa.String(length=100), nullable=False),
        sa.Column("title", sa.String(length=250), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("severity", sa.String(length=20), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("occurrence_count", sa.Integer(), nullable=False),
        sa.Column("active_dedup_key", sa.String(length=300), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(["contract_id"], ["contracts.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["dataset_id"], ["datasets.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["first_quality_run_id"], ["quality_runs.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["latest_quality_run_id"], ["quality_runs.id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("active_dedup_key", name="uq_incidents_active_dedup_key"),
    )
    op.create_index("ix_incidents_dataset_id", "incidents", ["dataset_id"])
    op.create_index("ix_incidents_contract_id", "incidents", ["contract_id"])


def downgrade() -> None:
    op.drop_index("ix_incidents_contract_id", table_name="incidents")
    op.drop_index("ix_incidents_dataset_id", table_name="incidents")
    op.drop_table("incidents")
