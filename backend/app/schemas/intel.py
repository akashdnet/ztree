"""Pydantic schemas for Intel, Alerts, Behavioral Metrics, and Dossier (§12)."""

from typing import Any
from pydantic import BaseModel, Field


class AlertPersonInfo(BaseModel):
    id: str
    full_name: str
    occupation: str | None = None
    photo_thumb_url: str | None = None
    is_ego: bool = False


class DoubleAgentAlert(BaseModel):
    key: str
    person_x: AlertPersonInfo
    person_a: AlertPersonInfo
    person_b: AlertPersonInfo
    strength_a: int
    strength_b: int
    conflict_strength: int
    severity: str  # "high" | "medium"
    severity_score: float
    is_owner_involved: bool


class OpponentNeighbor(BaseModel):
    person: AlertPersonInfo
    closeness: float
    strength: int
    contribution: float


class OpponentCircleRiskAlert(BaseModel):
    key: str
    opponent: AlertPersonInfo
    conflict_strength: int
    total_risk: float
    infiltrated_neighbors: list[OpponentNeighbor]


class AlertsResponse(BaseModel):
    double_agents: list[DoubleAgentAlert]
    opponent_risks: list[OpponentCircleRiskAlert]
    total_alerts: int
