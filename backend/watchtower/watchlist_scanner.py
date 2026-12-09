import asyncio
import base64
import binascii
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlsplit

import httpx

from api.schemas.detection import DetectionResponse
from api.schemas.watchlists import WatchlistTargetRecord
from config import Settings

from .errors import SolanaRpcDeadlineError, WatchtowerError
from .holder_analysis import HolderAnalysisService
from .mint_inspector import SolanaMintInspector
from .solana_rpc import post_solana_rpc

SPL_TOKEN_PROGRAM_ID = "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA"
TOKEN_2022_PROGRAM_ID = "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb"
MAX_TOKEN_ACCOUNTS = 25
MAX_SIGNATURES = 10
MAX_WALLET_OR_PROGRAM_SCAN_SECONDS = 60.0
MAX_MINT_SCAN_SECONDS = 120.0


@dataclass
class TargetScanResult:
    observed_state: dict[str, Any]
    evidence_provenance: dict[str, Any]
    scan_status: str
    evidence_completeness: str
    warnings: list[str]
    detection_response: DetectionResponse | None = None


class WatchlistScanner:
    """Collect bounded, read-only evidence for one watched address."""

    def __init__(
        self,
        settings: Settings,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self.settings = settings
        self.client = client

    async def scan(self, target: WatchlistTargetRecord) -> TargetScanResult:
        timeout_seconds = self._scan_timeout(target)
        try:
            async with asyncio.timeout(timeout_seconds):
                if self.client is not None:
                    return await self._scan_with_client(target, self.client)
                async with httpx.AsyncClient(
                    timeout=self.settings.solana_rpc_timeout_seconds,
                ) as client:
                    return await self._scan_with_client(target, client)
        except TimeoutError:
            return self._failed_result(
                target,
                "watchlist_scan_timeout: The scan exceeded its overall deadline.",
            )
        except WatchtowerError as error:
            return self._failed_result(
                target,
                f"{error.code}: {error.message}",
            )

    async def _scan_with_client(
        self,
        target: WatchlistTargetRecord,
        client: httpx.AsyncClient,
    ) -> TargetScanResult:
        deadline = time.monotonic() + self._scan_timeout(target)
        if target.target_type == "wallet":
            return await self._scan_wallet(target, client, deadline)
        if target.target_type == "program":
            return await self._scan_program(target, client, deadline)
        return await self._scan_mint(target, client, deadline)

    def _scan_timeout(self, target: WatchlistTargetRecord) -> float:
        if target.target_type == "mint":
            return min(
                max(
                    self.settings.holder_analysis_timeout_seconds + 10.0,
                    self.settings.solana_rpc_timeout_seconds * 2,
                ),
                MAX_MINT_SCAN_SECONDS,
            )
        return min(
            max(self.settings.solana_rpc_timeout_seconds * 2, 10.0),
            MAX_WALLET_OR_PROGRAM_SCAN_SECONDS,
        )

    async def _scan_wallet(
        self,
        target: WatchlistTargetRecord,
        client: httpx.AsyncClient,
        deadline: float,
    ) -> TargetScanResult:
        warnings: list[str] = []
        provenance = self._provenance(
            target,
            [
                "getBalance",
                "getAccountInfo",
                "getTokenAccountsByOwner",
                "getSignaturesForAddress",
            ],
        )
        successes = 0

        balance_result, error = await self._rpc(
            client,
            "getBalance",
            [target.address, {"commitment": "confirmed"}],
            deadline,
        )
        balance_lamports = None
        if error:
            warnings.append(f"getBalance: {error}")
        else:
            successes += 1
            provenance["slots"]["getBalance"] = _context_slot(balance_result)
            balance_lamports = _optional_int(
                _mapping(balance_result).get("value")
            )

        account_result, error = await self._rpc(
            client,
            "getAccountInfo",
            [
                target.address,
                {
                    "encoding": "base64",
                    "commitment": "confirmed",
                    "dataSlice": {"offset": 0, "length": 0},
                },
            ],
            deadline,
        )
        account_data = _mapping(account_result)
        account_value = account_data.get("value")
        account = _mapping(account_value)
        account_exists = isinstance(account_value, dict)
        account_error = error
        if account_error:
            warnings.append(f"getAccountInfo: {account_error}")
        else:
            successes += 1
            provenance["slots"]["getAccountInfo"] = _context_slot(account_result)
            if not account_exists:
                warnings.append(
                    "The wallet address has no account at the confirmed commitment."
                )

        token_entries: list[dict[str, Any]] = []
        token_program_successes = 0
        for program_name, program_id in (
            ("spl-token", SPL_TOKEN_PROGRAM_ID),
            ("token-2022", TOKEN_2022_PROGRAM_ID),
        ):
            token_result, error = await self._rpc(
                client,
                "getTokenAccountsByOwner",
                [
                    target.address,
                    {"programId": program_id},
                    {"encoding": "jsonParsed", "commitment": "confirmed"},
                ],
                deadline,
            )
            if error:
                warnings.append(
                    f"getTokenAccountsByOwner ({program_name}): {error}"
                )
                continue
            token_program_successes += 1
            provenance["slots"][
                f"getTokenAccountsByOwner.{program_name}"
            ] = _context_slot(token_result)
            values = _mapping(token_result).get("value")
            if not isinstance(values, list):
                warnings.append(
                    f"getTokenAccountsByOwner ({program_name}) returned "
                    "an invalid account list."
                )
                continue
            token_entries.extend(
                _normalize_token_account(item, program_name)
                for item in values
            )
        successes += token_program_successes

        signature_result, error = await self._rpc(
            client,
            "getSignaturesForAddress",
            [
                target.address,
                {"commitment": "confirmed", "limit": MAX_SIGNATURES},
            ],
            deadline,
        )
        signatures: list[dict[str, Any]] = []
        if error:
            warnings.append(f"getSignaturesForAddress: {error}")
        else:
            successes += 1
            if isinstance(signature_result, list):
                signatures = [
                    _normalize_signature(item)
                    for item in signature_result[:MAX_SIGNATURES]
                ]
            else:
                warnings.append(
                    "getSignaturesForAddress returned an invalid response."
                )

        token_entries.sort(key=lambda item: item["token_account"])
        token_accounts_truncated = len(token_entries) > MAX_TOKEN_ACCOUNTS
        observed_state = {
            "target_kind": "wallet",
            "account_status": (
                "exists"
                if account_exists
                else "not_found"
                if account_error is None
                else "unavailable"
            ),
            "balance_lamports": balance_lamports,
            "account_owner": _optional_string(account.get("owner")),
            "account_executable": (
                bool(account.get("executable"))
                if account_exists
                else None
            ),
            "account_data_length": _account_data_length(account),
            "token_account_count": len(token_entries),
            "token_accounts_truncated": token_accounts_truncated,
            "token_accounts": token_entries[:MAX_TOKEN_ACCOUNTS],
            "recent_signatures": signatures,
            "intent_or_reputation": "not_assessed",
        }

        status, completeness = _scan_outcome(
            successes=successes,
            expected=5,
            warnings=warnings,
        )
        return TargetScanResult(
            observed_state=observed_state,
            evidence_provenance=provenance,
            scan_status=status,
            evidence_completeness=completeness,
            warnings=warnings,
        )

    async def _scan_program(
        self,
        target: WatchlistTargetRecord,
        client: httpx.AsyncClient,
        deadline: float,
    ) -> TargetScanResult:
        warnings: list[str] = []
        provenance = self._provenance(
            target,
            ["getAccountInfo", "getSignaturesForAddress"],
        )
        successes = 0
        account_result, error = await self._rpc(
            client,
            "getAccountInfo",
            [
                target.address,
                {
                    "encoding": "base64",
                    "commitment": "confirmed",
                    "dataSlice": {"offset": 0, "length": 0},
                },
            ],
            deadline,
        )
        account_data = _mapping(account_result)
        account_value = account_data.get("value")
        account = _mapping(account_value)
        exists = isinstance(account_value, dict)
        executable = None
        account_error = error
        if account_error:
            warnings.append(f"getAccountInfo: {account_error}")
        else:
            successes += 1
            provenance["slots"]["getAccountInfo"] = _context_slot(account_result)
            executable = (
                bool(account.get("executable")) if exists else None
            )
            if not exists:
                warnings.append(
                    "The program address has no account at the confirmed commitment."
                )
            elif not executable:
                warnings.append(
                    "The account exists but is not executable; it was not "
                    "verified as a deployed program."
                )

        signature_result, error = await self._rpc(
            client,
            "getSignaturesForAddress",
            [
                target.address,
                {"commitment": "confirmed", "limit": MAX_SIGNATURES},
            ],
            deadline,
        )
        signatures: list[dict[str, Any]] = []
        if error:
            warnings.append(f"getSignaturesForAddress: {error}")
        else:
            successes += 1
            if isinstance(signature_result, list):
                signatures = [
                    _normalize_signature(item)
                    for item in signature_result[:MAX_SIGNATURES]
                ]
            else:
                warnings.append(
                    "getSignaturesForAddress returned an invalid response."
                )

        warnings.append(
            "Upgrade authority and program bytecode semantics were not "
            "interpreted."
        )
        observed_state = {
            "target_kind": "program",
            "account_status": (
                "exists"
                if exists
                else "not_found"
                if account_error is None
                else "unavailable"
            ),
            "executable": executable,
            "account_owner": _optional_string(account.get("owner")),
            "lamports": _optional_int(account.get("lamports")),
            "data_length": _account_data_length(account),
            "recent_signatures": signatures,
            "upgrade_authority_interpreted": False,
            "bytecode_semantics_interpreted": False,
        }
        status, completeness = _scan_outcome(
            successes=successes,
            expected=2,
            warnings=warnings,
        )
        return TargetScanResult(
            observed_state=observed_state,
            evidence_provenance=provenance,
            scan_status=status,
            evidence_completeness=completeness,
            warnings=warnings,
        )

    async def _scan_mint(
        self,
        target: WatchlistTargetRecord,
        client: httpx.AsyncClient,
        deadline: float,
    ) -> TargetScanResult:
        from detection.engine import DetectionEngine

        warnings: list[str] = []
        provenance = self._provenance(
            target,
            ["getAccountInfo", "getTokenLargestAccounts", "getMultipleAccounts"],
        )
        inspector = SolanaMintInspector(self.settings, client=client)
        try:
            mint = await asyncio.wait_for(
                inspector.inspect(target.address),
                timeout=max(deadline - time.monotonic(), 0.01),
            )
        except (WatchtowerError, TimeoutError) as error:
            code = getattr(error, "code", "solana_scan_timeout")
            message = getattr(
                error,
                "message",
                "Mint inspection exceeded the scan deadline.",
            )
            return self._failed_result(
                target,
                f"{code}: {message}",
                provenance=provenance,
            )

        holder_analyzer = HolderAnalysisService(
            self.settings,
            client=client,
            mint_inspector=inspector,
        )
        engine = DetectionEngine(
            self.settings,
            mint_inspector=inspector,
            holder_analyzer=holder_analyzer,
        )
        try:
            detection = await asyncio.wait_for(
                engine.evaluate_with_mint_evidence(target.address, mint),
                timeout=max(deadline - time.monotonic(), 0.01),
            )
        except TimeoutError:
            return self._failed_result(
                target,
                "solana_scan_timeout: Detection exceeded the scan deadline.",
                provenance=provenance,
            )

        warnings.extend(detection.evidence.data_warnings)
        if not detection.evidence.holder_analysis_available:
            warnings.append(
                "Holder evidence is unavailable or intentionally not evaluated."
            )
        provenance["source_slots"] = {
            "mint_account": mint.account.slot,
        }
        provenance["detection"] = {
            "overall_status": detection.overall_status,
            "verdict": detection.verdict,
        }

        observed_state = {
            "target_kind": "mint",
            "mint": {
                "token_program": mint.account.token_program,
                "owner_program_id": mint.account.owner_program_id,
                "mint_authority": mint.mint_authority.model_dump(mode="json"),
                "freeze_authority": mint.freeze_authority.model_dump(mode="json"),
                "decimals": mint.decimals,
                "supply_raw": mint.supply_raw,
                "supply_ui": mint.supply_ui,
                "supply_semantics": mint.supply_semantics,
                "supply_note": mint.supply_note,
                "is_initialized": mint.is_initialized,
                "is_native_mint": mint.is_native_mint,
                "extensions": [
                    extension.model_dump(mode="json")
                    for extension in mint.extensions
                ],
            },
            "detection": _stable_detection_state(detection),
        }
        completeness = (
            "partial" if warnings else "complete"
        )
        return TargetScanResult(
            observed_state=observed_state,
            evidence_provenance=provenance,
            scan_status="complete",
            evidence_completeness=completeness,
            warnings=warnings,
            detection_response=detection,
        )

    async def _rpc(
        self,
        client: httpx.AsyncClient,
        method: str,
        params: list[Any],
        deadline: float,
    ) -> tuple[dict[str, Any] | list[Any] | None, str | None]:
        try:
            result = await post_solana_rpc(
                client,
                self.settings,
                method,
                params,
                deadline=deadline,
                deadline_error=SolanaRpcDeadlineError,
            )
            return result, None
        except WatchtowerError as error:
            return None, f"{error.code}: {error.message}"

    def _provenance(
        self,
        target: WatchlistTargetRecord,
        methods: list[str],
    ) -> dict[str, Any]:
        return {
            "source": "Solana JSON-RPC",
            "methods": methods,
            "network": self.settings.solana_network,
            "rpc_host": urlsplit(self.settings.solana_rpc_url).hostname
            or "unknown",
            "commitment": "confirmed",
            "observed_at": datetime.now(timezone.utc).isoformat().replace(
                "+00:00",
                "Z",
            ),
            "slots": {},
            "target_type": target.target_type,
            "read_only": True,
        }

    def _failed_result(
        self,
        target: WatchlistTargetRecord,
        warning: str,
        *,
        provenance: dict[str, Any] | None = None,
    ) -> TargetScanResult:
        return TargetScanResult(
            observed_state={
                "target_kind": target.target_type,
                "scan_available": False,
                "intent_or_reputation": "not_assessed",
            },
            evidence_provenance=provenance or self._provenance(target, []),
            scan_status="failed",
            evidence_completeness="unavailable",
            warnings=[warning],
        )


def _stable_detection_state(detection) -> dict[str, Any]:
    return {
        "overall_status": detection.overall_status,
        "alerts": [
            {
                "rule_id": alert.rule_id,
                "rule_version": alert.rule_version,
                "severity": alert.severity,
                "title": alert.title,
                "observed_facts": alert.observed_facts,
                "evidence_source": alert.evidence_source,
                "evidence_completeness": alert.evidence_completeness,
            }
            for alert in detection.alerts
        ],
        "rule_results": [
            {
                "rule_id": result.rule_id,
                "version": result.version,
                "status": result.status,
                "summary": result.summary,
                "evidence_completeness": result.evidence_completeness,
            }
            for result in detection.rule_results
        ],
    }


def _normalize_token_account(
    value: Any,
    program_name: str,
) -> dict[str, Any]:
    item = _mapping(value)
    account = _mapping(item.get("account"))
    data = _mapping(account.get("data"))
    parsed = _mapping(data.get("parsed"))
    info = _mapping(parsed.get("info"))
    amount = _mapping(info.get("tokenAmount"))
    return {
        "token_account": _optional_string(item.get("pubkey")) or "unknown",
        "token_program": program_name,
        "mint": _optional_string(info.get("mint")),
        "owner": _optional_string(info.get("owner")),
        "state": _optional_string(info.get("state")),
        "amount_raw": _optional_string(amount.get("amount")),
        "decimals": _optional_int(amount.get("decimals")),
        "amount_ui": _optional_string(amount.get("uiAmountString")),
    }


def _normalize_signature(value: Any) -> dict[str, Any]:
    item = _mapping(value)
    return {
        "signature": _optional_string(item.get("signature")),
        "slot": _optional_int(item.get("slot")),
        "err": item.get("err"),
        "memo": _optional_string(item.get("memo")),
        "block_time": _optional_int(item.get("blockTime")),
        "confirmation_status": _optional_string(
            item.get("confirmationStatus")
        ),
    }


def _scan_outcome(
    *,
    successes: int,
    expected: int,
    warnings: list[str],
) -> tuple[str, str]:
    if successes == 0:
        return "failed", "unavailable"
    if successes < expected or warnings:
        return "partial", "partial"
    return "complete", "complete"


def _context_slot(value: Any) -> int | None:
    return _optional_int(_mapping(_mapping(value).get("context")).get("slot"))


def _account_data_length(account: dict[str, Any]) -> int | None:
    explicit = _optional_int(account.get("space"))
    if explicit is not None:
        return explicit
    data = account.get("data")
    if isinstance(data, list) and len(data) == 2 and data[1] == "base64":
        decoded = _decode_base64_account_data(data)
        return len(decoded) if decoded is not None else None
    if isinstance(data, str):
        return len(data)
    return None


def _decode_base64_account_data(value: Any) -> bytes | None:
    if (
        not isinstance(value, list)
        or len(value) != 2
        or value[1] != "base64"
        or not isinstance(value[0], str)
    ):
        return None
    try:
        return base64.b64decode(value[0], validate=True)
    except (binascii.Error, ValueError):
        return None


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
