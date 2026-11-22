import uuid
from datetime import UTC, datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    SmallInteger,
    String,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.models.mixins import SyncMixin


class Relationship(Base, SyncMixin):
    """Core bidirectional relationship entity (§5.2, §8.3).

    Stores one row per relationship pair in canonical order (person_a_id < person_b_id).
    Direction-aware: type_code defines the role of person_a toward person_b.
    """

    __tablename__ = "relationships"
    __table_args__ = (
        CheckConstraint(
            "person_a_id < person_b_id",
            name="check_relationship_canonical_order",
        ),
        CheckConstraint(
            "category IN ('family', 'social', 'power', 'business', 'conflict')",
            name="check_relationship_category",
        ),
        CheckConstraint(
            "strength >= 1 AND strength <= 5",
            name="check_relationship_strength",
        ),
        CheckConstraint(
            "status IN ('active', 'strained', 'ended')",
            name="check_relationship_status",
        ),
        # Unique partial index: one active relationship of a given type per pair
        Index(
            "idx_relationships_unique_active",
            "person_a_id",
            "person_b_id",
            "type_code",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        # Indexes for fast lookup from either person perspective
        Index("idx_relationships_person_a_id", "person_a_id"),
        Index("idx_relationships_person_b_id", "person_b_id"),
        Index("idx_relationships_category", "category"),
        # GIN index for search_text trigram matching
        Index(
            "idx_relationships_search_text_trgm",
            "search_text",
            postgresql_using="gin",
            postgresql_ops={"search_text": "gin_trgm_ops"},
        ),
    )

    person_a_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("persons.id", ondelete="CASCADE"),
        nullable=False,
    )
    person_b_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("persons.id", ondelete="CASCADE"),
        nullable=False,
    )
    category: Mapped[str] = mapped_column(String(20), nullable=False)
    type_code: Mapped[str] = mapped_column(
        String(50),
        ForeignKey("relation_types.code", ondelete="RESTRICT"),
        nullable=False,
    )
    strength: Mapped[int] = mapped_column(
        SmallInteger,
        default=3,
        nullable=False,
    )
    status: Mapped[str] = mapped_column(
        String(20),
        default="active",
        nullable=False,
    )
    custom_label: Mapped[str | None] = mapped_column(Text, nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    since_year: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    search_text: Mapped[str] = mapped_column(Text, default="", nullable=False)

    # Relationships
    person_a = relationship("Person", foreign_keys=[person_a_id])
    person_b = relationship("Person", foreign_keys=[person_b_id])
    relation_type = relationship("RelationType", foreign_keys=[type_code])
    history = relationship(
        "RelationshipHistory",
        back_populates="relationship",
        cascade="all, delete-orphan",
        order_by="RelationshipHistory.at.desc()",
    )


class RelationshipHistory(Base):
    """Server-only audit history for relationship changes (§5.2, §8.3)."""

    __tablename__ = "relationship_history"
    __table_args__ = (
        CheckConstraint(
            "field IN ('created', 'status', 'strength', 'deleted', 'restored')",
            name="check_relationship_history_field",
        ),
        Index("idx_relationship_history_relationship_id", "relationship_id"),
        Index("idx_relationship_history_at", "at"),
    )

    id: Mapped[int] = mapped_column(
        BigInteger,
        primary_key=True,
        autoincrement=True,
    )
    relationship_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("relationships.id", ondelete="CASCADE"),
        nullable=False,
    )
    at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )
    field: Mapped[str] = mapped_column(String(20), nullable=False)
    old_value: Mapped[str | None] = mapped_column(Text, nullable=True)
    new_value: Mapped[str | None] = mapped_column(Text, nullable=True)

    relationship = relationship("Relationship", back_populates="history")
