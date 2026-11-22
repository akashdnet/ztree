import uuid

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.models.mixins import SyncMixin


class FamilyGroup(Base, SyncMixin):
    """Family group and sub-group hierarchy entity (§5.2, §18 Phase 5)."""

    __tablename__ = "family_groups"
    __table_args__ = (
        CheckConstraint(
            "kind IN ('family', 'political_circle', 'friend_gang')",
            name="check_family_group_kind",
        ),
        Index("idx_family_groups_root_group_id", "root_group_id"),
        Index("idx_family_groups_parent_group_id", "parent_group_id"),
        Index("idx_family_groups_kind", "kind"),
        Index("idx_family_groups_division_id", "division_id"),
        Index("idx_family_groups_district_id", "district_id"),
        Index("idx_family_groups_upazila_id", "upazila_id"),
        Index(
            "idx_family_groups_search_text_trgm",
            "search_text",
            postgresql_using="gin",
            postgresql_ops={"search_text": "gin_trgm_ops"},
        ),
    )

    name: Mapped[str] = mapped_column(Text, nullable=False)
    kind: Mapped[str] = mapped_column(
        String(30),
        default="family",
        nullable=False,
    )
    parent_group_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("family_groups.id", ondelete="SET NULL"),
        nullable=True,
    )
    root_group_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )
    anchor_person_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("persons.id", ondelete="SET NULL"),
        nullable=True,
    )

    # Denormalized location hierarchy
    division_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("locations.id", ondelete="SET NULL"),
        nullable=True,
    )
    district_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("locations.id", ondelete="SET NULL"),
        nullable=True,
    )
    upazila_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("locations.id", ondelete="SET NULL"),
        nullable=True,
    )
    para_village: Mapped[str | None] = mapped_column(Text, nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    search_text: Mapped[str] = mapped_column(Text, default="", nullable=False)

    # Relationships
    parent = relationship(
        "FamilyGroup", foreign_keys=[parent_group_id], remote_side="FamilyGroup.id"
    )
    anchor_person = relationship("Person", foreign_keys=[anchor_person_id])
    division = relationship("Location", foreign_keys=[division_id])
    district = relationship("Location", foreign_keys=[district_id])
    upazila = relationship("Location", foreign_keys=[upazila_id])

    members = relationship(
        "GroupMember",
        back_populates="group",
        cascade="all, delete-orphan",
    )

    @property
    def division_name(self) -> str | None:
        return self.division.name_bn if self.division else None

    @property
    def district_name(self) -> str | None:
        return self.district.name_bn if self.district else None

    @property
    def upazila_name(self) -> str | None:
        return self.upazila.name_bn if self.upazila else None


class GroupMember(Base, SyncMixin):
    """Membership of a person in a family group or sub-group (§5.2, §18 Phase 5)."""

    __tablename__ = "group_members"
    __table_args__ = (
        Index(
            "idx_group_members_unique_root_person",
            "root_group_id",
            "person_id",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        Index("idx_group_members_group_id", "group_id"),
        Index("idx_group_members_person_id", "person_id"),
        Index("idx_group_members_root_group_id", "root_group_id"),
    )

    group_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("family_groups.id", ondelete="CASCADE"),
        nullable=False,
    )
    person_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("persons.id", ondelete="CASCADE"),
        nullable=False,
    )
    root_group_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )
    role_label: Mapped[str | None] = mapped_column(Text, nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Relationships
    group = relationship("FamilyGroup", back_populates="members", foreign_keys=[group_id])
    person = relationship("Person", foreign_keys=[person_id])


class GroupLink(Base, SyncMixin):
    """Cross-tree directed link between family groups (§5.2, §18 Phase 5)."""

    __tablename__ = "group_links"
    __table_args__ = (
        CheckConstraint(
            "from_group_id <> to_group_id",
            name="check_group_link_not_self",
        ),
        CheckConstraint(
            "link_type IN ('in_laws', 'maternal', 'paternal_branch', 'branch', 'other')",
            name="check_group_link_type",
        ),
        Index(
            "idx_group_links_unique",
            "from_group_id",
            "to_group_id",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        Index("idx_group_links_from_group_id", "from_group_id"),
        Index("idx_group_links_to_group_id", "to_group_id"),
    )

    from_group_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("family_groups.id", ondelete="CASCADE"),
        nullable=False,
    )
    to_group_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("family_groups.id", ondelete="CASCADE"),
        nullable=False,
    )
    link_type: Mapped[str] = mapped_column(String(30), nullable=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Relationships
    from_group = relationship("FamilyGroup", foreign_keys=[from_group_id])
    to_group = relationship("FamilyGroup", foreign_keys=[to_group_id])
