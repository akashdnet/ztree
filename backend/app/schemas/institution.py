import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

InstitutionType = Literal[
    "bank",
    "govt_office",
    "school",
    "hospital",
    "business",
    "ngo",
    "other",
]


class InstitutionBase(BaseModel):
    name: str = Field(..., min_length=1)
    name_en: str | None = None
    type: InstitutionType
    phone: str | None = None
    address_detail: str | None = None
    division_id: int | None = None
    district_id: int | None = None
    upazila_id: int | None = None
    para_village: str | None = None
    note: str | None = None


class InstitutionCreate(InstitutionBase):
    id: uuid.UUID | None = None


class InstitutionUpdate(BaseModel):
    name: str | None = Field(None, min_length=1)
    name_en: str | None = None
    type: InstitutionType | None = None
    phone: str | None = None
    address_detail: str | None = None
    division_id: int | None = None
    district_id: int | None = None
    upazila_id: int | None = None
    para_village: str | None = None
    note: str | None = None


class InstitutionResponse(InstitutionBase):
    id: uuid.UUID
    division_name: str | None = None
    district_name: str | None = None
    upazila_name: str | None = None
    created_at: datetime
    updated_at: datetime
    sync_seq: int

    model_config = ConfigDict(from_attributes=True)


class PersonInstitutionBase(BaseModel):
    person_id: uuid.UUID
    institution_id: uuid.UUID
    designation: str | None = None
    is_current: bool = True
    joined_year: int | None = Field(None, ge=1900, le=2100)
    left_year: int | None = Field(None, ge=1900, le=2100)
    note: str | None = None


class PersonInstitutionCreate(PersonInstitutionBase):
    id: uuid.UUID | None = None

    @model_validator(mode="after")
    def validate_years_and_current(self) -> "PersonInstitutionCreate":
        if self.is_current and self.left_year is not None:
            raise ValueError("Current institution affiliation cannot have a left_year")
        if (
            self.joined_year is not None
            and self.left_year is not None
            and self.left_year < self.joined_year
        ):
            raise ValueError("left_year must be greater than or equal to joined_year")
        return self


class PersonInstitutionUpdate(BaseModel):
    designation: str | None = None
    is_current: bool | None = None
    joined_year: int | None = Field(None, ge=1900, le=2100)
    left_year: int | None = Field(None, ge=1900, le=2100)
    note: str | None = None

    @model_validator(mode="after")
    def validate_years_and_current(self) -> "PersonInstitutionUpdate":
        if self.is_current is True and self.left_year is not None:
            raise ValueError("Current institution affiliation cannot have a left_year")
        if (
            self.joined_year is not None
            and self.left_year is not None
            and self.left_year < self.joined_year
        ):
            raise ValueError("left_year must be greater than or equal to joined_year")
        return self


class PersonInstitutionResponse(BaseModel):
    id: uuid.UUID
    person_id: uuid.UUID
    institution_id: uuid.UUID
    designation: str | None = None
    is_current: bool = True
    joined_year: int | None = None
    left_year: int | None = None
    note: str | None = None
    person_name: str | None = None
    institution_name: str | None = None
    created_at: datetime
    updated_at: datetime
    sync_seq: int

    model_config = ConfigDict(from_attributes=True)


class InstitutionPersonItem(BaseModel):
    id: uuid.UUID
    person_id: uuid.UUID
    full_name: str
    surname: str | None = None
    nickname: str | None = None
    designation: str | None = None
    is_current: bool = True
    joined_year: int | None = None
    left_year: int | None = None
    note: str | None = None
    photo_key: str | None = None
    photo_thumb_key: str | None = None
    photo_url: str | None = None
    photo_thumb_url: str | None = None

    model_config = ConfigDict(from_attributes=True)


class InstitutionPeopleResponse(BaseModel):
    institution_id: uuid.UUID
    current: list[InstitutionPersonItem] = []
    former: list[InstitutionPersonItem] = []
    total: int = 0

    model_config = ConfigDict(from_attributes=True)
