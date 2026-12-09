import asyncio
import base64
import binascii
import time
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any
from urllib.parse import urlsplit

import httpx

from api.schemas.holder_analysis import (
    AggregatedOwner,
    HolderAnalysisResponse,
    HolderAnalysisSource,
    HolderCoverage,
    HolderSourceSlots,
    LargestTokenAccount,
)
from api.schemas.mint_inspection import MintInspectionResponse
from config import Settings

from .addresses import encode_base58, normalize_solana_mint_address
from .errors import (
    HolderAnalysisDeadlineError,
    SolanaRpcUpstreamError,
    WatchtowerError,
    WatchtowerConfigurationError,
)
from .mint_inspector import SolanaMintInspector
from .solana_rpc import post_solana_rpc


class HolderAnalysisService:
    """Analyze the RPC-provided largest token accounts without extrapolation."""

    def __init__(
        self,
        settings: Settings,
        client: httpx.AsyncClient | None = None,
        mint_inspector: SolanaMintInspector | None = None,
    ) -> None:
        self.settings = settings
        self.client = client
        self.mint_inspector = mint_inspector or SolanaMintInspector(
            settings,
            client=client,
        )

    async def analyze(
        self,
        mint_address: str,
        *,
        mint_evidence: MintInspectionResponse | None = None,
    ) -> HolderAnalysisResponse:
        normalized_address = normalize_solana_mint_address(mint_address)
        deadline = (
            time.monotonic() + self.settings.holder_analysis_timeout_seconds
        )

        try:
            async with asyncio.timeout(
                self.settings.holder_analysis_timeout_seconds
            ):
                if self.client is not None:
                    return await self._analyze_with_client(
                        normalized_address,
                        self.client,
                        deadline,
                        mint_evidence,
                    )

                if not _valid_rpc_url(self.settings.solana_rpc_url):
                    raise WatchtowerConfigurationError(
                        "Solana RPC URL is not configured correctly."
                    )

                async with httpx.AsyncClient(
                    timeout=self.settings.solana_rpc_timeout_seconds,
                ) as client:
                    if mint_evidence is None:
                        self.mint_inspector = SolanaMintInspector(
                            self.settings,
                            client=client,
                        )
                    return await self._analyze_with_client(
                        normalized_address,
                        client,
                        deadline,
                        mint_evidence,
                    )
        except TimeoutError as error:
            raise HolderAnalysisDeadlineError(
                "Holder analysis exceeded its configured overall deadline."
            ) from error

    async def _analyze_with_client(
        self,
        mint_address: str,
        client: httpx.AsyncClient,
        deadline: float,
        mint_evidence: MintInspectionResponse | None = None,
    ) -> HolderAnalysisResponse:
        mint = mint_evidence or await self.mint_inspector.inspect(mint_address)
        largest_result = await self._rpc(
            client,
            "getTokenLargestAccounts",
            [mint_address, {"commitment": "confirmed"}],
            deadline=deadline,
        )
        context = _mapping(largest_result.get("context"))
        raw_accounts = largest_result.get("value")
        warnings: list[str] = []

        if not isinstance(raw_accounts, list):
            raise SolanaRpcUpstreamError(
                "Solana RPC returned an invalid largest-accounts response."
            )

        entries: list[tuple[str, str, str | None]] = []
        owner_resolution_slot: int | None = None
        for item in raw_accounts:
            value = _mapping(item)
            address = _optional_string(value.get("address"))
            amount = _optional_string(value.get("amount"))

            if address is None or amount is None or not amount.isdigit():
                warnings.append(
                    "One largest-account entry was malformed and omitted."
                )
                continue

            entries.append((address, amount, _optional_string(value.get("uiAmountString"))))

        addresses = [entry[0] for entry in entries]
        owner_values: list[Any] = []

        if addresses:
            try:
                owner_result = await self._rpc(
                    client,
                    "getMultipleAccounts",
                    [
                        addresses,
                        {
                            "encoding": "jsonParsed",
                            "commitment": "confirmed",
                        },
                    ],
                    deadline=deadline,
                )
                owner_context = _mapping(owner_result.get("context"))
                owner_resolution_slot = _optional_int(owner_context.get("slot"))
                result_values = _mapping(owner_result).get("value")
                if isinstance(result_values, list):
                    owner_values = result_values
                else:
                    warnings.append(
                        "Owner resolution returned no account list."
                    )
            except WatchtowerError as error:
                warnings.append(
                    f"Owner resolution was unavailable ({error.code})."
                )

        supply_raw = _supply_integer(mint.supply_raw)
        supply_status = _supply_status(mint, supply_raw)
        account_models: list[LargestTokenAccount] = []
        owner_balances: dict[str, dict[str, Any]] = {}
        unknown_accounts: list[LargestTokenAccount] = []

        for index, (address, amount_raw, amount_ui) in enumerate(entries):
            owner = _owner_from_account_value(
                owner_values[index] if index < len(owner_values) else None,
                mint_address,
            )
            percentage = _percentage(amount_raw, supply_raw, supply_status)
            account_model = LargestTokenAccount(
                address=address,
                owner_address=owner,
                owner_resolved=owner is not None,
                balance_raw=amount_raw,
                balance_ui=amount_ui,
                percentage_of_verified_supply=percentage,
            )
            account_models.append(account_model)

            if owner is None:
                unknown_accounts.append(account_model)
                continue

            group = owner_balances.setdefault(
                owner,
                {
                    "accounts": [],
                    "balance": 0,
                    "ui": Decimal(0),
                },
            )
            group["accounts"].append(address)
            group["balance"] += int(amount_raw)
            if amount_ui is not None:
                group["ui"] += Decimal(amount_ui)

        owner_models: list[AggregatedOwner] = []
        for owner, group in sorted(
            owner_balances.items(),
            key=lambda item: item[1]["balance"],
            reverse=True,
        ):
            owner_models.append(
                AggregatedOwner(
                    owner_address=owner,
                    owner_resolved=True,
                    token_account_count=len(group["accounts"]),
                    token_account_addresses=group["accounts"],
                    balance_raw=str(group["balance"]),
                    balance_ui=format(group["ui"], "f"),
                    percentage_of_verified_supply=_percentage(
                        str(group["balance"]),
                        supply_raw,
                        supply_status,
                    ),
                )
            )

        if unknown_accounts:
            warnings.append(
                "Some largest token accounts could not be resolved to owners; "
                "they are not treated as a verified unique holder group."
            )
            owner_models.append(
                AggregatedOwner(
                    owner_address=None,
                    owner_resolved=False,
                    token_account_count=len(unknown_accounts),
                    token_account_addresses=[
                        account.address for account in unknown_accounts
                    ],
                    balance_raw=str(
                        sum(int(account.balance_raw) for account in unknown_accounts)
                    ),
                    balance_ui=None,
                    percentage_of_verified_supply=None,
                )
            )

        resolved_count = sum(
            1 for account in account_models if account.owner_resolved
        )

        return HolderAnalysisResponse(
            mint_address=mint_address,
            token_program=mint.account.token_program,
            supply_raw=mint.supply_raw,
            supply_ui=mint.supply_ui,
            supply_decimals=mint.decimals,
            supply_status=supply_status,
            supply_note=_supply_note(supply_status, mint),
            largest_accounts=account_models,
            owners=owner_models,
            coverage=HolderCoverage(
                mode="partial_largest_token_accounts",
                token_accounts_returned=len(account_models),
                token_accounts_resolved=resolved_count,
                token_accounts_unresolved=len(account_models) - resolved_count,
                unique_owners_resolved=len(owner_balances),
                coverage_note=(
                    "This result contains only the RPC-provided largest token "
                    "accounts. It is not a complete holder census or an exact "
                    "top-owner concentration ranking."
                ),
                comprehensive_requirements=(
                    "Comprehensive concentration requires a provider or indexer "
                    "that can enumerate every token account for the mint and a "
                    "verified supply denominator."
                ),
            ),
            warnings=warnings,
            source=HolderAnalysisSource(
                methods=[
                    "getAccountInfo",
                    "getTokenLargestAccounts",
                    "getMultipleAccounts",
                ],
                network=self.settings.solana_network,
                rpc_host=_sanitized_rpc_host(self.settings.solana_rpc_url),
            ),
            source_slots=HolderSourceSlots(
                mint_account=mint.account.slot,
                largest_accounts=_optional_int(context.get("slot")) or 0,
                owner_resolution=owner_resolution_slot,
            ),
            slot=_optional_int(context.get("slot")) or 0,
            observed_at=datetime.now(timezone.utc),
        )

    async def _rpc(
        self,
        client: httpx.AsyncClient,
        method: str,
        params: list[Any],
        *,
        deadline: float,
    ) -> dict[str, Any]:
        return await post_solana_rpc(
            client,
            self.settings,
            method,
            params,
            deadline=deadline,
        )


