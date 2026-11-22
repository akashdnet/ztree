"""create users, refresh_tokens, locations, relation_types

Revision ID: 0002_foundation
Revises: 0001_baseline
Create Date: 2026-11-22 13:00:00.000000

"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision = "0002_foundation"
down_revision = "0001_baseline"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # 1. users table (§5.2)
    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("username", sa.String(100), nullable=False, unique=True),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("totp_secret", sa.String(64), nullable=True),
        sa.Column("totp_enabled", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("failed_logins", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index("idx_users_username", "users", ["username"])

    # 2. refresh_tokens table (§5.2)
    op.create_table(
        "refresh_tokens",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("token_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("replaced_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column("user_agent", sa.Text(), nullable=True),
    )
    op.create_index("idx_refresh_tokens_user_id", "refresh_tokens", ["user_id"])
    op.create_index("idx_refresh_tokens_token_hash", "refresh_tokens", ["token_hash"])

    # 3. locations table (§5.1)
    op.create_table(
        "locations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("level", sa.String(20), nullable=False),
        sa.Column(
            "parent_id",
            sa.Integer(),
            sa.ForeignKey("locations.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column("name_bn", sa.String(100), nullable=False),
        sa.Column("name_en", sa.String(100), nullable=False),
        sa.Column("aliases", postgresql.ARRAY(sa.Text()), nullable=False, server_default="{}"),
        sa.Column("search_text", sa.Text(), nullable=False),
        sa.CheckConstraint(
            "level IN ('division', 'district', 'upazila')", name="check_location_level"
        ),
    )
    op.create_index("idx_locations_level", "locations", ["level"])
    op.create_index("idx_locations_parent_id", "locations", ["parent_id"])
    op.execute(
        "CREATE INDEX idx_locations_search_text_trgm ON locations USING gin (search_text gin_trgm_ops);"
    )

    # 4. relation_types catalog table (§5.1, §6.1)
    op.create_table(
        "relation_types",
        sa.Column("code", sa.String(50), primary_key=True),
        sa.Column("category", sa.String(20), nullable=False),
        sa.Column("label_bn", sa.String(100), nullable=False),
        sa.Column("label_en", sa.String(100), nullable=False),
        sa.Column("inverse_code", sa.String(50), nullable=True),
        sa.Column("is_symmetric", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("family_kind", sa.String(20), nullable=True),
        sa.Column("sign", sa.SmallInteger(), nullable=False, server_default=sa.text("1")),
        sa.CheckConstraint(
            "category IN ('family', 'social', 'power', 'business', 'conflict')",
            name="check_relation_category",
        ),
        sa.CheckConstraint(
            "family_kind IS NULL OR family_kind IN ('blood', 'marital')",
            name="check_relation_family_kind",
        ),
        sa.CheckConstraint("sign IN (1, -1)", name="check_relation_sign"),
    )


def downgrade() -> None:
    op.drop_table("relation_types")
    op.drop_index("idx_locations_search_text_trgm", table_name="locations")
    op.drop_table("locations")
    op.drop_table("refresh_tokens")
    op.drop_table("users")
