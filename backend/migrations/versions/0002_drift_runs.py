"""Persist drift comparisons between dataset versions."""

import sqlalchemy as sa
from alembic import op

revision = "0002_drift_runs"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "drift_runs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("reference_version_id", sa.Uuid(), nullable=False),
        sa.Column("current_version_id", sa.Uuid(), nullable=False),
        sa.Column("drift_detected", sa.Boolean(), nullable=False),
        sa.Column("details", sa.JSON(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(
            ["current_version_id"], ["dataset_versions.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["reference_version_id"], ["dataset_versions.id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_drift_runs_current_version_id", "drift_runs", ["current_version_id"])
    op.create_index("ix_drift_runs_reference_version_id", "drift_runs", ["reference_version_id"])


def downgrade() -> None:
    op.drop_index("ix_drift_runs_reference_version_id", table_name="drift_runs")
    op.drop_index("ix_drift_runs_current_version_id", table_name="drift_runs")
    op.drop_table("drift_runs")
