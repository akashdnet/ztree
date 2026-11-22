"""create suggestion_dismissals table, indexes, and sync trigger

Revision ID: 0007_create_suggestion_dismissals
Revises: 0006_create_notes_and_feed
Create Date: 2026-11-22 22:00:00.000000

"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision = "0007_suggestion_dismissals"
down_revision = "0006_create_notes_and_feed"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "suggestion_dismissals",
        # SyncMixin columns (§3.2)
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "sync_seq",
            sa.BigInteger(),
            nullable=False,
            server_default=sa.text("nextval('sync_seq_global')"),
        ),
        # Dismissal fields
        sa.Column("kind", sa.String(50), nullable=False),
        sa.Column("key", sa.String(255), nullable=False),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )

    # Sync trigger
    op.execute(
        """
        CREATE TRIGGER trg_suggestion_dismissals_sync
        BEFORE INSERT OR UPDATE ON suggestion_dismissals
        FOR EACH ROW EXECUTE FUNCTION set_sync_seq();
        """
    )

    # Indexes
    op.create_index(
        "idx_suggestion_dismissals_key_unique",
        "suggestion_dismissals",
        ["key"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_index(
        "idx_suggestion_dismissals_kind",
        "suggestion_dismissals",
        ["kind"],
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS trg_suggestion_dismissals_sync ON suggestion_dismissals;")
    op.drop_table("suggestion_dismissals")
