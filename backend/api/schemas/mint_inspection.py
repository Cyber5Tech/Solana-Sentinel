from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

from watchtower.addresses import normalize_solana_mint_address

from .networks import SupportedSolanaNetwork


class MintInspectionRequest(BaseModel):
    """Request body for read-only Solana mint inspection."""

    mint_address: str = Field(
        min_length=32,
        max_length=44,
        examples=["So11111111111111111111111111111111111111112"],
    )

    @field_validator("mint_address", mode="before")
    @classmethod
    def strip_mint_address(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("mint_address")
    @classmethod
    def validate_mint_address(cls, value: str) -> str:
        return normalize_solana_mint_address(value)


class AuthorityState(BaseModel):
    status: Literal["present", "revoked", "unknown"]
    address: str | None = None


class MintExtensionInfo(BaseModel):
    type_id: int
    name: str
    data_length: int
    decoded: bool
    details: dict[str, Any] = Field(default_factory=dict)


class InspectedAccount(BaseModel):
    address: str
    owner_program_id: str
    token_program: Literal["spl-token", "token-2022"]
    lamports: int
    space: int
    executable: bool
    slot: int


class MintInspectionSource(BaseModel):
    name: Literal["Solana JSON-RPC"] = "Solana JSON-RPC"
    method: Literal["getAccountInfo"] = "getAccountInfo"
    commitment: Literal["confirmed"] = "confirmed"
    network: SupportedSolanaNetwork
    rpc_host: str


class MintInspectionResponse(BaseModel):
    account: InspectedAccount
    mint_authority: AuthorityState
    freeze_authority: AuthorityState
    decimals: int | None
    is_initialized: bool | None
    supply_raw: str | None
    supply_ui: str | None
    is_native_mint: bool
    supply_semantics: Literal[
        "native-mint-zero-supply",
        "standard-mint-supply",
    ]
    supply_note: str
    extensions: list[MintExtensionInfo]
    source: MintInspectionSource
    inspected_at: datetime
    risk_analysis: Literal["not_provided"] = "not_provided"
    risk_note: str = (
        "On-chain mint state is observational data, not a security score or "
        "malicious-token verdict."
    )
