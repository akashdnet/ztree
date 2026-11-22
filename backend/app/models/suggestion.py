import uuid
from typing import Any

from sqlalchemy import Index, String, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.models.mixins import SyncMixin


class SuggestionDismissal(Base, SyncMixin):
    """Stores dismissed suggestions and link predictions (§5.2, §11.6).

    Deterministic keys prevent redisplaying dismissed suggestions.
    Soft deletion allows un-dismissing suggestions.
    """

    __tablename__ = "suggestion_dismissals"
    __table_args__ = (
        Index(
            "idx_suggestion_dismissals_key_unique",
            "key",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        Index("idx_suggestion_dismissals_kind", "kind"),
    )

    kind: Mapped[str] = mapped_column(String(50), nullable=False)
    key: Mapped[str] = mapped_column(String(255), nullable=False)
    payload: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
