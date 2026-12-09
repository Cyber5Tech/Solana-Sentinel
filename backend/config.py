from functools import lru_cache
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent
SOLANA_OFFICIAL_HOSTS = {
    "devnet": "api.devnet.solana.com",
    "mainnet-beta": "api.mainnet-beta.solana.com",
    "testnet": "api.testnet.solana.com",
}


class Settings(BaseSettings):
    """Runtime settings loaded from environment variables or backend/.env."""

    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    service_name: str = "solana-sentinel-api"
    app_name: str = "Solana Sentinel API"
    app_version: str = "0.1.0"
    app_env: str = "development"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    api_auth_mode: Literal["local", "required"] = "local"
    backend_api_token: SecretStr | None = None
    sentinel_access_key: SecretStr | None = None
    session_ttl_seconds: int = Field(default=28_800, ge=300, le=86_400)
    api_docs_enabled: bool = True
    rate_limit_enabled: bool = True
    rate_limit_read_per_minute: int = Field(default=120, ge=1, le=10_000)
    rate_limit_write_per_minute: int = Field(default=30, ge=1, le=1_000)
    rate_limit_provider_per_minute: int = Field(default=10, ge=1, le=1_000)
    rate_limit_health_per_minute: int = Field(default=60, ge=1, le=1_000)
    rate_limit_login_attempts: int = Field(default=5, ge=1, le=100)
    rate_limit_login_window_seconds: int = Field(
        default=600,
        ge=30,
        le=3_600,
    )
    rate_limit_ai_per_hour: int = Field(default=6, ge=1, le=100)
    maximum_concurrent_ai_requests: int = Field(default=1, ge=1, le=4)
    maximum_concurrent_provider_requests: int = Field(default=2, ge=1, le=8)
    max_request_body_bytes: int = Field(default=16_384, ge=1_024, le=1_048_576)
    trusted_proxy_cidrs: str = ""
    database_path: Path = BACKEND_DIR / "data" / "solana-sentinel.db"
    ai_provider: Literal["deepseek"] = "deepseek"
    deepseek_api_key: str | None = None
    deepseek_api_base_url: str = "https://api.deepseek.com"
    deepseek_model: str = "deepseek-flash"
    ai_timeout_seconds: float = Field(default=60.0, gt=0, le=120)
    ai_max_output_tokens: int = Field(default=4096, ge=256, le=16_384)
    due_diligence_timeout_seconds: float = Field(
        default=240.0,
        gt=0,
        le=300,
    )
    coingecko_api_key: str | None = None
    coingecko_api_base_url: str = "https://pro-api.coingecko.com/api/v3"
    coingecko_timeout_seconds: float = Field(default=10.0, gt=0, le=30)
    goplus_enabled: bool = False
    goplus_api_key: str | None = None
    goplus_app_secret: str | None = None
    goplus_access_token: str | None = None
    goplus_api_base_url: str = "https://api.gopluslabs.io"
    goplus_timeout_seconds: float = Field(default=10.0, gt=0, le=30)
    goplus_max_attempts: int = Field(default=2, ge=1, le=3)
    goplus_retry_base_seconds: float = Field(default=0.5, ge=0.1, le=2)
    goplus_retry_max_seconds: float = Field(default=2.0, ge=0.5, le=5)
    solana_network: Literal["devnet", "mainnet-beta", "testnet", "custom"] = (
        "mainnet-beta"
    )
    solana_rpc_url: str = "https://api.mainnet-beta.solana.com"
    solana_evidence_max_age_seconds: int = Field(
        default=300,
        ge=30,
        le=3600,
    )
    solana_rpc_timeout_seconds: float = Field(default=10.0, gt=0, le=30)
    holder_analysis_timeout_seconds: float = Field(default=100.0, gt=0, le=100)
    solana_rpc_max_attempts: int = Field(default=3, ge=1, le=4)
    solana_rpc_retry_base_seconds: float = Field(default=0.5, ge=0.1, le=5)
    solana_rpc_retry_max_seconds: float = Field(default=5.0, ge=0.5, le=10)
    holder_concentration_warning_percent: float = Field(default=20.0, gt=0, le=100)
    holder_concentration_critical_percent: float = Field(default=50.0, gt=0, le=100)
    liquidity_warning_usd: float = Field(default=100_000.0, ge=0)
    liquidity_critical_usd: float = Field(default=10_000.0, ge=0)
    market_data_max_age_seconds: int = Field(default=3600, ge=1)
    trading_volume_threshold_usd: float = Field(default=5_000_000.0, ge=0)
    trading_history_enabled: bool = True
    trading_history_window_days: int = Field(default=7, ge=5, le=30)
    trading_history_min_observations: int = Field(default=5, ge=3, le=30)
    trading_history_max_age_seconds: int = Field(
        default=172_800,
        ge=3_600,
        le=604_800,
    )
    trading_volume_deviation_multiplier: float = Field(
        default=3.0,
        ge=1.0,
        le=100.0,
    )
    trading_volume_to_liquidity_warning_ratio: float = Field(
        default=5.0,
        gt=0,
        le=100.0,
    )
    trading_volume_to_liquidity_critical_ratio: float = Field(
        default=10.0,
        gt=0,
        le=200.0,
    )
    watchlist_monitor_enabled: bool = False
    watchlist_monitor_poll_interval_seconds: int = Field(
        default=300,
        ge=30,
        le=3600,
    )
    watchlist_monitor_max_concurrency: int = Field(
        default=2,
        ge=1,
        le=4,
    )

    @field_validator("solana_network", mode="before")
    @classmethod
    def normalize_solana_network(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().lower()
        return value

    @field_validator("log_level", mode="before")
    @classmethod
    def normalize_log_level(cls, value: object) -> object:
        if isinstance(value, str):
            return value.upper()
        return value

    @field_validator("database_path")
    @classmethod
    def resolve_database_path(cls, value: Path) -> Path:
        return value if value.is_absolute() else BACKEND_DIR / value

    @field_validator(
        "coingecko_api_key",
        "deepseek_api_key",
        "goplus_api_key",
        "goplus_app_secret",
        "goplus_access_token",
        "backend_api_token",
        "sentinel_access_key",
        mode="before",
    )
    @classmethod
    def normalize_api_key(cls, value: object) -> object:
        if isinstance(value, str):
            stripped = value.strip()
            return stripped or None
        return value

    @field_validator("api_auth_mode", mode="before")
    @classmethod
    def normalize_api_auth_mode(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().lower()
        return value

    @field_validator("deepseek_api_base_url", "deepseek_model")
    @classmethod
    def normalize_ai_text(cls, value: str) -> str:
        return value.strip()

    @field_validator("deepseek_api_base_url")
    @classmethod
    def validate_ai_base_url(cls, value: str) -> str:
        parsed = urlsplit(value)
        if parsed.scheme not in {"http", "https"} or parsed.hostname is None:
            raise ValueError("DEEPSEEK_API_BASE_URL must be an HTTP(S) URL.")
        return value.rstrip("/")

    @field_validator("deepseek_model")
    @classmethod
    def validate_ai_model(cls, value: str) -> str:
        if not value:
            raise ValueError("DEEPSEEK_MODEL must not be blank.")
        return value

    @field_validator("goplus_api_base_url")
    @classmethod
    def validate_goplus_base_url(cls, value: str) -> str:
        parsed = urlsplit(value)
        if parsed.scheme != "https" or parsed.hostname != "api.gopluslabs.io":
            raise ValueError(
                "GOPLUS_API_BASE_URL must use https://api.gopluslabs.io."
            )
        return value.rstrip("/")

    @model_validator(mode="after")
    def validate_solana_network_matches_rpc(self) -> "Settings":
        parsed_url = urlsplit(self.solana_rpc_url)
        hostname = parsed_url.hostname

        if (
            self.solana_network != "custom"
            and hostname in SOLANA_OFFICIAL_HOSTS.values()
            and hostname != SOLANA_OFFICIAL_HOSTS[self.solana_network]
        ):
            expected_host = SOLANA_OFFICIAL_HOSTS[self.solana_network]
            raise ValueError(
                f"SOLANA_NETWORK={self.solana_network} requires RPC host "
                f"{expected_host}, not {hostname}."
            )

        if (
            self.trading_volume_to_liquidity_critical_ratio
            <= self.trading_volume_to_liquidity_warning_ratio
        ):
            raise ValueError(
                "TRADING_VOLUME_TO_LIQUIDITY_CRITICAL_RATIO must be greater "
                "than TRADING_VOLUME_TO_LIQUIDITY_WARNING_RATIO."
            )
        if (
            self.trading_history_min_observations
            > self.trading_history_window_days
        ):
            raise ValueError(
                "TRADING_HISTORY_MIN_OBSERVATIONS cannot exceed "
                "TRADING_HISTORY_WINDOW_DAYS."
            )

        if self.api_auth_mode == "required":
            missing = [
                name
                for name, value in (
                    ("BACKEND_API_TOKEN", self.backend_api_token),
                    ("SENTINEL_ACCESS_KEY", self.sentinel_access_key),
                )
                if value is None or len(value.get_secret_value()) < 32
            ]
            if missing:
                raise ValueError(
                    "API_AUTH_MODE=required needs at least 32 characters in "
                    + ", ".join(missing)
                    + "."
                )

        if self.app_env.strip().lower() == "production":
            if self.api_auth_mode != "required":
                raise ValueError(
                    "APP_ENV=production requires API_AUTH_MODE=required."
                )
            if self.api_docs_enabled:
                raise ValueError(
                    "API_DOCS_ENABLED must be false when APP_ENV=production."
                )
            if not self.rate_limit_enabled:
                raise ValueError(
                    "RATE_LIMIT_ENABLED must be true when APP_ENV=production."
                )
            if (
                self.backend_api_token is not None
                and self.sentinel_access_key is not None
                and self.backend_api_token.get_secret_value()
                == self.sentinel_access_key.get_secret_value()
            ):
                raise ValueError(
                    "BACKEND_API_TOKEN and SENTINEL_ACCESS_KEY must be distinct."
                )

        return self

    @property
    def goplus_authentication_mode(self) -> str:
        if self.goplus_access_token:
            return "access_token"
        if self.goplus_api_key and self.goplus_app_secret:
            return "app_credentials"
        return "unconfigured"


@lru_cache
def get_settings() -> Settings:
    """Return the process-wide settings instance."""

    return Settings()
