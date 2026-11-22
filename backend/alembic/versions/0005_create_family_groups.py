"""create family_groups, group_members, and group_links tables and sync triggers

Revision ID: 0005_create_family_groups
Revises: 0004_relationships_institutions
Create Date: 2026-11-22 17:30:00.000000

"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision = "0005_create_family_groups"
down_revision = "0004_relationships_institutions"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # 1. family_groups table (§5.2, §18 Phase 5)
    op.create_table(
        "family_groups",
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
        sa.Column("kind", sa.String(30), nullable=False, server_default="family"),
        sa.Column(
            "parent_group_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("family_groups.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("root_group_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "anchor_person_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("persons.id", ondelete="SET NULL"),
            nullable=True,
        ),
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
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("search_text", sa.Text(), nullable=False, server_default=""),
        # Constraints
        sa.CheckConstraint(
            "kind IN ('family', 'political_circle', 'friend_gang')",
            name="check_family_group_kind",
        ),
    )

    op.create_index("idx_family_groups_sync_seq", "family_groups", ["sync_seq"])
    op.create_index("idx_family_groups_root_group_id", "family_groups", ["root_group_id"])
    op.create_index("idx_family_groups_parent_group_id", "family_groups", ["parent_group_id"])
    op.create_index("idx_family_groups_kind", "family_groups", ["kind"])
    op.create_index("idx_family_groups_division_id", "family_groups", ["division_id"])
    op.create_index("idx_family_groups_district_id", "family_groups", ["district_id"])
    op.create_index("idx_family_groups_upazila_id", "family_groups", ["upazila_id"])
    op.execute(
        "CREATE INDEX idx_family_groups_search_text_trgm ON family_groups USING gin (search_text gin_trgm_ops);"
    )
    op.execute(
        "CREATE TRIGGER trg_family_groups_sync BEFORE INSERT OR UPDATE ON family_groups FOR EACH ROW EXECUTE FUNCTION set_sync_seq();"
    )

    # 2. group_members table (§5.2, §18 Phase 5)
    op.create_table(
        "group_members",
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
            "group_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("family_groups.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "person_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("persons.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("root_group_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("role_label", sa.Text(), nullable=True),
        sa.Column("note", sa.Text(), nullable=True),
    )

    op.create_index("idx_group_members_sync_seq", "group_members", ["sync_seq"])
    op.create_index("idx_group_members_group_id", "group_members", ["group_id"])
    op.create_index("idx_group_members_person_id", "group_members", ["person_id"])
    op.create_index("idx_group_members_root_group_id", "group_members", ["root_group_id"])
    op.execute(
        "CREATE UNIQUE INDEX idx_group_members_unique_root_person ON group_members (root_group_id, person_id) WHERE deleted_at IS NULL;"
    )
    op.execute(
        "CREATE TRIGGER trg_group_members_sync BEFORE INSERT OR UPDATE ON group_members FOR EACH ROW EXECUTE FUNCTION set_sync_seq();"
    )

    # 3. group_links table (§5.2, §18 Phase 5)
    op.create_table(
        "group_links",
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
            "from_group_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("family_groups.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "to_group_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("family_groups.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("link_type", sa.String(30), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        # Constraints
        sa.CheckConstraint("from_group_id <> to_group_id", name="check_group_link_not_self"),
        sa.CheckConstraint(
            "link_type IN ('in_laws', 'maternal', 'paternal_branch', 'branch', 'other')",
            name="check_group_link_type",
        ),
    )

    op.create_index("idx_group_links_sync_seq", "group_links", ["sync_seq"])
    op.create_index("idx_group_links_from_group_id", "group_links", ["from_group_id"])
    op.create_index("idx_group_links_to_group_id", "group_links", ["to_group_id"])
    op.execute(
        "CREATE UNIQUE INDEX idx_group_links_unique ON group_links (from_group_id, to_group_id) WHERE deleted_at IS NULL;"
    )
    op.execute(
        "CREATE TRIGGER trg_group_links_sync BEFORE INSERT OR UPDATE ON group_links FOR EACH ROW EXECUTE FUNCTION set_sync_seq();"
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS trg_group_links_sync ON group_links;")
    op.drop_table("group_links")

    op.execute("DROP TRIGGER IF EXISTS trg_group_members_sync ON group_members;")
    op.drop_table("group_members")

    op.execute("DROP TRIGGER IF EXISTS trg_family_groups_sync ON family_groups;")
    op.drop_table("family_groups")
