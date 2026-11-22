"""create persons table and sync trigger

Revision ID: 0003_create_persons
Revises: 0002_foundation
Create Date: 2026-11-22 14:00:00.000000

"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision = "0003_create_persons"
down_revision = "0002_foundation"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "persons",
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
        # Core attributes
        sa.Column("full_name", sa.Text(), nullable=False),
        sa.Column("surname", sa.Text(), nullable=True),
        sa.Column("nickname", sa.Text(), nullable=True),
        sa.Column("gender", sa.String(20), nullable=False, server_default="unknown"),
        sa.Column("phones", postgresql.ARRAY(sa.Text()), nullable=False, server_default="{}"),
        sa.Column("photo_key", sa.Text(), nullable=True),
        sa.Column("photo_thumb_key", sa.Text(), nullable=True),
        sa.Column("occupation", sa.Text(), nullable=True),
        sa.Column("birth_year", sa.SmallInteger(), nullable=True),
        sa.Column("address_detail", sa.Text(), nullable=True),
        # Location hierarchy
        sa.Column(
            "division_id",
            sa.Integer(),
            sa.ForeignKey("locations.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "district_id",
            sa.Integer(),
            sa.ForeignKey("locations.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "upazila_id",
            sa.Integer(),
            sa.ForeignKey("locations.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("para_village", sa.Text(), nullable=True),
        # Ego node and merge tracking
        sa.Column("is_self", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column(
            "merged_into_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("persons.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("search_text", sa.Text(), nullable=False, server_default=""),
        # Check constraints
        sa.CheckConstraint(
            "gender IN ('male', 'female', 'other', 'unknown')", name="check_person_gender"
        ),
        sa.CheckConstraint(
            "birth_year IS NULL OR (birth_year >= 1900 AND birth_year <= 2100)",
            name="check_person_birth_year",
        ),
    )

    # Indexes
    op.create_index("idx_persons_sync_seq", "persons", ["sync_seq"])
    op.create_index("idx_persons_division_id", "persons", ["division_id"])
    op.create_index("idx_persons_district_id", "persons", ["district_id"])
    op.create_index("idx_persons_upazila_id", "persons", ["upazila_id"])
    op.create_index("idx_persons_updated_at", "persons", ["updated_at"])

    # Unique partial index for is_self
    op.execute(
        "CREATE UNIQUE INDEX idx_persons_unique_is_self ON persons (is_self) WHERE is_self AND deleted_at IS NULL;"
    )

    # GIN indexes
    op.execute(
        "CREATE INDEX idx_persons_search_text_trgm ON persons USING gin (search_text gin_trgm_ops);"
    )
    op.execute("CREATE INDEX idx_persons_phones_gin ON persons USING gin (phones);")

    # Sync trigger (§5.3)
    op.execute(
        "CREATE TRIGGER trg_persons_sync BEFORE INSERT OR UPDATE ON persons FOR EACH ROW EXECUTE FUNCTION set_sync_seq();"
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS trg_persons_sync ON persons;")
    op.drop_table("persons")
