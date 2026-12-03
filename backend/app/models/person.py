from typing import Any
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
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.models.mixins import SyncMixin


class Person(Base, SyncMixin):
    """Core Person entity with Ego node support (§5.2, §8.1)."""

    __tablename__ = "persons"
    __table_args__ = (
        CheckConstraint(
            "gender IN ('male', 'female', 'other', 'unknown')",
            name="check_person_gender",
        ),
        CheckConstraint(
            "birth_year IS NULL OR (birth_year >= 1900 AND birth_year <= 2100)",
            name="check_person_birth_year",
        ),
        # Partial unique index: exactly one is_self Person where deleted_at IS NULL
        Index(
            "idx_persons_unique_is_self",
            "is_self",
            unique=True,
            postgresql_where=(Text("is_self IS TRUE AND deleted_at IS NULL")),
        ),
        # GIN index for search_text trigram matching
        Index(
            "idx_persons_search_text_trgm",
            "search_text",
            postgresql_using="gin",
            postgresql_ops={"search_text": "gin_trgm_ops"},
        ),
        # GIN index for phones array
        Index(
            "idx_persons_phones_gin",
            "phones",
            postgresql_using="gin",
        ),
        # Btree indexes for fast filtering and cursor pagination
        Index("idx_persons_division_id", "division_id"),
        Index("idx_persons_district_id", "district_id"),
        Index("idx_persons_upazila_id", "upazila_id"),
        Index("idx_persons_updated_at", "updated_at"),
    )

    full_name: Mapped[str] = mapped_column(Text, nullable=False)
    surname: Mapped[str | None] = mapped_column(Text, nullable=True)
    nickname: Mapped[str | None] = mapped_column(Text, nullable=True)
    gender: Mapped[str] = mapped_column(String(20), default="unknown", nullable=False)
    phones: Mapped[list[str]] = mapped_column(
        ARRAY(Text),
        default=list,
        server_default="{}",
        nullable=False,
    )
    photo_key: Mapped[str | None] = mapped_column(Text, nullable=True)
    photo_thumb_key: Mapped[str | None] = mapped_column(Text, nullable=True)
    occupation: Mapped[str | None] = mapped_column(Text, nullable=True)
    birth_year: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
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
    social_profiles: Mapped[Any] = mapped_column(
        JSONB,
        default=list,
        server_default="[]",
        nullable=False,
    )

    is_self: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    merged_into_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("persons.id", ondelete="SET NULL"),
        nullable=True,
    )
    search_text: Mapped[str] = mapped_column(Text, default="", nullable=False)

    # Relationships to Location
    division = relationship("Location", foreign_keys=[division_id])
    district = relationship("Location", foreign_keys=[district_id])
    upazila = relationship("Location", foreign_keys=[upazila_id])

    @property
    def division_name(self) -> str | None:
        return self.division.name_bn if self.division else None

    @property
    def district_name(self) -> str | None:
        return self.district.name_bn if self.district else None

    @property
    def upazila_name(self) -> str | None:
        return self.upazila.name_bn if self.upazila else None
