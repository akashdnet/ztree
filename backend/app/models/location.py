from sqlalchemy import CheckConstraint, ForeignKey, Index, Integer, String, Text
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base


class Location(Base):
    """Reference locations table for Bangladesh (§5.1). Read-only, seeded once."""

    __tablename__ = "locations"
    __table_args__ = (
        CheckConstraint(
            "level IN ('division', 'district', 'upazila')",
            name="check_location_level",
        ),
        Index("idx_locations_level", "level"),
        Index("idx_locations_parent_id", "parent_id"),
        Index(
            "idx_locations_search_text_trgm",
            "search_text",
            postgresql_using="gin",
            postgresql_ops={"search_text": "gin_trgm_ops"},
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    level: Mapped[str] = mapped_column(String(20), nullable=False)
    parent_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("locations.id", ondelete="CASCADE"),
        nullable=True,
    )
    name_bn: Mapped[str] = mapped_column(String(100), nullable=False)
    name_en: Mapped[str] = mapped_column(String(100), nullable=False)
    aliases: Mapped[list[str]] = mapped_column(
        ARRAY(Text),
        default=list,
        server_default="{}",
        nullable=False,
    )
    search_text: Mapped[str] = mapped_column(Text, nullable=False)

    parent = relationship("Location", remote_side=[id], backref="children")
