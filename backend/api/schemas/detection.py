from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

from watchtower.addresses import normalize_solana_mint_address


class DetectionRequest(BaseModel):
    mint_address: str = Field(min_length=32, max_length=44)

    @field_validator("mint_address", mode="before")
    @classmethod
    def strip_address(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("mint_address")
    @classmethod
    def validate_address(cls, value: str) -> str:
        return normalize_solana_mint_address(value)


class RuleResult(BaseModel):
    rule_id: str
    version: str
    title: str
    status: Literal[
        "alert",
        "clear",
        "insufficient_data",
        "not_evaluated",
        "stale",
    ]
    summary: str
    evidence_completeness: Literal["complete", "partial", "unavailable"]


class DetectionAlert(BaseModel):
    alert_id: str
    rule_id: str
    rule_version: str
    severity: Literal["critical", "high", "medium", "low", "info"]
    title: str
    description: str
    observed_facts: dict[str, Any]
    contextual_indicators: list[str]
    unverified_hypotheses: list[str] = Field(default_factory=list)
    evidence_source: str
    evidence_completeness: Literal["complete", "partial", "unavailable"]
    mint_address: str
    network: Literal["devnet", "mainnet-beta", "testnet", "custom"]
    observed_at: datetime
    verdict: Literal["no_automatic_verdict"] = "no_automatic_verdict"


class DetectionEvidenceSnapshot(BaseModel):
    mint_available: bool
    holder_analysis_available: bool
    market_data_available: bool
    holder_coverage: Literal["partial", "unavailable"]
    market_network_matches: bool
    data_warnings: list[str]


class DetectionResponse(BaseModel):
    mint_address: str
    network: Literal["devnet", "mainnet-beta", "testnet", "custom"]
    rpc_host: str
    observed_at: datetime
    overall_status: Literal[
        "alerts_present",
        "no_alerts",
        "insufficient_data",
    ]
    alerts: list[DetectionAlert]
    rule_results: list[RuleResult]
    evidence: DetectionEvidenceSnapshot
    deduplicated_alert_count: int = 0
    verdict: Literal["no_automatic_verdict"] = "no_automatic_verdict"
