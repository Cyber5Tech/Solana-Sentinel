from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from watchtower.addresses import normalize_solana_mint_address

from .networks import SupportedSolanaNetwork


class HolderAnalysisRequest(BaseModel):
    """Request body for partial holder concentration analysis."""

    mint_address: str = Field(
        min_length=32,
        max_length=44,
        examples=["EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"],
    )

    @field_validator("mint_address", mode="before")
    @classmethod
    def strip_mint_address(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("mint_address")
    @classmethod
    def validate_mint_address(cls, value: str) -> str:
        return normalize_solana_mint_address(value)


class LargestTokenAccount(BaseModel):
    address: str
    owner_address: str | None
    owner_resolved: bool
    balance_raw: str
    balance_ui: str | None
    percentage_of_verified_supply: Decimal | None
    classification: Literal[
        "unknown",
        "burn_address",
        "liquidity_pool",
        "program_owned",
    ] = "unknown"
    classification_evidence: str | None = None


class AggregatedOwner(BaseModel):
    owner_address: str | None
    owner_resolved: bool
    token_account_count: int
    token_account_addresses: list[str]
    balance_raw: str
    balance_ui: str | None
    percentage_of_verified_supply: Decimal | None
    classification: Literal[
        "unknown",
        "burn_address",
        "liquidity_pool",
        "program_owned",
    ] = "unknown"
    classification_evidence: str | None = None


class HolderCoverage(BaseModel):
    mode: Literal["partial_largest_token_accounts"]
    is_comprehensive: Literal[False] = False
    source_limit: Literal[20] = 20
    token_accounts_returned: int
    token_accounts_resolved: int
    token_accounts_unresolved: int
    unique_owners_resolved: int
    coverage_note: str
    comprehensive_requirements: str


class HolderAnalysisSource(BaseModel):
    name: Literal["Solana JSON-RPC"] = "Solana JSON-RPC"
    methods: list[str]
    commitment: Literal["confirmed"] = "confirmed"
    network: SupportedSolanaNetwork
    rpc_host: str


class HolderSourceSlots(BaseModel):
    mint_account: int
    largest_accounts: int
    owner_resolution: int | None


class HolderAnalysisResponse(BaseModel):
    mint_address: str
    token_program: Literal["spl-token", "token-2022"]
    supply_raw: str | None
    supply_ui: str | None
    supply_decimals: int | None
    supply_status: Literal["available", "zero", "native-mint", "unavailable"]
    supply_note: str
    largest_accounts: list[LargestTokenAccount]
    owners: list[AggregatedOwner]
    coverage: HolderCoverage
    warnings: list[str]
    source: HolderAnalysisSource
    source_slots: HolderSourceSlots
    slot: int
    observed_at: datetime
    risk_analysis: Literal["not_provided"] = "not_provided"
    risk_note: str = (
        "Holder concentration is observational. Account classifications "
        "remain unknown unless supported by authoritative evidence."
    )
