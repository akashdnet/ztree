"""create relationships and institutions tables and sync triggers

Revision ID: 0004_create_relationships_and_institutions
Revises: 0003_create_persons
Create Date: 2026-11-22 15:30:00.000000

"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision = "0004_relationships_institutions"
down_revision = "0003_create_persons"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # 1. relationships table (§5.2, §8.3)
    op.create_table(
        "relationships",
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
        sa.Column(
            "person_a_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("persons.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "person_b_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("persons.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("category", sa.String(20), nullable=False),
        sa.Column(
            "type_code",
            sa.String(50),
            sa.ForeignKey("relation_types.code", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("strength", sa.SmallInteger(), nullable=False, server_default=sa.text("3")),
        sa.Column("status", sa.String(20), nullable=False, server_default="active"),
        sa.Column("custom_label", sa.Text(), nullable=True),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("since_year", sa.SmallInteger(), nullable=True),
        sa.Column("search_text", sa.Text(), nullable=False, server_default=""),
        # Constraints
        sa.CheckConstraint("person_a_id < person_b_id", name="check_relationship_canonical_order"),
        sa.CheckConstraint(
            "category IN ('family', 'social', 'power', 'business', 'conflict')",
            name="check_relationship_category",
        ),
        sa.CheckConstraint("strength >= 1 AND strength <= 5", name="check_relationship_strength"),
        sa.CheckConstraint(
            "status IN ('active', 'strained', 'ended')", name="check_relationship_status"
        ),
    )

    op.create_index("idx_relationships_sync_seq", "relationships", ["sync_seq"])
    op.create_index("idx_relationships_person_a_id", "relationships", ["person_a_id"])
    op.create_index("idx_relationships_person_b_id", "relationships", ["person_b_id"])
    op.create_index("idx_relationships_category", "relationships", ["category"])

    op.execute(
        "CREATE UNIQUE INDEX idx_relationships_unique_active ON relationships (person_a_id, person_b_id, type_code) WHERE deleted_at IS NULL;"
    )
    op.execute(
        "CREATE INDEX idx_relationships_search_text_trgm ON relationships USING gin (search_text gin_trgm_ops);"
    )
    op.execute(
        "CREATE TRIGGER trg_relationships_sync BEFORE INSERT OR UPDATE ON relationships FOR EACH ROW EXECUTE FUNCTION set_sync_seq();"
    )

    # 2. relationship_history table (§5.2, §8.3)
    op.create_table(
        "relationship_history",
        sa.Column("id", sa.BigInteger(), sa.Identity(start=1), primary_key=True),
        sa.Column(
            "relationship_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("relationships.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")
        ),
        sa.Column("field", sa.String(20), nullable=False),
        sa.Column("old_value", sa.Text(), nullable=True),
        sa.Column("new_value", sa.Text(), nullable=True),
        sa.CheckConstraint(
            "field IN ('created', 'status', 'strength', 'deleted', 'restored')",
            name="check_relationship_history_field",
        ),
    )

    op.create_index(
        "idx_relationship_history_relationship_id", "relationship_history", ["relationship_id"]
    )
    op.create_index("idx_relationship_history_at", "relationship_history", ["at"])

    # 3. institutions table (§5.2, §8.6)
    op.create_table(
        "institutions",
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
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("name_en", sa.Text(), nullable=True),
        sa.Column("type", sa.String(30), nullable=False),
        sa.Column("phone", sa.Text(), nullable=True),
        sa.Column("address_detail", sa.Text(), nullable=True),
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
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("search_text", sa.Text(), nullable=False, server_default=""),
        # Constraints
        sa.CheckConstraint(
            "type IN ('bank', 'govt_office', 'school', 'hospital', 'business', 'ngo', 'other')",
            name="check_institution_type",
        ),
    )

    op.create_index("idx_institutions_sync_seq", "institutions", ["sync_seq"])
    op.create_index("idx_institutions_division_id", "institutions", ["division_id"])
    op.create_index("idx_institutions_district_id", "institutions", ["district_id"])
    op.create_index("idx_institutions_upazila_id", "institutions", ["upazila_id"])
    op.execute(
        "CREATE INDEX idx_institutions_search_text_trgm ON institutions USING gin (search_text gin_trgm_ops);"
    )
    op.execute(
        "CREATE TRIGGER trg_institutions_sync BEFORE INSERT OR UPDATE ON institutions FOR EACH ROW EXECUTE FUNCTION set_sync_seq();"
    )

    # 4. person_institutions table (§5.2, §8.6)
    op.create_table(
        "person_institutions",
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
        sa.Column(
            "person_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("persons.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "institution_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("institutions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("designation", sa.Text(), nullable=True),
        sa.Column("is_current", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("joined_year", sa.SmallInteger(), nullable=True),
        sa.Column("left_year", sa.SmallInteger(), nullable=True),
        sa.Column("note", sa.Text(), nullable=True),
        # Constraints
        sa.CheckConstraint(
            "left_year IS NULL OR joined_year IS NULL OR left_year >= joined_year",
            name="check_person_institution_years",
        ),
        sa.CheckConstraint(
            "NOT is_current OR left_year IS NULL",
            name="check_person_institution_current_left",
        ),
    )

    op.create_index("idx_person_institutions_sync_seq", "person_institutions", ["sync_seq"])
    op.create_index("idx_person_institutions_person_id", "person_institutions", ["person_id"])
    op.create_index(
        "idx_person_institutions_institution_id", "person_institutions", ["institution_id"]
    )
    op.execute(
        "CREATE UNIQUE INDEX idx_person_institutions_unique ON person_institutions (person_id, institution_id, designation, joined_year) WHERE deleted_at IS NULL;"
    )
    op.execute(
        "CREATE TRIGGER trg_person_institutions_sync BEFORE INSERT OR UPDATE ON person_institutions FOR EACH ROW EXECUTE FUNCTION set_sync_seq();"
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS trg_person_institutions_sync ON person_institutions;")
    op.drop_table("person_institutions")

    op.execute("DROP TRIGGER IF EXISTS trg_institutions_sync ON institutions;")
    op.drop_table("institutions")

    op.drop_table("relationship_history")

    op.execute("DROP TRIGGER IF EXISTS trg_relationships_sync ON relationships;")
    op.drop_table("relationships")
