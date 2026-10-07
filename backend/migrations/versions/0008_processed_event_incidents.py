"""Remember which incidents were generated for notification retries."""

import sqlalchemy as sa
from alembic import op

revision = "0008_processed_event_incidents"
down_revision = "0007_processed_events"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("processed_events", sa.Column("incident_ids", sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column("processed_events", "incident_ids")
