from typing import Literal

from pydantic import BaseModel

from .networks import SupportedSolanaNetwork


class ApplicationCapabilities(BaseModel):
    service: str
    version: str
    environment: str


class RpcCapabilities(BaseModel):
    network: SupportedSolanaNetwork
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
    threat_intelligence_history: bool


class SystemCapabilitiesResponse(BaseModel):
    application: ApplicationCapabilities
    rpc: RpcCapabilities
    ai: AICapabilities
    coingecko: CoinGeckoCapabilities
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
