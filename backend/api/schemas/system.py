from typing import Literal

from pydantic import BaseModel


class ApplicationCapabilities(BaseModel):
    service: str
    version: str
    environment: str


class RpcCapabilities(BaseModel):
    network: Literal["devnet", "mainnet-beta", "testnet", "custom"]
    host: str
    timeout_seconds: float
    max_attempts: int
    retry_base_seconds: float
    retry_max_seconds: float


class AICapabilities(BaseModel):
    provider: Literal["deepseek"]
    model: str
    credentials_configured: bool
    timeout_seconds: float
    max_output_tokens: int


class CoinGeckoCapabilities(BaseModel):
    credentials_configured: bool
    timeout_seconds: float


class GoPlusCapabilities(BaseModel):
    enabled: bool
    credentials_configured: bool
    authentication_mode: Literal[
        "access_token",
        "app_credentials",
        "unconfigured",
    ]
    host: str
    timeout_seconds: float
    max_attempts: int
    supported_subject_types: list[Literal["mint", "wallet"]]


class DatabaseCapabilities(BaseModel):
    type: Literal["sqlite"] = "sqlite"
    status: Literal["available"] = "available"
    schema_version: int


class ServiceCapabilities(BaseModel):
    mint_inspection: bool
    holder_analysis: bool
    deterministic_detection: bool
    token_market_scanning: bool
    persistent_alerts: bool
    sentinel_investigation: bool
    token_due_diligence: bool
    investigation_history: bool
    watchlist_management: bool
    external_threat_intelligence: bool


class SystemCapabilitiesResponse(BaseModel):
    application: ApplicationCapabilities
    rpc: RpcCapabilities
    ai: AICapabilities
    coingecko: CoinGeckoCapabilities
    goplus: GoPlusCapabilities
    database: DatabaseCapabilities
    capabilities: ServiceCapabilities


class RootResponse(BaseModel):
    """Compatibility response for the original root endpoint."""

    project: str
    status: Literal["operational"]
    message: str


class LegacyHealthResponse(BaseModel):
    """Compatibility response for the original health endpoint."""

    status: Literal["healthy"]
