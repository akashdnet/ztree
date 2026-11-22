import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.person import PersonSummary


class RelationshipCreate(BaseModel):
    id: uuid.UUID | None = None
    person_x_id: uuid.UUID | None = None
    person_y_id: uuid.UUID | None = None
    person_a_id: uuid.UUID | None = None
    person_b_id: uuid.UUID | None = None
    type_code_x_to_y: str | None = None
    type_code: str | None = None
    strength: int = Field(default=3, ge=1, le=5)
    status: str = Field(default="active", pattern="^(active|strained|ended)$")
    custom_label: str | None = None
    note: str | None = None
    since_year: int | None = Field(None, ge=1900, le=2100)

    @model_validator(mode="before")
    @classmethod
    def resolve_aliases(cls, data: dict) -> dict:
        if isinstance(data, dict):
            if not data.get("person_x_id") and data.get("person_a_id"):
                data["person_x_id"] = data["person_a_id"]
            if not data.get("person_y_id") and data.get("person_b_id"):
                data["person_y_id"] = data["person_b_id"]
            if not data.get("type_code_x_to_y") and data.get("type_code"):
                data["type_code_x_to_y"] = data["type_code"]
        return data

    @model_validator(mode="after")
    def check_required(self) -> "RelationshipCreate":
        if self.person_x_id is None:
            raise ValueError("person_x_id is required")
        if self.person_y_id is None:
            raise ValueError("person_y_id is required")
        if not self.type_code_x_to_y:
            raise ValueError("type_code_x_to_y or type_code is required")
        return self


class RelationshipUpdate(BaseModel):
    strength: int | None = Field(None, ge=1, le=5)
    status: str | None = Field(None, pattern="^(active|strained|ended)$")
    custom_label: str | None = None
    note: str | None = None
    since_year: int | None = Field(None, ge=1900, le=2100)


class RelationshipHistoryResponse(BaseModel):
    id: int
    relationship_id: uuid.UUID
    at: datetime
    field: str
    old_value: str | None = None
    new_value: str | None = None

    model_config = ConfigDict(from_attributes=True)


class RelationshipResponse(BaseModel):
    id: uuid.UUID
    person_a_id: uuid.UUID
    person_b_id: uuid.UUID
    type_code: str
    category: str
    strength: int
    status: str
    custom_label: str | None = None
    note: str | None = None
    since_year: int | None = None
    search_text: str | None = None
    created_at: datetime
    updated_at: datetime
    sync_seq: int | None = None

    # Perspective fields (§8.3)
    other_person: PersonSummary | None = None
    my_role: str | None = None
    their_role: str | None = None
    my_role_label_bn: str | None = None
    my_role_label_en: str | None = None
    their_role_label_bn: str | None = None
    their_role_label_en: str | None = None

    model_config = ConfigDict(from_attributes=True)
