"""create notes and note_mentions tables, indexes, and sync trigger

Revision ID: 0006_create_notes_and_feed
Revises: 0005_create_family_groups
Create Date: 2026-11-22 18:15:00.000000

"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision = "0006_create_notes_and_feed"
down_revision = "0005_create_family_groups"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # 1. notes table (§5.2, §8.4, §8.5)
    op.create_table(
        "notes",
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
        # Target entities (exactly one non-null)
        sa.Column(
            "person_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("persons.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column(
            "institution_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("institutions.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column(
            "group_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("family_groups.id", ondelete="CASCADE"),
            nullable=True,
        ),
        # Core attributes
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("priority", sa.String(20), nullable=False, server_default="normal"),
        sa.Column("category", sa.String(20), nullable=False, server_default="general"),
        sa.Column("is_pinned", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("is_resolved", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("sentiment", sa.SmallInteger(), nullable=False, server_default=sa.text("0")),
        sa.Column("due_date", sa.Date(), nullable=True),
        sa.Column("amount", sa.Numeric(14, 2), nullable=True),
        sa.Column("money_direction", sa.String(20), nullable=True),
        sa.Column("rank_ts", sa.DateTime(timezone=True), nullable=False),
        sa.Column("search_text", sa.Text(), nullable=False, server_default=""),
        # Constraints
        sa.CheckConstraint(
            "((person_id IS NOT NULL)::int + (institution_id IS NOT NULL)::int + (group_id IS NOT NULL)::int) = 1",
            name="check_note_exactly_one_target",
        ),
        sa.CheckConstraint(
            "priority IN ('normal', 'important', 'urgent')", name="check_note_priority"
        ),
        sa.CheckConstraint(
            "category IN ('general', 'meeting', 'money', 'family', 'followup')",
            name="check_note_category",
        ),
        sa.CheckConstraint("sentiment >= -1 AND sentiment <= 1", name="check_note_sentiment"),
        sa.CheckConstraint(
            "money_direction IS NULL OR money_direction IN ('receivable', 'payable')",
            name="check_note_money_direction_values",
        ),
        sa.CheckConstraint(
            "amount IS NULL OR money_direction IS NOT NULL",
            name="check_note_amount_requires_direction",
        ),
    )

    op.create_index("idx_notes_sync_seq", "notes", ["sync_seq"])
    op.create_index("idx_notes_person_pinned", "notes", ["person_id", "is_pinned"])
    op.create_index("idx_notes_institution_id", "notes", ["institution_id"])
    op.create_index("idx_notes_group_id", "notes", ["group_id"])
    op.create_index("idx_notes_due_date", "notes", ["due_date"])
    op.create_index("idx_notes_category", "notes", ["category"])

    op.execute("CREATE INDEX idx_notes_rank_ts_id ON notes (rank_ts DESC, id DESC);")
    op.execute("CREATE INDEX idx_notes_created_at_id ON notes (created_at DESC, id DESC);")
    op.execute(
        "CREATE INDEX idx_notes_unresolved_priority ON notes (priority) WHERE NOT is_resolved AND priority IN ('important', 'urgent');"
    )
    op.execute(
        "CREATE INDEX idx_notes_search_text_trgm ON notes USING gin (search_text gin_trgm_ops);"
    )
    op.execute(
        "CREATE TRIGGER trg_notes_sync BEFORE INSERT OR UPDATE ON notes FOR EACH ROW EXECUTE FUNCTION set_sync_seq();"
    )

    # 2. note_mentions table (§5.2, §8.4)
    op.create_table(
        "note_mentions",
        sa.Column(
            "note_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("notes.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "person_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("persons.id", ondelete="CASCADE"),
            primary_key=True,
        ),
    )

    op.create_index("idx_note_mentions_person_id", "note_mentions", ["person_id"])


def downgrade() -> None:
    op.drop_table("note_mentions")
    op.execute("DROP TRIGGER IF EXISTS trg_notes_sync ON notes;")
    op.drop_table("notes")
