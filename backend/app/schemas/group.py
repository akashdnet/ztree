import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.person import PersonSummary


class GroupCreate(BaseModel):
    name: str = Field(..., min_length=1)
    kind: str = Field(default="family", pattern="^(family|political_circle|friend_gang)$")
    parent_group_id: uuid.UUID | None = None
    anchor_person_id: uuid.UUID | None = None
    division_id: int | None = None
    district_id: int | None = None
    upazila_id: int | None = None
    para_village: str | None = None
    note: str | None = None


class GroupUpdate(BaseModel):
    name: str | None = Field(None, min_length=1)
    anchor_person_id: uuid.UUID | None = None
    division_id: int | None = None
    district_id: int | None = None
    upazila_id: int | None = None
    para_village: str | None = None
    note: str | None = None


class GroupResponse(BaseModel):
    id: uuid.UUID
    name: str
    kind: str
    parent_group_id: uuid.UUID | None = None
    root_group_id: uuid.UUID
    anchor_person_id: uuid.UUID | None = None
    division_id: int | None = None
    district_id: int | None = None
    upazila_id: int | None = None
    division_name: str | None = None
    district_name: str | None = None
    upazila_name: str | None = None
    para_village: str | None = None
    note: str | None = None
    search_text: str | None = None
    created_at: datetime
    updated_at: datetime
    sync_seq: int | None = None
    member_count: int | None = None
    effective_member_count: int | None = None
    depth: int = 1

    model_config = ConfigDict(from_attributes=True)


class GroupTreeResponse(GroupResponse):
    children: list["GroupTreeResponse"] = []

    model_config = ConfigDict(from_attributes=True)


class GroupMemberCreate(BaseModel):
    person_id: uuid.UUID
    role_label: str | None = None
    note: str | None = None


class GroupMemberMoveRequest(BaseModel):
    to_group_id: uuid.UUID
    role_label: str | None = None
    note: str | None = None


class GroupMemberResponse(BaseModel):
    id: uuid.UUID
    group_id: uuid.UUID
    person_id: uuid.UUID
    root_group_id: uuid.UUID
    role_label: str | None = None
    note: str | None = None
    created_at: datetime
    updated_at: datetime
    sync_seq: int | None = None
    person: PersonSummary | None = None

    model_config = ConfigDict(from_attributes=True)
