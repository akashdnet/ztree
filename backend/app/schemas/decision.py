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


class ConflictSimulationRequest(BaseModel):
    target_id: uuid.UUID


class CrossfirePerson(BaseModel):
    person: DecisionPersonInfo
    closeness: float
    tie_to_target: float
    crossfire_score: float
    relationship_category: str  # "family" | "friend" | "business_partner" | "other"
    reason: str


class InstitutionExposure(BaseModel):
    institution_id: str
    institution_name: str
    institution_type: str
    is_owner_linked: bool
    owner_circle_members: list[DecisionPersonInfo]
    closeness_sum: float


class RetaliationRisk(BaseModel):
    score: float
    label: str  # "low" | "medium" | "high"
    influence_contribution: float
    allies_count: int
    allies_contribution: float
    leverage_score: float
    leverage_contribution: float
    payable_amount: float
    holds_power_over_circle: bool
    explanation: str


class SilverLiningOpponent(BaseModel):
    person: DecisionPersonInfo
    conflict_strength_with_target: int
    closeness_to_owner: float
    reason: str


class ConflictSimulationResponse(DecisionBaseResponse):
    target: DecisionPersonInfo
    crossfire_list: list[CrossfirePerson]
    institutional_exposure: list[InstitutionExposure]
    exposure_score: float
    retaliation_risk: RetaliationRisk
    silver_lining: list[SilverLiningOpponent]
    summary_en: str
    summary_bn: str


class AllianceSimulationRequest(BaseModel):
    target_id: uuid.UUID


class AllianceGainItem(BaseModel):
    person: DecisionPersonInfo
    tie_to_target: float
    closeness_to_owner: float
    influence_score: float
    has_business_power_edge: bool
    gain_score: float
    reason: str


class AllianceLossItem(BaseModel):
    person: DecisionPersonInfo
    target_conflict_person: DecisionPersonInfo
    is_direct_target_conflict: bool
    conflict_strength: int
    closeness_to_owner: float
    loss_score: float
    reason: str


class AllianceSimulationResponse(DecisionBaseResponse):
    target: DecisionPersonInfo
    gains: list[AllianceGainItem]
    gain_sum: float
    losses: list[AllianceLossItem]
    loss_sum: float
    net: float
    net_normalized: float
    net_label: str = "indicative only"
    summary_en: str
    summary_bn: str


class DebtorRiskItem(BaseModel):
    person: DecisionPersonInfo
    amount_owed: float
    overdue_amount: float
    overdue_ratio: float
    debts_owed_count: int
    reliability_score: float
    p_default: float
    p_chain: float
    chain_debtors: list[DecisionPersonInfo] = Field(default_factory=list)
    expected_loss: float
    risk_label: str  # "low" | "medium" | "high"
    reason: str


class PayableItem(BaseModel):
    note_id: str
    person: DecisionPersonInfo | None = None
    institution_name: str | None = None
    amount: float
    due_date: str | None = None
    days_left: int | None = None
    is_overdue: bool
    priority: str
    body_snippet: str


class FinancialRiskRadarResponse(DecisionBaseResponse):
    receivable_total: float
    payable_total: float
    overdue_receivable: float
    total_expected_loss: float
    debtors: list[DebtorRiskItem]
    payables_due_soon: list[PayableItem]
    summary_en: str
    summary_bn: str


class MediatorRequest(BaseModel):
    mode: str = "request"  # "request" | "mediate"
    target_id: uuid.UUID
    other_id: uuid.UUID | None = None


class MediatorCandidate(BaseModel):
    rank: int
    person: DecisionPersonInfo
    score: float
    closeness_to_owner: float
    tie_to_target: float
    tie_to_other: float | None = None
    influence_score: float
    reliability_score: float
    path_description: str
    recommended_approach: str
    reason: str


class MediatorResponse(DecisionBaseResponse):
    mode: str
    target: DecisionPersonInfo
    other: DecisionPersonInfo | None = None
    candidates: list[MediatorCandidate]
    excluded_count: int
    summary_en: str
    summary_bn: str



