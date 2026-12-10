from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

IntelligenceSubjectType = Literal["mint", "wallet"]
IntelligenceNetwork = Literal["mainnet-beta"]
IntelligenceFindingsCategory = Literal[
    "token_authority",
    "token_control",
    "token_metadata",
    "token_extension",
    "holder_concentration",
    "liquidity",
    "insider_network",
    "address_reputation",
    "malicious_activity",
    "phishing",
    "sanctions",
    "program_reputation",
    "provider_context",
]
class IntelligenceSubject(BaseModel):
    subject_type: IntelligenceSubjectType
    address: str
    network: IntelligenceNetwork


class IntelligenceProviderAttribution(BaseModel):
    provider_id: str
    provider_name: str
    attribution_url: str
    documentation_url: str


class IntelligenceFinding(BaseModel):
    category: IntelligenceFindingsCategory
    code: str
    label: str
    description: str
    severity: Literal["critical", "high", "medium", "low", "info"] | None = None
    value: Any
    claim_type: Literal["third_party_claim"] = "third_party_claim"
    confidence: Literal["provider_asserted"] = "provider_asserted"
    source_pointer: str
    observed_at: datetime | None = None


class IntelligenceCoverage(BaseModel):
    checked_fields: list[str] = Field(default_factory=list)
    unavailable_fields: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)


class ProviderIntelligenceResult(BaseModel):
    provider: IntelligenceProviderAttribution
    status: Literal["complete", "partial", "unavailable"]
    retrieved_at: datetime
    provider_observed_at: datetime | None
    freshness: Literal["fresh", "stale", "unknown"]
    response_hash: str
    source_record_id: str | None = None
    provider_risk_score: float | None = None
    risk_score_scale: str | None = None
    provider_code: str
    provider_message: str | None = None
    findings: list[IntelligenceFinding] = Field(default_factory=list)
    coverage: IntelligenceCoverage
    warnings: list[str] = Field(default_factory=list)


class ThreatIntelligenceLookupResponse(BaseModel):
    lookup_id: str
    requested_at: datetime
    completed_at: datetime
    subject: IntelligenceSubject
    status: Literal["complete", "partial", "unavailable"]
    providers: list[ProviderIntelligenceResult]
    verdict: Literal["no_automatic_verdict"] = "no_automatic_verdict"


class IntelligenceErrorDetail(BaseModel):
    code: str
    status_code: int
    provider_code: str | None
    provider_message: str | None


class IntelligenceHistorySummary(BaseModel):
    lookup_id: str
    subject_type: IntelligenceSubjectType
    subject_address: str
    network: IntelligenceNetwork
    provider_id: str
    provider_name: str
    status: Literal["complete", "partial", "unavailable"]
    requested_at: datetime
    completed_at: datetime
    findings_count: int
    provider_code: str | None
    provider_message: str | None
    error_code: str | None


class IntelligenceHistoryListResponse(BaseModel):
    items: list[IntelligenceHistorySummary]
    total: int
    limit: int
    offset: int


class IntelligenceLookupDetailResponse(BaseModel):
    summary: IntelligenceHistorySummary
    result: ThreatIntelligenceLookupResponse | None
    error: IntelligenceErrorDetail | None
