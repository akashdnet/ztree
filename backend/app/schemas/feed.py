import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

FeedTab = Literal["smart", "important", "latest"]
NotePriority = Literal["normal", "important", "urgent"]
NoteCategory = Literal["general", "meeting", "money", "family", "followup"]
MoneyDirection = Literal["receivable", "payable"]
TargetType = Literal["person", "institution", "group"]


class TargetSummary(BaseModel):
    id: uuid.UUID
    type: TargetType
    name: str
    thumb_url: str | None = None
    photo_url: str | None = None
    occupation: str | None = None
    institution_type: str | None = None
    group_kind: str | None = None

    model_config = ConfigDict(from_attributes=True)


class MentionSummary(BaseModel):
    person_id: uuid.UUID
    name: str
    thumb_url: str | None = None

    model_config = ConfigDict(from_attributes=True)


class FeedItemResponse(BaseModel):
    id: uuid.UUID
    target_type: TargetType
    target_id: uuid.UUID
    target: TargetSummary
    target_name: str | None = None
    target_thumb_url: str | None = None
    body: str
    snippet: str
    priority: NotePriority = "normal"
    category: NoteCategory = "general"
    is_pinned: bool = False
    is_resolved: bool = False
    resolved_at: datetime | None = None
    sentiment: int = 0
    due_date: date | None = None
    amount: Decimal | float | None = None
    money_direction: MoneyDirection | None = None
    mentions: list[MentionSummary] = Field(default_factory=list)
    rank_ts: datetime
    created_at: datetime
    updated_at: datetime
    sync_seq: int

    model_config = ConfigDict(from_attributes=True)


class FeedResponse(BaseModel):
    items: list[FeedItemResponse]
    next_cursor: str | None = None
    tab: FeedTab = "smart"

    model_config = ConfigDict(from_attributes=True)
