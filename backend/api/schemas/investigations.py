from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .networks import HistoricalSolanaNetwork

SourceType = Literal["alert", "evaluation"]
SolanaNetwork = HistoricalSolanaNetwork
InvestigationStatus = Literal["completed"]
ConfidenceLevel = Literal["low", "medium", "high"]


class InvestigationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    alert_id: str | None = Field(
        default=None,
        min_length=32,
        max_length=32,
        pattern=r"^[a-f0-9]{32}$",
    )
    evaluation_id: str | None = Field(
        default=None,
        min_length=32,
        max_length=32,
        pattern=r"^[a-f0-9]{32}$",
    )

    @model_validator(mode="after")
    def require_exactly_one_source(self) -> "InvestigationRequest":
        if (self.alert_id is None) == (self.evaluation_id is None):
            raise ValueError(
                "Provide exactly one of alert_id or evaluation_id."
            )
        return self


class EvidenceClaim(BaseModel):
    model_config = ConfigDict(extra="forbid")

    claim: str = Field(min_length=1, max_length=2_000)
    evidence_ids: list[str] = Field(min_length=1, max_length=16)


class AnalyticalClaim(BaseModel):
    model_config = ConfigDict(extra="forbid")

    claim: str = Field(min_length=1, max_length=2_000)
    evidence_ids: list[str] = Field(min_length=1, max_length=16)


class EvidenceGap(BaseModel):
    model_config = ConfigDict(extra="forbid")

    description: str = Field(min_length=1, max_length=2_000)
    evidence_ids: list[str] = Field(default_factory=list, max_length=16)


class RecommendedStep(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action: str = Field(min_length=1, max_length=1_000)
    rationale: str = Field(min_length=1, max_length=2_000)
    evidence_ids: list[str] = Field(default_factory=list, max_length=16)


class ConfidenceAssessment(BaseModel):
    model_config = ConfigDict(extra="forbid")

    level: ConfidenceLevel
    rationale: str = Field(min_length=1, max_length=2_000)
    evidence_ids: list[str] = Field(min_length=1, max_length=16)


class InvestigationDraft(BaseModel):
    """Strict provider-owned portion of an investigation report."""

    model_config = ConfigDict(extra="forbid")

    investigation_summary: str = Field(min_length=1, max_length=4_000)
    summary_evidence_ids: list[str] = Field(min_length=1, max_length=16)
    verified_observations: list[EvidenceClaim] = Field(max_length=30)
    analysis: list[AnalyticalClaim] = Field(max_length=30)
    evidence_gaps: list[EvidenceGap] = Field(max_length=30)
    recommended_steps: list[RecommendedStep] = Field(max_length=20)
    confidence_assessment: ConfidenceAssessment
    limitations: list[str] = Field(max_length=20)


class InvestigationReport(BaseModel):
    investigation_id: str
    source_type: SourceType
    source_id: str
    mint_address: str
    network: SolanaNetwork
    provider: str
    model: str
    status: InvestigationStatus
    created_at: datetime
    investigation_summary: str
    summary_evidence_ids: list[str]
    verified_observations: list[EvidenceClaim]
    analysis: list[AnalyticalClaim]
    evidence_gaps: list[EvidenceGap]
    recommended_steps: list[RecommendedStep]
    confidence_assessment: ConfidenceAssessment
    referenced_evidence_ids: list[str]
    limitations: list[str]


class InvestigationSummary(BaseModel):
    investigation_id: str
    source_type: SourceType
    source_id: str
    mint_address: str
    network: SolanaNetwork
    provider: str
    model: str
    status: InvestigationStatus
    created_at: datetime
    investigation_summary: str
    confidence_level: ConfidenceLevel


class InvestigationListResponse(BaseModel):
    items: list[InvestigationSummary]
    total: int
    limit: int
    offset: int
