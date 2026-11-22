"""Pydantic schemas for Intel, Alerts, Behavioral Metrics, and Dossier (§12)."""

import uuid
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


class AutoClusterAlert(BaseModel):
    key: str
    community_id: int
    size: int
    members: list[AlertPersonInfo]
    suggested_name: str
    suggested_kind: str
    coverage_ratio: float


class StressClusterEdge(BaseModel):
    source: str
    target: str
    category: str
    status: str
    strength: int


class StressClusterItem(BaseModel):
    key: str
    size: int
    severity: int
    urgent_unresolved_count: int
    negative_notes_count: int
    members: list[AlertPersonInfo]
    edges: list[StressClusterEdge]


class StressClusterResponse(BaseModel):
    clusters: list[StressClusterItem]
    total_clusters: int


class DuplicatePairReason(BaseModel):
    code: str
    label: str
    detail: str | None = None


class DuplicateCandidatePair(BaseModel):
    key: str
    person_a: AlertPersonInfo
    person_b: AlertPersonInfo
    score: float
    reasons: list[DuplicatePairReason]


class DuplicateCandidatesResponse(BaseModel):
    items: list[DuplicateCandidatePair]
    total: int


class MergeRequest(BaseModel):
    secondary_id: uuid.UUID


class MergeResponse(BaseModel):
    primary_id: uuid.UUID
    secondary_id: uuid.UUID
    status: str = "merged"
    message: str


class MetricItem(BaseModel):
    value: float | None = None
    label: str | None = None
    n: int
    confidence: str  # "low" | "medium" | "high"
    explanation: str
    evidence: list[dict[str, Any]] = Field(default_factory=list)


class PersonBehavioralMetricsResponse(BaseModel):
    person_id: uuid.UUID
    reliability: MetricItem
    loyalty_volatility: MetricItem
    conflict_proneness: MetricItem
    unstable_triangles: MetricItem
    defection_signal: MetricItem
    influence_velocity: MetricItem


class AlertsResponse(BaseModel):
    double_agents: list[DoubleAgentAlert]
    opponent_risks: list[OpponentCircleRiskAlert]
    auto_clusters: list[AutoClusterAlert] = Field(default_factory=list)
    total_alerts: int
