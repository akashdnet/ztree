import uuid
from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class NoteMentionItem(BaseModel):
    person_id: uuid.UUID
    full_name: str
    photo_thumb_url: str | None = None

    model_config = ConfigDict(from_attributes=True)


class NoteCreate(BaseModel):
    person_id: uuid.UUID | None = None
    institution_id: uuid.UUID | None = None
    group_id: uuid.UUID | None = None
    body: str = Field(..., min_length=1)
    priority: str = Field(default="normal", pattern="^(normal|important|urgent)$")
    category: str = Field(default="general", pattern="^(general|meeting|money|family|followup)$")
    due_date: date | None = None
    amount: Decimal | None = None
    money_direction: str | None = Field(None, pattern="^(receivable|payable)$")
    sentiment: int = Field(default=0, ge=-1, le=1)
    is_pinned: bool = False


class NoteUpdate(BaseModel):
    body: str | None = Field(None, min_length=1)
    priority: str | None = Field(None, pattern="^(normal|important|urgent)$")
    category: str | None = Field(None, pattern="^(general|meeting|money|family|followup)$")
    due_date: date | None = None
    amount: Decimal | None = None
    money_direction: str | None = Field(None, pattern="^(receivable|payable)$")
    sentiment: int | None = Field(None, ge=-1, le=1)
    is_pinned: bool | None = None


class NoteResolveRequest(BaseModel):
    is_resolved: bool = True


class NotePinRequest(BaseModel):
    is_pinned: bool = True


class NoteResponse(BaseModel):
    id: uuid.UUID
    person_id: uuid.UUID | None = None
    institution_id: uuid.UUID | None = None
    group_id: uuid.UUID | None = None
    target_type: str = "person"
    target_name: str | None = None
    body: str
    priority: str
    category: str
    is_pinned: bool
    is_resolved: bool
    resolved_at: datetime | None = None
    sentiment: int
    due_date: date | None = None
    amount: Decimal | None = None
    money_direction: str | None = None
    rank_ts: datetime
    search_text: str
    created_at: datetime
    updated_at: datetime
    sync_seq: int | None = None
    mentions: list[NoteMentionItem] = []

    model_config = ConfigDict(from_attributes=True)


class NoteProfileResponse(NoteResponse):
    """Note item formatted for person/institution/group profile views."""

    pass
