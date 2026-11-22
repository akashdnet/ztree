"""Pydantic schemas for Decision Engine (§13)."""

from typing import Any
import uuid
from pydantic import BaseModel, Field


class DecisionPersonInfo(BaseModel):
    id: str
    full_name: str
    occupation: str | None = None
    photo_thumb_url: str | None = None
    is_ego: bool = False


class DecisionBaseResponse(BaseModel):
    is_estimate: bool = True
    generated_at: str
    highlight_node_ids: list[str] = Field(default_factory=list)
