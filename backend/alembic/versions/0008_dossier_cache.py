"""create dossier_cache table (§12.5)

Revision ID: 0008_dossier_cache
Revises: 0007_suggestion_dismissals
Create Date: 2026-11-23 00:00:00.000000

"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision = "0008_dossier_cache"
down_revision = "0007_suggestion_dismissals"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "dossier_cache",
        sa.Column(
            "person_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("persons.id", ondelete="CASCADE"),
            primary_key=True,
            nullable=False,
        ),
        sa.Column("input_hash", sa.String(64), nullable=False),
        sa.Column("algo_version", sa.Integer(), nullable=False),
        sa.Column("dossier_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "generated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index(
        "ix_dossier_cache_input_hash",
        "dossier_cache",
        ["input_hash"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_dossier_cache_input_hash", table_name="dossier_cache")
    op.drop_table("dossier_cache")
