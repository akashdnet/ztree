import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class PersonBase(BaseModel):
    full_name: str = Field(..., min_length=1)
    surname: str | None = None
    nickname: str | None = None
    gender: str = "unknown"
    phones: list[str] = []
    occupation: str | None = None
    birth_year: int | None = Field(None, ge=1900, le=2100)
    address_detail: str | None = None
    division_id: int | None = None
    district_id: int | None = None
    upazila_id: int | None = None
    para_village: str | None = None
    social_profiles: Any = Field(default_factory=list)


class PersonCreate(PersonBase):
    id: uuid.UUID | None = None
    is_self: bool = False


class PersonUpdate(BaseModel):
    full_name: str | None = None
    surname: str | None = None
    nickname: str | None = None
    gender: str | None = None
    phones: list[str] | None = None
    occupation: str | None = None
    birth_year: int | None = Field(None, ge=1900, le=2100)
    address_detail: str | None = None
    division_id: int | None = None
    district_id: int | None = None
    upazila_id: int | None = None
    para_village: str | None = None
    social_profiles: Any = None


class PersonResponse(PersonBase):
    id: uuid.UUID
    is_self: bool
    photo_key: str | None = None
    photo_thumb_key: str | None = None
    photo_url: str | None = None
    photo_thumb_url: str | None = None
    division_name: str | None = None
    district_name: str | None = None
    upazila_name: str | None = None
    created_at: datetime
    updated_at: datetime
    sync_seq: int

    model_config = ConfigDict(from_attributes=True)


class PersonSummary(BaseModel):
    id: uuid.UUID
    full_name: str
    surname: str | None = None
    nickname: str | None = None
    gender: str = "unknown"
    occupation: str | None = None
    is_self: bool = False
    photo_key: str | None = None
    photo_thumb_key: str | None = None
    photo_url: str | None = None
    photo_thumb_url: str | None = None

    model_config = ConfigDict(from_attributes=True)


class QuickAddRequest(BaseModel):
    full_name: str = Field(..., min_length=1)
    phone: str | None = None
    occupation: str | None = None
    upazila_id: int | None = None
    para_village: str | None = None
    # Relationship / institution / group stubs for Phase 4
    rel_target_id: uuid.UUID | None = None
    rel_type_code: str | None = None
    institution_id: uuid.UUID | None = None
    group_id: uuid.UUID | None = None


class SetSelfResponse(BaseModel):
    previous_self_id: uuid.UUID | None
    new_self_id: uuid.UUID


class DuplicateCheckRequest(BaseModel):
    full_name: str
    phones: list[str] = []
    upazila_id: int | None = None
    para_village: str | None = None
    birth_year: int | None = None


class DuplicateCandidate(BaseModel):
    person: PersonResponse
    score: float
    reasons: list[dict[str, Any]]


class BulkImportRowPreview(BaseModel):
    row_index: int
    raw_data: dict[str, Any]
    parsed_data: dict[str, Any] | None = None
    is_valid: bool
    errors: list[str] = []
    warnings: list[str] = []
    duplicate_candidates: list[DuplicateCandidate] = []


class BulkImportPreviewResponse(BaseModel):
    total_rows: int
    valid_count: int
    invalid_count: int
    rows: list[BulkImportRowPreview]


class BulkImportCommitItem(BaseModel):
    row_index: int
    action: str = Field("create", pattern="^(create|skip|merge)$")
    merge_target_id: uuid.UUID | None = None
    parsed_data: dict[str, Any]


class BulkImportCommitRequest(BaseModel):
    items: list[BulkImportCommitItem]


class BulkImportCommitResponse(BaseModel):
    created_count: int
    merged_count: int
    skipped_count: int
    created_ids: list[uuid.UUID]
