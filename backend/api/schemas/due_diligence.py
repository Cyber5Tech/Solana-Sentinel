from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from watchtower.addresses import normalize_solana_mint_address

from .networks import HistoricalSolanaNetwork, SupportedSolanaNetwork
from .watchlists import AssociatedAlertSummary

SolanaNetwork = HistoricalSolanaNetwork
ConfidenceLevel = Literal["low", "medium", "high"]
CollectionStatus = Literal["complete", "partial", "unavailable"]
DDSourceStatus = Literal["available", "partial", "unavailable", "not_evaluated"]


class DueDiligenceRequest(BaseModel):
    """Explicit request for one immutable token due-diligence report."""

    model_config = ConfigDict(extra="forbid")

    mint_address: str = Field(
        min_length=32,
        max_length=44,
        examples=["DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"],
    )
    network: SupportedSolanaNetwork = "mainnet-beta"

    @field_validator("mint_address", mode="before")
    @classmethod
    def strip_address(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("mint_address")
    @classmethod
    def validate_address(cls, value: str) -> str:
        return normalize_solana_mint_address(value)


class DueDiligenceClaim(BaseModel):
    model_config = ConfigDict(extra="forbid")

    claim: str = Field(min_length=1, max_length=2_000)
    evidence_ids: list[str] = Field(min_length=1, max_length=24)


class DueDiligenceEvidenceGap(BaseModel):
    model_config = ConfigDict(extra="forbid")

    description: str = Field(min_length=1, max_length=2_000)
    evidence_ids: list[str] = Field(default_factory=list, max_length=24)


class DueDiligenceRecommendedStep(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action: str = Field(min_length=1, max_length=1_000)
    rationale: str = Field(min_length=1, max_length=2_000)
    evidence_ids: list[str] = Field(default_factory=list, max_length=24)


class DueDiligenceConfidenceAssessment(BaseModel):
    model_config = ConfigDict(extra="forbid")

    level: ConfidenceLevel
    rationale: str = Field(min_length=1, max_length=2_000)
    evidence_ids: list[str] = Field(min_length=1, max_length=24)


class DueDiligenceDraft(BaseModel):
    """Strict provider-owned section of a due-diligence report."""

    model_config = ConfigDict(extra="forbid")

    investigation_summary: str = Field(min_length=1, max_length=4_000)
    summary_evidence_ids: list[str] = Field(min_length=1, max_length=24)
    market_overview: list[DueDiligenceClaim] = Field(max_length=20)
    liquidity_and_trading: list[DueDiligenceClaim] = Field(max_length=20)
    onchain_observations: list[DueDiligenceClaim] = Field(max_length=20)
    holder_concentration: list[DueDiligenceClaim] = Field(max_length=20)
    watchtower_findings: list[DueDiligenceClaim] = Field(max_length=20)
    third_party_observations: list[DueDiligenceClaim] = Field(max_length=12)
    cross_source_analysis: list[DueDiligenceClaim] = Field(max_length=20)
    risk_considerations: list[DueDiligenceClaim] = Field(max_length=20)
    evidence_gaps: list[DueDiligenceEvidenceGap] = Field(max_length=30)
    recommended_follow_up: list[DueDiligenceRecommendedStep] = Field(
        max_length=20
    )
    confidence_assessment: DueDiligenceConfidenceAssessment
    limitations: list[str] = Field(max_length=24)


class DueDiligenceEvidenceItem(BaseModel):
    """One bounded, normalized observation used by the agent."""

    evidence_id: str
    category: Literal[
        "token_identity",
        "coingecko_token",
        "coingecko_liquidity",
        "coingecko_trading",
        "coingecko_pool",
        "solana_mint",
        "holder_coverage",
        "holder_owner",
        "watchtower_rule",
        "watchtower_alert",
        "persistent_alert",
        "third_party_intelligence",
    ]
    source: str
    retrieved_at: datetime
    network: SolanaNetwork
    rpc_host: str | None = None
    slot: int | None = None
    pool_context: dict[str, Any] | None = None
    data: dict[str, Any]


class DueDiligenceSourceStatus(BaseModel):
    source: Literal[
        "coingecko_onchain",
        "solana_rpc",
        "holder_analysis",
        "watchtower_detection",
        "persistent_alerts",
        "third_party_intelligence",
    ]
    status: DDSourceStatus
    observed_at: datetime | None = None
    network: SolanaNetwork | None = None
    warnings: list[str] = Field(default_factory=list)


class DueDiligenceCollection(BaseModel):
    status: CollectionStatus
    is_comprehensive: Literal[False] = False
    market_freshness_seconds: int | None = None
    sources: list[DueDiligenceSourceStatus]
    warnings: list[str] = Field(default_factory=list)


class DueDiligenceTokenIdentity(BaseModel):
    mint_address: str
    network: SolanaNetwork
    name: str | None = None
    symbol: str | None = None
    decimals: int | None = None
    coingecko_coin_id: str | None = None
    token_program: Literal["spl-token", "token-2022"] | None = None


class TokenDueDiligenceReport(BaseModel):
    due_diligence_id: str
    report_version: Literal["1.0"] = "1.0"
    mint_address: str
    network: SolanaNetwork
    provider: str
    model: str
    status: Literal["completed"] = "completed"
    created_at: datetime
    identity: DueDiligenceTokenIdentity
    evaluation_id: str
    correlated_alerts: list[AssociatedAlertSummary] = Field(
        default_factory=list
    )
    collection: DueDiligenceCollection
    evidence_items: list[DueDiligenceEvidenceItem]
    investigation_summary: str
    summary_evidence_ids: list[str]
    market_overview: list[DueDiligenceClaim]
    liquidity_and_trading: list[DueDiligenceClaim]
    onchain_observations: list[DueDiligenceClaim]
    holder_concentration: list[DueDiligenceClaim]
    watchtower_findings: list[DueDiligenceClaim]
    third_party_observations: list[DueDiligenceClaim]
    cross_source_analysis: list[DueDiligenceClaim]
    risk_considerations: list[DueDiligenceClaim]
    evidence_gaps: list[DueDiligenceEvidenceGap]
    recommended_follow_up: list[DueDiligenceRecommendedStep]
    confidence_assessment: DueDiligenceConfidenceAssessment
    referenced_evidence_ids: list[str]
    limitations: list[str]
    verdict: Literal["no_automatic_verdict"] = "no_automatic_verdict"


class DueDiligenceSummary(BaseModel):
    due_diligence_id: str
    mint_address: str
    network: SolanaNetwork
    provider: str
    model: str
    created_at: datetime
    collection_status: CollectionStatus
    confidence_level: ConfidenceLevel
    investigation_summary: str


class DueDiligenceListResponse(BaseModel):
    items: list[DueDiligenceSummary]
    total: int
    limit: int
    offset: int
