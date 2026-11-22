"""Schemas for Suggestions and Link Prediction (§11)."""

from typing import Any
import uuid
from pydantic import BaseModel, Field


class SuggestionReason(BaseModel):
    code: str
    label_bn: str
    label_en: str
    weight: float
    evidence: dict[str, Any] | None = None


class SuggestionEnvelope(BaseModel):
    key: str
    kind: str
    score: float
    confidence: float
    subject: dict[str, Any]
    candidate: dict[str, Any]
    reasons: list[SuggestionReason]
    dismissible: bool = True
    dismissal_id: str | None = None


class SuggestionListResponse(BaseModel):
    items: list[SuggestionEnvelope]
    total: int


class DismissRequest(BaseModel):
    kind: str
    key: str
    payload: dict[str, Any] | None = None


class DismissResponse(BaseModel):
    id: str
    kind: str
    key: str
    dismissed: bool = True
