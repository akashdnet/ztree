import base64
import json
from typing import Any, Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


def encode_cursor(sort_value: Any, item_id: Any) -> str:
    """Encode sort key and item ID into a URL-safe base64 opaque string."""
    payload = {
        "k": str(sort_value),
        "id": str(item_id),
    }
    raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def decode_cursor(cursor: str) -> tuple[str, str]:
    """Decode a base64url cursor string into (sort_value, item_id)."""
    # Restore padding
    padded = cursor + "=" * (-len(cursor) % 4)
    raw = base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8")
    payload = json.loads(raw)
    return payload["k"], payload["id"]


class CursorPaginationParams(BaseModel):
    limit: int = Field(default=50, ge=1, le=200)
    cursor: str | None = None


class PaginatedResponse(BaseModel, Generic[T]):
    items: list[T]
    next_cursor: str | None = None
