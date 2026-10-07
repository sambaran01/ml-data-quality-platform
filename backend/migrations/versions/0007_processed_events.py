"""Add durable event idempotency receipts."""

import sqlalchemy as sa
from alembic import op

revision = "0007_processed_events"
down_revision = "0006_dead_letters"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "processed_events",
        sa.Column("idempotency_key", sa.String(length=300), nullable=False),
        sa.Column("outbox_event_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(["outbox_event_id"], ["outbox_events.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("idempotency_key"),
        sa.UniqueConstraint("outbox_event_id", name="uq_processed_events_outbox_event_id"),
    )


def downgrade() -> None:
    op.drop_table("processed_events")
