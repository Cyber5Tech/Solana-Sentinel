from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from watchtower.addresses import normalize_solana_mint_address


class TokenScanRequest(BaseModel):
    """Request body for a Solana token scan."""

    mint_address: str = Field(
        min_length=32,
        max_length=44,
        examples=["8J69rbLTzWWgUJziFY8jeu5tDwEPBwUz4pKBMr5rpump"],
    )

    @field_validator("mint_address", mode="before")
    @classmethod
    def strip_mint_address(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("mint_address")
    @classmethod
    def validate_mint_address(cls, value: str) -> str:
        return normalize_solana_mint_address(value)


class TokenIdentity(BaseModel):
    address: str
    name: str
    symbol: str
    decimals: int
    image_url: str | None = None
    coingecko_coin_id: str | None = None


class TokenMarketData(BaseModel):
    price_usd: Decimal | None = None
    fdv_usd: Decimal | None = None
    market_cap_usd: Decimal | None = None
    total_supply: Decimal | None = None
    normalized_total_supply: Decimal | None = None


class TokenLiquidity(BaseModel):
    total_reserve_usd: Decimal | None = None


class TradingVolumeBaseline(BaseModel):
    source: Literal["CoinGecko Onchain pool OHLCV"] = (
        "CoinGecko Onchain pool OHLCV"
    )
    methodology: Literal["median_completed_daily_volume"] = (
        "median_completed_daily_volume"
    )
    pool_address: str
    window_days: int
    requested_days: int
    observation_count: int
    baseline_volume_24h_usd: Decimal | None = None
    latest_observation_at: datetime | None = None
    fetched_at: datetime


class TokenTradingActivity(BaseModel):
    volume_24h_usd: Decimal | None = None
    last_trade_at: datetime | None = None
    volume_baseline: TradingVolumeBaseline | None = None


class PoolTransactionCounts(BaseModel):
    buys: int | None = None
    sells: int | None = None
    buyers: int | None = None
    sellers: int | None = None
    unique_traders: int | None = None


class TopPoolSummary(BaseModel):
    address: str
    name: str | None = None
    dex_id: str | None = None
    requested_token_side: Literal["base", "quote"] | None = None
    base_token_id: str | None = None
    quote_token_id: str | None = None
    base_token_price_usd: Decimal | None = None
    quote_token_price_usd: Decimal | None = None
    base_token_balance: Decimal | None = None
    quote_token_balance: Decimal | None = None
    base_token_liquidity_usd: Decimal | None = None
    quote_token_liquidity_usd: Decimal | None = None
    reserve_in_usd: Decimal | None = None
    volume_24h_usd: Decimal | None = None
    price_change_24h_percentage: Decimal | None = None
    transactions_24h: PoolTransactionCounts | None = None
    created_at: datetime | None = None
    last_trade_at: datetime | None = None


class UnavailableField(BaseModel):
    field: str
    reason: str


class TokenScanSource(BaseModel):
    name: Literal["CoinGecko Onchain DEX API"] = "CoinGecko Onchain DEX API"
    network: Literal["solana"] = "solana"
    endpoint: str


class TokenScanResponse(BaseModel):
    mint_address: str
    token: TokenIdentity
    market: TokenMarketData
    liquidity: TokenLiquidity
    trading_activity: TokenTradingActivity
    top_pools: list[TopPoolSummary]
    unavailable_fields: list[UnavailableField]
    availability_note: str
    source: TokenScanSource
    fetched_at: datetime
    risk_analysis: Literal["not_provided"] = "not_provided"
    risk_note: str = (
        "Market, liquidity, and trading observations are not a security "
        "assessment. No malicious-token determination is made."
    )
