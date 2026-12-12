from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from .networks import HistoricalSolanaNetwork, SupportedSolanaNetwork

TargetType = Literal["wallet", "mint", "program"]
WatchlistNetwork = HistoricalSolanaNetwork
ScanStatus = Literal["complete", "partial", "failed"]
EvidenceCompleteness = Literal["complete", "partial", "unavailable"]


class WatchlistCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    description: str | None = Field(default=None, max_length=500)

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Watchlist name must not be blank.")
        return stripped

    @field_validator("description")
    @classmethod
    def strip_description(cls, value: str | None) -> str | None:
        return value.strip() if value and value.strip() else None


class WatchlistUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    description: str | None = Field(default=None, max_length=500)

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        if not stripped:
            raise ValueError("Watchlist name must not be blank.")
        return stripped

    @field_validator("description")
    @classmethod
    def strip_description(cls, value: str | None) -> str | None:
        return value.strip() if value and value.strip() else None

    @model_validator(mode="after")
    def require_update(self) -> "WatchlistUpdateRequest":
        if not self.model_fields_set:
            raise ValueError("At least one watchlist field must be provided.")
        return self


class WatchlistTargetCreateRequest(BaseModel):
    address: str = Field(min_length=32, max_length=44)
    target_type: TargetType
    network: SupportedSolanaNetwork = "mainnet-beta"
    label: str | None = Field(default=None, max_length=100)
    description: str | None = Field(default=None, max_length=500)

    @field_validator("address")
    @classmethod
    def strip_address(cls, value: str) -> str:
        return value.strip()

    @field_validator("label", "description")
    @classmethod
    def strip_optional_text(cls, value: str | None) -> str | None:
        return value.strip() if value and value.strip() else None


class WatchlistTargetUpdateRequest(BaseModel):
    label: str | None = Field(default=None, max_length=100)
    description: str | None = Field(default=None, max_length=500)
    active: bool | None = None

    @field_validator("label", "description")
    @classmethod
    def strip_optional_text(cls, value: str | None) -> str | None:
        return value.strip() if value and value.strip() else None

    @model_validator(mode="after")
    def require_update(self) -> "WatchlistTargetUpdateRequest":
        if not self.model_fields_set:
            raise ValueError("At least one target field must be provided.")
        return self


class WatchlistTargetRecord(BaseModel):
    id: str
    watchlist_id: str
    address: str
    target_type: TargetType
    network: WatchlistNetwork
    label: str | None
    description: str | None
    active: bool
    created_at: datetime
    updated_at: datetime
    latest_scan_at: datetime | None
    latest_scan_status: ScanStatus | None
    latest_evidence_completeness: EvidenceCompleteness | None
    last_successful_scan_at: datetime | None = None
    last_failure_at: datetime | None = None
    last_failure_code: str | None = None
    next_scheduled_scan_at: datetime | None = None
    monitoring_state: Literal[
        "active",
        "paused",
        "never_scanned",
        "stale",
        "scan_in_progress",
        "network_mismatch",
        "monitoring_disabled",
    ] = "never_scanned"


class WatchlistSummary(BaseModel):
    id: str
    name: str
    description: str | None
    created_at: datetime
    updated_at: datetime
    target_count: int
    active_target_count: int
    last_scan_at: datetime | None


class WatchlistDetailResponse(WatchlistSummary):
    targets: list[WatchlistTargetRecord]


class WatchlistListResponse(BaseModel):
    items: list[WatchlistSummary]
    total: int


class AssociatedAlertSummary(BaseModel):
    alert_id: str
    rule_id: str
    rule_version: str
    severity: Literal["critical", "high", "medium", "low", "info"]
    current_status: Literal[
        "NEW",
        "ACKNOWLEDGED",
        "INVESTIGATING",
        "RESOLVED",
    ]
    first_seen_at: datetime
    last_seen_at: datetime


class WatchTargetSnapshotRecord(BaseModel):
    id: str
    target_id: str
    network: WatchlistNetwork | None = None
    detection_evaluation_id: str | None = None
    scanned_at: datetime
    observed_state: dict[str, Any]
    snapshot_hash: str
    evidence_provenance: dict[str, Any]
    scan_status: ScanStatus
    evidence_completeness: EvidenceCompleteness
    warnings: list[str]
    associated_alerts: list[AssociatedAlertSummary] = Field(
        default_factory=list
    )


class WatchEventRecord(BaseModel):
    id: str
    target_id: str
    snapshot_id: str
    event_type: Literal["initial_observation", "state_changed"]
    previous_state: dict[str, Any]
    current_state: dict[str, Any]
    observed_at: datetime
    evidence_provenance: dict[str, Any]


class WatchTargetScanResponse(BaseModel):
    target: WatchlistTargetRecord
    snapshot: WatchTargetSnapshotRecord
    events: list[WatchEventRecord]


class WatchTargetSnapshotListResponse(BaseModel):
    items: list[WatchTargetSnapshotRecord]
    total: int
    limit: int
    offset: int


class WatchEventListResponse(BaseModel):
    items: list[WatchEventRecord]
    total: int
    limit: int
    offset: int


class WatchlistMonitorUpdateRequest(BaseModel):
    enabled: bool | None = None
    poll_interval_seconds: int | None = Field(default=None, ge=30, le=3600)

    @model_validator(mode="after")
    def require_update(self) -> "WatchlistMonitorUpdateRequest":
        if not self.model_fields_set:
            raise ValueError("At least one monitoring field must be provided.")
        return self


class WatchlistMonitorConfig(BaseModel):
    enabled: bool
    poll_interval_seconds: int
    min_poll_interval_seconds: int
    max_poll_interval_seconds: int
    updated_at: datetime


class WatchlistMonitorHealth(BaseModel):
    scheduler_started: bool
    cycle_running: bool
    active_scan_count: int
    active_target_count: int
    due_target_count: int
    last_cycle_started_at: datetime | None
    last_cycle_completed_at: datetime | None
    last_error: str | None
    next_run_at: datetime | None


class WatchlistMonitorResponse(BaseModel):
    config: WatchlistMonitorConfig
    health: WatchlistMonitorHealth
