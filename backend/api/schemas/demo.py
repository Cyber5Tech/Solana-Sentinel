from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel

from .networks import SupportedSolanaNetwork


class DemoAlertSummary(BaseModel):
    alert_id: str
    rule_id: str
    rule_version: str
    severity: Literal["critical", "high", "medium", "low", "info"]
    title: str
    description: str
    current_status: Literal[
        "NEW",
        "ACKNOWLEDGED",
        "INVESTIGATING",
        "RESOLVED",
    ]
    evidence_completeness: Literal["complete", "partial", "unavailable"]
    observed_facts: dict[str, Any]
    first_seen_at: datetime
    last_seen_at: datetime
    latest_evaluation_id: str


class DemoEvaluationSummary(BaseModel):
    evaluation_id: str
    overall_status: Literal[
        "alerts_present",
        "no_alerts",
        "insufficient_data",
    ]
    alert_count: int
    insufficient_rule_count: int
    observed_at: datetime


class DemoInvestigationSummary(BaseModel):
    investigation_id: str
    source_type: Literal["alert", "evaluation"]
    source_id: str
    provider: str
    model: str
    confidence_level: Literal["low", "medium", "high"]
    investigation_summary: str
    created_at: datetime


class DemoWatchlistTargetSummary(BaseModel):
    watchlist_id: str
    watchlist_name: str
    target_id: str
    active: bool
    latest_scan_at: datetime | None


class DemoTokenSummary(BaseModel):
    mint_address: str
    network: SupportedSolanaNetwork
    label: str


class DemoSummaryCounts(BaseModel):
    alerts: int
    evaluations: int
    investigations: int
    watchlist_targets: int


class DemoSummaryResponse(BaseModel):
    generated_at: datetime
    token: DemoTokenSummary
    counts: DemoSummaryCounts
    latest_alert: DemoAlertSummary | None
    latest_evaluation: DemoEvaluationSummary | None
    latest_investigation: DemoInvestigationSummary | None
    watchlist_target: DemoWatchlistTargetSummary | None
    safety_notice: str
