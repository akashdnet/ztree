import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class SyncChangeItem(BaseModel):
    entity: str
    id: uuid.UUID
    op: Literal["upsert", "delete"] = "upsert"
    updated_at: datetime
    data: dict[str, Any] = Field(default_factory=dict)


class SyncPushRequest(BaseModel):
    device_id: str
    changes: list[SyncChangeItem]


class SyncResultItem(BaseModel):
    id: uuid.UUID
    entity: str
    status: Literal["applied", "stale", "rejected"]
    reason: str | None = None


class SyncPushResponse(BaseModel):
    results: list[SyncResultItem]


class SyncPullChange(BaseModel):
    entity: str
    id: uuid.UUID
    sync_seq: int
    data: dict[str, Any]


class SyncPullResponse(BaseModel):
    changes: list[SyncPullChange]
    next_since: int
    has_more: bool
