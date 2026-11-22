"""baseline sync sequence and triggers

Revision ID: 0001_baseline
Revises:
Create Date: 2026-11-22 12:00:00.000000

"""

from alembic import op

# revision identifiers, used by Alembic.
revision = "0001_baseline"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # 1. Extensions
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm;")

    # 2. Global sync sequence (§5.3)
    op.execute("CREATE SEQUENCE IF NOT EXISTS sync_seq_global START WITH 1;")

    # 3. Trigger function to assign monotonic sync_seq on INSERT or UPDATE
    op.execute(
        """
        CREATE OR REPLACE FUNCTION set_sync_seq() RETURNS trigger AS $$
        BEGIN
            NEW.sync_seq := nextval('sync_seq_global');
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;
        """
    )


def downgrade() -> None:
    op.execute("DROP FUNCTION IF EXISTS set_sync_seq();")
    op.execute("DROP SEQUENCE IF EXISTS sync_seq_global;")
