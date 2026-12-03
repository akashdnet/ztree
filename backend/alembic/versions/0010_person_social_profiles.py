"""add social_profiles jsonb column to persons

Revision ID: 0010_person_social_profiles
Revises: 0009_activity_logs
Create Date: 2026-12-03 18:28:00.000000

"""

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision = "0010_person_social_profiles"
down_revision = "0009_activity_logs"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        sa.text(
            "ALTER TABLE persons ADD COLUMN IF NOT EXISTS social_profiles JSONB NOT NULL DEFAULT '[]'::jsonb;"
        )
    )


def downgrade() -> None:
    op.execute(sa.text("ALTER TABLE persons DROP COLUMN IF EXISTS social_profiles;"))
