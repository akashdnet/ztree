"""Dossier cache model (§12.5)."""

from datetime import UTC, datetime
import uuid
from typing import Any

from sqlalchemy import DateTime, ForeignKey, Integer, String
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base


class DossierCache(Base):
    """Cached evidence-backed dossiers per person (§12.5)."""

    __tablename__ = "dossier_cache"

    person_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("persons.id", ondelete="CASCADE"),
        primary_key=True,
    )
    input_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    algo_version: Mapped[int] = mapped_column(Integer, nullable=False)
    dossier_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    generated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )

    person = relationship("Person")
