from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from .networks import HistoricalSolanaNetwork

from .detection import (
    DetectionEvidenceSnapshot,
    DetectionResponse,
    RuleResult,
)
from .watchlists import AssociatedAlertSummary

AlertStatus = Literal["NEW", "ACKNOWLEDGED", "INVESTIGATING", "RESOLVED"]
AlertSeverity = Literal["critical", "high", "medium", "low", "info"]
SolanaNetwork = HistoricalSolanaNetwork


class AlertRecord(BaseModel):
    id: str
    evidence_fingerprint: str
    rule_id: str
    rule_version: str
    severity: AlertSeverity
    title: str
    description: str
    observed_facts: dict[str, Any]
    contextual_indicators: list[str]
    unverified_hypotheses: list[str]
    evidence_source: str
    evidence_completeness: Literal["complete", "partial", "unavailable"]
    mint_address: str
    network: SolanaNetwork
    first_seen_at: datetime
    last_seen_at: datetime
    current_status: AlertStatus
    latest_evaluation_id: str
    evidence_updated_at: datetime
    created_at: datetime
    updated_at: datetime


class AlertObservation(BaseModel):
    id: str
    evaluation_id: str
    evidence_fingerprint: str
    observed_at: datetime
    observed_facts: dict[str, Any]
    contextual_indicators: list[str]
    unverified_hypotheses: list[str]
    evidence_source: str
    evidence_completeness: Literal["complete", "partial", "unavailable"]


class AlertStatusChange(BaseModel):
    id: str
    from_status: AlertStatus | None
    to_status: AlertStatus
    changed_at: datetime
    note: str | None


class AlertDetailResponse(BaseModel):
    alert: AlertRecord
    observations: list[AlertObservation]
    status_history: list[AlertStatusChange]


class AlertListResponse(BaseModel):
    items: list[AlertRecord]
    total: int
    limit: int
    offset: int


class AlertStatusUpdateRequest(BaseModel):
    status: AlertStatus
    note: str | None = Field(default=None, max_length=500)


class DetectionEvaluationRecord(DetectionResponse):
    evaluation_id: str


class DetectionEvaluationSummary(BaseModel):
    evaluation_id: str
    mint_address: str
    network: SolanaNetwork
    rpc_host: str
    observed_at: datetime
    overall_status: Literal[
        "alerts_present",
        "no_alerts",
        "insufficient_data",
    ]
    alert_count: int
    insufficient_rule_count: int
    rule_results: list[RuleResult]
    evidence: DetectionEvidenceSnapshot


class DetectionEvaluationListResponse(BaseModel):
    items: list[DetectionEvaluationSummary]
    total: int
    limit: int
    offset: int


class EvaluationAlertCorrelation(BaseModel):
    evaluation_id: str
    alert_count: int
    items: list[AssociatedAlertSummary]
