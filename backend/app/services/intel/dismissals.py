"""Dismissal service for suggestions and predictions (§11.6)."""

from datetime import UTC, datetime
from typing import Any
import uuid

from sqlalchemy.orm import Session

from app.models.suggestion import SuggestionDismissal
from app.utils.uuid7 import uuid7


def get_dismissed_keys(kind: str | None, db: Session) -> set[str]:
    """Retrieve set of currently active dismissed keys (§11.6)."""
    query = db.query(SuggestionDismissal.key).filter(
        SuggestionDismissal.deleted_at.is_(None)
    )
    if kind:
        query = query.filter(SuggestionDismissal.kind == kind)
    return {row[0] for row in query.all()}


def dismiss_suggestion(
    kind: str, key: str, payload: dict[str, Any] | None, db: Session
) -> SuggestionDismissal:
    """Store or re-activate dismissal for a deterministic key (§11.6)."""
    existing = (
        db.query(SuggestionDismissal)
        .filter(SuggestionDismissal.key == key)
        .first()
    )
    if existing:
        if existing.deleted_at is not None:
            existing.deleted_at = None
            existing.updated_at = datetime.now(UTC)
        if payload is not None:
            existing.payload = payload
        db.commit()
        db.refresh(existing)
        return existing

    new_dismissal = SuggestionDismissal(
        id=uuid7(),
        kind=kind,
        key=key,
        payload=payload,
    )
    db.add(new_dismissal)
    db.commit()
    db.refresh(new_dismissal)
    return new_dismissal


def undismiss_suggestion(dismissal_id: uuid.UUID, db: Session) -> bool:
    """Soft-delete dismissal to un-dismiss suggestion (§11.6)."""
    item = (
        db.query(SuggestionDismissal)
        .filter(
            SuggestionDismissal.id == dismissal_id,
            SuggestionDismissal.deleted_at.is_(None),
        )
        .first()
    )
    if not item:
        return False
    item.deleted_at = datetime.now(UTC)
    db.commit()
    return True
