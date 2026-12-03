"""create activity_logs table

Revision ID: 0009_activity_logs
Revises: 0008_dossier_cache
Create Date: 2026-12-03 18:00:00.000000

"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision = "0009_activity_logs"
down_revision = "0008_dossier_cache"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "activity_logs",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column("action", sa.String(40), nullable=False),
        sa.Column("entity_type", sa.String(40), nullable=False),
        sa.Column("entity_id", sa.String(64), nullable=True),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("request_id", sa.String(64), nullable=True),
        sa.Column("meta", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )
    op.create_index(
        "idx_activity_logs_created_at_desc",
        "activity_logs",
        [sa.text("created_at DESC")],
        unique=False,
    )
    op.create_index(
        "idx_activity_logs_entity_type",
        "activity_logs",
        ["entity_type"],
        unique=False,
    )
    op.create_index(
        "idx_activity_logs_action",
        "activity_logs",
        ["action"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("idx_activity_logs_action", table_name="activity_logs")
    op.drop_index("idx_activity_logs_entity_type", table_name="activity_logs")
    op.drop_index("idx_activity_logs_created_at_desc", table_name="activity_logs")
    op.drop_table("activity_logs")
