import uuid

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    SmallInteger,
    String,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.models.mixins import SyncMixin


class Institution(Base, SyncMixin):
    """Institution entity with location hierarchy (§5.2, §8.6)."""

    __tablename__ = "institutions"
    __table_args__ = (
        CheckConstraint(
            "type IN ('bank', 'govt_office', 'school', 'hospital', 'business', 'ngo', 'other')",
            name="check_institution_type",
        ),
        Index("idx_institutions_division_id", "division_id"),
        Index("idx_institutions_district_id", "district_id"),
        Index("idx_institutions_upazila_id", "upazila_id"),
        Index(
            "idx_institutions_search_text_trgm",
            "search_text",
            postgresql_using="gin",
            postgresql_ops={"search_text": "gin_trgm_ops"},
        ),
    )

    name: Mapped[str] = mapped_column(Text, nullable=False)
    name_en: Mapped[str | None] = mapped_column(Text, nullable=True)
    type: Mapped[str] = mapped_column(String(30), nullable=False)
    phone: Mapped[str | None] = mapped_column(Text, nullable=True)
    address_detail: Mapped[str | None] = mapped_column(Text, nullable=True)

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

    # Relationships to Location
    division = relationship("Location", foreign_keys=[division_id])
    district = relationship("Location", foreign_keys=[district_id])
    upazila = relationship("Location", foreign_keys=[upazila_id])

    # Members relationship
    members = relationship(
        "PersonInstitution",
        back_populates="institution",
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


class PersonInstitution(Base, SyncMixin):
    """Many-to-many relationship between Person and Institution with attributes (§5.2, §8.6)."""

    __tablename__ = "person_institutions"
    __table_args__ = (
        CheckConstraint(
            "left_year IS NULL OR joined_year IS NULL OR left_year >= joined_year",
            name="check_person_institution_years",
        ),
        CheckConstraint(
            "NOT is_current OR left_year IS NULL",
            name="check_person_institution_current_left",
        ),
        Index(
            "idx_person_institutions_unique",
            "person_id",
            "institution_id",
            "designation",
            "joined_year",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        Index("idx_person_institutions_person_id", "person_id"),
        Index("idx_person_institutions_institution_id", "institution_id"),
    )

    person_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("persons.id", ondelete="CASCADE"),
        nullable=False,
    )
    institution_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("institutions.id", ondelete="CASCADE"),
        nullable=False,
    )
    designation: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_current: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    joined_year: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    left_year: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Relationships
    person = relationship("Person", foreign_keys=[person_id])
    institution = relationship(
        "Institution", back_populates="members", foreign_keys=[institution_id]
    )

    @property
    def person_name(self) -> str | None:
        return self.person.full_name if self.person else None

    @property
    def institution_name(self) -> str | None:
        return self.institution.name if self.institution else None
