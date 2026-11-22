import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    SmallInteger,
    String,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.models.mixins import SyncMixin


class Note(Base, SyncMixin):
    """Core Note entity targeting a person, institution, or group (§5.2, §8.4, §8.5)."""

    __tablename__ = "notes"
    __table_args__ = (
        CheckConstraint(
            "((person_id IS NOT NULL)::int + (institution_id IS NOT NULL)::int + (group_id IS NOT NULL)::int) = 1",
            name="check_note_exactly_one_target",
        ),
        CheckConstraint(
            "priority IN ('normal', 'important', 'urgent')",
            name="check_note_priority",
        ),
        CheckConstraint(
            "category IN ('general', 'meeting', 'money', 'family', 'followup')",
            name="check_note_category",
        ),
        CheckConstraint(
            "sentiment >= -1 AND sentiment <= 1",
            name="check_note_sentiment",
        ),
        CheckConstraint(
            "money_direction IS NULL OR money_direction IN ('receivable', 'payable')",
            name="check_note_money_direction_values",
        ),
        CheckConstraint(
            "amount IS NULL OR money_direction IS NOT NULL",
            name="check_note_amount_requires_direction",
        ),
        Index("idx_notes_person_pinned", "person_id", "is_pinned"),
        Index("idx_notes_institution_id", "institution_id"),
        Index("idx_notes_group_id", "group_id"),
        Index("idx_notes_rank_ts_id", text("rank_ts DESC"), text("id DESC")),
        Index("idx_notes_created_at_id", text("created_at DESC"), text("id DESC")),
        Index(
            "idx_notes_unresolved_priority",
            "priority",
            postgresql_where=text("NOT is_resolved AND priority IN ('important', 'urgent')"),
        ),
        Index(
            "idx_notes_search_text_trgm",
            "search_text",
            postgresql_using="gin",
            postgresql_ops={"search_text": "gin_trgm_ops"},
        ),
        Index("idx_notes_due_date", "due_date"),
        Index("idx_notes_category", "category"),
    )

    person_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("persons.id", ondelete="CASCADE"),
        nullable=True,
    )
    institution_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("institutions.id", ondelete="CASCADE"),
        nullable=True,
    )
    group_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("family_groups.id", ondelete="CASCADE"),
        nullable=True,
    )

    body: Mapped[str] = mapped_column(Text, nullable=False)
    priority: Mapped[str] = mapped_column(
        String(20),
        default="normal",
        server_default="normal",
        nullable=False,
    )
    category: Mapped[str] = mapped_column(
        String(20),
        default="general",
        server_default="general",
        nullable=False,
    )
    is_pinned: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default=text("false"),
        nullable=False,
    )
    is_resolved: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default=text("false"),
        nullable=False,
    )
    resolved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    sentiment: Mapped[int] = mapped_column(
        SmallInteger,
        default=0,
        server_default=text("0"),
        nullable=False,
    )
    due_date: Mapped[date | None] = mapped_column(
        Date,
        nullable=True,
    )
    amount: Mapped[Decimal | None] = mapped_column(
        Numeric(14, 2),
        nullable=True,
    )
    money_direction: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True,
    )
    rank_ts: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )
    search_text: Mapped[str] = mapped_column(
        Text,
        default="",
        server_default="",
        nullable=False,
    )

    # Relationships
    person = relationship("Person", foreign_keys=[person_id])
    institution = relationship("Institution", foreign_keys=[institution_id])
    group = relationship("FamilyGroup", foreign_keys=[group_id])
    mentions = relationship(
        "NoteMention",
        back_populates="note",
        cascade="all, delete-orphan",
    )


class NoteMention(Base):
    """Derived mention tokens table connecting notes to mentioned persons (§5.2, §8.4)."""

    __tablename__ = "note_mentions"
    __table_args__ = (Index("idx_note_mentions_person_id", "person_id"),)

    note_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("notes.id", ondelete="CASCADE"),
        primary_key=True,
    )
    person_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("persons.id", ondelete="CASCADE"),
        primary_key=True,
    )

    note = relationship("Note", back_populates="mentions")
    person = relationship("Person", foreign_keys=[person_id])
