import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, model_validator

GroupLinkType = Literal[
    "in_laws",
    "maternal",
    "paternal_branch",
    "branch",
    "other",
]

LINK_TYPE_LABELS: dict[str, dict[str, str]] = {
    "in_laws": {"bn": "শ্বশুরবাড়ি", "en": "In-laws"},
    "maternal": {"bn": "মামাবাড়ি", "en": "Maternal"},
    "paternal_branch": {"bn": "বংশের শাখা", "en": "Paternal Branch"},
    "branch": {"bn": "শাখা", "en": "Branch"},
    "other": {"bn": "অন্যান্য", "en": "Other"},
}


class GroupLinkBase(BaseModel):
    from_group_id: uuid.UUID
    to_group_id: uuid.UUID
    link_type: GroupLinkType
    note: str | None = None


class GroupLinkCreate(GroupLinkBase):
    id: uuid.UUID | None = None

    @model_validator(mode="after")
    def validate_distinct_groups(self) -> "GroupLinkCreate":
        if self.from_group_id == self.to_group_id:
            raise ValueError("from_group_id and to_group_id must be different")
        return self


class GroupLinkUpdate(BaseModel):
    link_type: GroupLinkType | None = None
    note: str | None = None


class GroupLinkResponse(GroupLinkBase):
    id: uuid.UUID
    label_bn: str
    label_en: str
    from_group_name: str | None = None
    to_group_name: str | None = None
    created_at: datetime
    updated_at: datetime
    sync_seq: int

    model_config = ConfigDict(from_attributes=True)