def _owner_from_account_value(value: Any, mint_address: str) -> str | None:
    account = _mapping(value)
    data = account.get("data")

    if isinstance(data, dict):
        parsed = _mapping(data.get("parsed"))
        info = _mapping(parsed.get("info"))
        owner = _optional_string(info.get("owner"))
        mint = _optional_string(info.get("mint"))
        return owner if mint == mint_address else None

    if (
        isinstance(data, list)
        and len(data) == 2
        and data[1] == "base64"
        and isinstance(data[0], str)
    ):
        try:
            raw = base64.b64decode(data[0], validate=True)
        except (binascii.Error, ValueError):
            return None

        if len(raw) < 72:
            return None
        if encode_base58(raw[:32]) != mint_address:
            return None
        return encode_base58(raw[32:64])

    return None


def _supply_integer(value: str | None) -> int | None:
    if value is None:
        return None

    try:
        return int(value)
    except ValueError:
        return None


def _supply_status(mint: MintInspectionResponse, supply: int | None) -> str:
    if mint.is_native_mint:
        return "native-mint"
    if supply is None:
        return "unavailable"
    if supply == 0:
        return "zero"
    return "available"


def _percentage(
    balance_raw: str,
    supply_raw: int | None,
    supply_status: str,
) -> Decimal | None:
    if supply_status != "available" or supply_raw is None or supply_raw <= 0:
        return None

    return (Decimal(balance_raw) * Decimal(100)) / Decimal(supply_raw)


def _supply_note(status: str, mint: MintInspectionResponse) -> str:
    if status == "native-mint":
        return mint.supply_note
    if status == "zero":
        return "Verified mint supply is zero; percentages are unavailable."
    if status == "unavailable":
        return "Verified mint supply is unavailable; percentages are omitted."
    return "Percentages use the confirmed mint-account supply."


def _valid_rpc_url(url: str) -> bool:
    parsed = urlsplit(url)
    return parsed.scheme in {"http", "https"} and parsed.hostname is not None


def _sanitized_rpc_host(url: str) -> str:
    hostname = urlsplit(url).hostname
    if hostname is None:
        raise WatchtowerConfigurationError(
            "Solana RPC URL does not contain a valid host."
        )
    return hostname


def _mapping(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _optional_string(value: Any) -> str | None:
    return value if isinstance(value, str) and value else None


def _optional_int(value: Any) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        try:
            return int(value)
        except ValueError:
            return None
    return None
