import asyncio
import hashlib
import json
import math
import random
import re
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any

import httpx

from api.schemas.threat_intelligence import (
    IntelligenceCoverage,
    IntelligenceFinding,
    IntelligenceProviderAttribution,
    IntelligenceSubject,
    ProviderIntelligenceResult,
)
from config import Settings

from .errors import (
    IntelligenceAuthenticationError,
    IntelligenceRateLimitError,
    IntelligenceTimeoutError,
    IntelligenceUpstreamError,
    InvalidIntelligenceResponseError,
    ThreatIntelligenceConfigurationError,
)

GOPLUS_ATTRIBUTION = IntelligenceProviderAttribution(
    provider_id="goplus",
    provider_name="GoPlus Security",
    attribution_url="https://gopluslabs.io/",
    documentation_url="https://docs.gopluslabs.io/",
)

THIRD_PARTY_LIMITATIONS = [
    "GoPlus findings are third-party claims, not Watchtower-verified observations.",
    "A zero or absent provider flag does not establish that the subject is safe.",
    "Program upgrade authority and bytecode semantics are not evaluated.",
]

GOPLUS_KNOWN_LIMITATIONS = [
    (
        "The Solana token-security endpoint returned provider code 4012 "
        "signature verification failure during live verification. "
        "Live availability is not confirmed and the issue remains under "
        "investigation with GoPlus support."
    ),
    "GoPlus Solana token security is documented as Beta.",
]

_MINT_FIELDS: dict[
    str,
    tuple[str, str, str],
] = {
    "mintable": (
        "token_authority",
        "GOPLUS_MINTABLE_STATE",
        "Provider-reported mint authority state",
    ),
    "freezable": (
        "token_authority",
        "GOPLUS_FREEZE_AUTHORITY_STATE",
        "Provider-reported freeze authority state",
    ),
    "balance_mutable_authority": (
        "token_authority",
        "GOPLUS_BALANCE_MUTABLE_AUTHORITY",
        "Provider-reported balance mutation authority",
    ),
    "closable": (
        "token_control",
        "GOPLUS_CLOSABLE_STATE",
        "Provider-reported token closability",
    ),
    "creators": (
        "token_control",
        "GOPLUS_TOKEN_CREATORS",
        "Provider-reported token creators",
    ),
    "metadata": (
        "token_metadata",
        "GOPLUS_TOKEN_METADATA",
        "Provider-reported token metadata",
    ),
    "metadata_mutable": (
        "token_metadata",
        "GOPLUS_METADATA_MUTABLE_STATE",
        "Provider-reported metadata mutability",
    ),
    "metadata_upgrade_authority": (
        "token_metadata",
        "GOPLUS_METADATA_UPGRADE_AUTHORITY",
        "Provider-reported metadata upgrade authority",
    ),
    "default_account_state": (
        "token_extension",
        "GOPLUS_DEFAULT_ACCOUNT_STATE",
        "Provider-reported default account state",
    ),
    "default_account_state_upgradable": (
        "token_extension",
        "GOPLUS_DEFAULT_ACCOUNT_STATE_UPGRADABLE",
        "Provider-reported default account-state upgrade control",
    ),
    "transfer_fee": (
        "token_extension",
        "GOPLUS_TRANSFER_FEE",
        "Provider-reported transfer-fee configuration",
    ),
    "transfer_fee_upgradable": (
        "token_extension",
        "GOPLUS_TRANSFER_FEE_UPGRADABLE",
        "Provider-reported transfer-fee upgrade control",
    ),
    "transfer_hook": (
        "token_extension",
        "GOPLUS_TRANSFER_HOOK",
        "Provider-reported transfer hook",
    ),
    "holders": (
        "holder_concentration",
        "GOPLUS_TOP_TOKEN_HOLDERS",
        "Provider-reported top token holders",
    ),
    "lp_holders": (
        "liquidity",
        "GOPLUS_TOP_LP_HOLDERS",
        "Provider-reported top liquidity-pool holders",
    ),
    "dex": (
        "liquidity",
        "GOPLUS_DEX_POOLS",
        "Provider-reported DEX pool observations",
    ),
    "trusted_token": (
        "address_reputation",
        "GOPLUS_TRUSTED_TOKEN_FLAG",
        "Provider-reported trusted-token flag",
    ),
}

_WALLET_FLAGS: dict[str, tuple[str, str]] = {
    "blacklist_doubt": (
        "address_reputation",
        "Provider reports suspected malicious behavior",
    ),
    "blackmail_activities": (
        "malicious_activity",
        "Provider reports blackmail activity",
    ),
    "cybercrime": (
        "malicious_activity",
        "Provider reports cybercrime involvement",
    ),
    "darkweb_transactions": (
        "malicious_activity",
        "Provider reports darkweb transaction involvement",
    ),
    "fake_kyc": (
        "malicious_activity",
        "Provider reports fake KYC involvement",
    ),
    "fake_standard_interface": (
        "program_reputation",
        "Provider reports a fake standard interface",
    ),
    "fake_token": (
        "address_reputation",
        "Provider reports a counterfeit token",
    ),
    "financial_crime": (
        "malicious_activity",
        "Provider reports financial-crime involvement",
    ),
    "gas_abuse": (
        "malicious_activity",
        "Provider reports gas abuse",
    ),
    "honeypot_related_address": (
        "address_reputation",
        "Provider associates the address with a honeypot or scam token",
    ),
    "malicious_mining_activities": (
        "malicious_activity",
        "Provider reports malicious mining activity",
    ),
    "mixer": (
        "malicious_activity",
        "Provider reports a mixer association",
    ),
    "money_laundering": (
        "malicious_activity",
        "Provider reports money-laundering involvement",
    ),
    "phishing_activities": (
        "phishing",
        "Provider reports phishing activity",
    ),
    "reinit": (
        "program_reputation",
        "Provider reports a reinitializable contract",
    ),
    "sanctioned": (
        "sanctions",
        "Provider reports a sanctioned address",
    ),
    "stealing_attack": (
        "malicious_activity",
        "Provider reports a stealing attack",
    ),
    "number_of_malicious_contracts_created": (
        "program_reputation",
        "Provider reports malicious contracts created by the address",
    ),
}


@dataclass(frozen=True)
class GoPlusFetchResult:
    result: dict[str, Any]
    status: str
    provider_code: str
    provider_message: str | None


class GoPlusAccessTokenProvider:
    """Resolve and cache the documented GoPlus access token."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._token: str | None = None
        self._expires_at = 0.0
        self._lock = asyncio.Lock()

    async def get_access_token(self, client: httpx.AsyncClient) -> str:
        if self.settings.goplus_access_token:
            return self.settings.goplus_access_token

        async with self._lock:
            if self._token and time.monotonic() < self._expires_at:
                return self._token

            app_key = (self.settings.goplus_api_key or "").strip()
            app_secret = (self.settings.goplus_app_secret or "").strip()
            if not app_key or not app_secret:
                raise ThreatIntelligenceConfigurationError(
                    "GoPlus requires GOPLUS_API_KEY and "
                    "GOPLUS_APP_SECRET, or GOPLUS_ACCESS_TOKEN."
                )

            request_time = int(time.time())
            signature = hashlib.sha1(
                f"{app_key}{request_time}{app_secret}".encode("utf-8")
            ).hexdigest()
            endpoint = f"{self.settings.goplus_api_base_url}/api/v1/token"
            try:
                response = await client.post(
                    endpoint,
                    headers={"Accept": "application/json"},
                    json={
                        "app_key": app_key,
                        "sign": signature,
                        "time": request_time,
                    },
                    timeout=self.settings.goplus_timeout_seconds,
                )
            except httpx.TimeoutException as error:
                raise IntelligenceTimeoutError(
                    "GoPlus access-token request timed out."
                ) from error
            except httpx.RequestError as error:
                raise IntelligenceUpstreamError(
                    "GoPlus access-token service could not be reached."
                ) from error

            sensitive_values = (app_key, app_secret)
            provider_code, provider_message = _response_diagnostics(
                response,
                sensitive_values,
            )
            if response.status_code in {401, 403}:
                raise IntelligenceAuthenticationError(
                    "GoPlus access-token authentication failed.",
                    provider_code=provider_code,
                    provider_message=provider_message,
                )
            if response.status_code == 429:
                raise IntelligenceRateLimitError(
                    "GoPlus access-token rate limit exceeded.",
                    retry_after=_bounded_retry_after(
                        self.settings,
                        _parse_retry_after(
                            response.headers.get("Retry-After")
                        ),
                    ),
                    provider_code=provider_code,
                    provider_message=provider_message,
                )
            if response.status_code in {408, 504}:
                raise IntelligenceTimeoutError(
                    "GoPlus access-token service timed out.",
                    provider_code=provider_code,
                    provider_message=provider_message,
                )
            if response.status_code >= 500:
                raise IntelligenceUpstreamError(
                    "GoPlus access-token service is unavailable.",
                    provider_code=provider_code,
                    provider_message=provider_message,
                )
            if response.status_code != 200:
                raise IntelligenceUpstreamError(
                    "GoPlus rejected the access-token request.",
                    provider_code=provider_code,
                    provider_message=provider_message,
                )

            try:
                payload = response.json()
            except ValueError as error:
                raise InvalidIntelligenceResponseError(
                    "GoPlus returned malformed access-token JSON."
                ) from error
            if not isinstance(payload, dict):
                raise InvalidIntelligenceResponseError(
                    "GoPlus returned an invalid access-token response."
                )
            provider_code, provider_message = _payload_diagnostics(
                payload,
                sensitive_values,
            )
            if provider_code != "1":
                _raise_provider_error(provider_code, provider_message)
            result = payload.get("result")
            token = result.get("access_token") if isinstance(result, dict) else None
            expires_in = (
                result.get("expires_in")
                if isinstance(result, dict)
                else None
            )
            if not isinstance(token, str) or not token.strip():
                raise InvalidIntelligenceResponseError(
                    "GoPlus did not return an access token.",
                    provider_code=provider_code,
                    provider_message=provider_message,
                )
            try:
                lifetime = max(int(expires_in), 1)
            except (TypeError, ValueError):
                lifetime = 60
            self._token = token.strip()
            refresh_margin = min(30, lifetime // 10)
            self._expires_at = time.monotonic() + lifetime - refresh_margin
            return self._token

    def sensitive_values(self, access_token: str) -> tuple[str, ...]:
        values = (
            self.settings.goplus_api_key or "",
            self.settings.goplus_app_secret or "",
            access_token,
        )
        return tuple(value for value in values if value)


class _GoPlusAdapterBase:
    provider_id = "goplus"
    supported_subject_types: tuple[str, ...] = ("mint", "wallet")

    def __init__(
        self,
        settings: Settings,
        client: httpx.AsyncClient | None = None,
        *,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        authenticator: "GoPlusAccessTokenProvider | None" = None,
    ) -> None:
        self.settings = settings
        self.client = client
        self._sleep = sleep
        self.authenticator = authenticator or GoPlusAccessTokenProvider(settings)

    async def _fetch_result(
        self,
        path: str,
        *,
        params: dict[str, str] | None = None,
    ) -> GoPlusFetchResult:
        if (
            not self.settings.goplus_enabled
            or self.settings.goplus_authentication_mode == "unconfigured"
        ):
            raise ThreatIntelligenceConfigurationError(
                "GoPlus intelligence is not configured."
            )
        endpoint = f"{self.settings.goplus_api_base_url}{path}"

        if self.client is None:
            async with httpx.AsyncClient(
                timeout=self.settings.goplus_timeout_seconds,
            ) as client:
                access_token = await self.authenticator.get_access_token(client)
                headers = self._authorization_headers(access_token)
                return await self._request(
                    client,
                    endpoint,
                    headers,
                    params,
                    self.authenticator.sensitive_values(access_token),
                )
        access_token = await self.authenticator.get_access_token(self.client)
        headers = self._authorization_headers(access_token)
        return await self._request(
            self.client,
            endpoint,
            headers,
            params,
            self.authenticator.sensitive_values(access_token),
        )

    @staticmethod
    def _authorization_headers(access_token: str) -> dict[str, str]:
        return {
            "Accept": "application/json",
            "Authorization": f"Bearer {access_token}",
        }

    async def _request(
        self,
        client: httpx.AsyncClient,
        endpoint: str,
        headers: dict[str, str],
        params: dict[str, str] | None,
        sensitive_values: tuple[str, ...],
    ) -> GoPlusFetchResult:
        for attempt in range(self.settings.goplus_max_attempts):
            try:
                response = await client.get(
                    endpoint,
                    headers=headers,
                    params=params,
                    timeout=self.settings.goplus_timeout_seconds,
                )
            except httpx.TimeoutException as error:
                if attempt + 1 >= self.settings.goplus_max_attempts:
                    raise IntelligenceTimeoutError(
                        "GoPlus did not respond before the configured timeout."
                    ) from error
                await self._wait_before_retry(attempt, None)
                continue
            except httpx.RequestError as error:
                if attempt + 1 >= self.settings.goplus_max_attempts:
                    raise IntelligenceUpstreamError(
                        "GoPlus could not be reached."
                    ) from error
                await self._wait_before_retry(attempt, None)
                continue

            if response.status_code in {401, 403}:
                provider_code, provider_message = _response_diagnostics(
                    response,
                    sensitive_values,
                )
                raise IntelligenceAuthenticationError(
                    "GoPlus authentication failed.",
                    provider_code=provider_code,
                    provider_message=provider_message,
                )

            if response.status_code in {408, 429, 500, 502, 503, 504}:
                retry_after = _parse_retry_after(
                    response.headers.get("Retry-After")
                )
                if attempt + 1 >= self.settings.goplus_max_attempts:
                    if response.status_code == 429:
                        provider_code, provider_message = (
                            _response_diagnostics(
                                response,
                                sensitive_values,
                            )
                        )
                        raise IntelligenceRateLimitError(
                            "GoPlus rate limit exceeded. Try again later.",
                            retry_after=_bounded_retry_after(
                                self.settings,
                                retry_after,
                            ),
                            provider_code=provider_code,
                            provider_message=provider_message,
                        )
                    if response.status_code in {408, 504}:
                        raise IntelligenceTimeoutError(
                            "GoPlus timed out while processing the request."
                        )
                    raise IntelligenceUpstreamError(
                        "GoPlus is temporarily unavailable."
                    )
                await self._wait_before_retry(attempt, retry_after)
                continue

            if response.status_code == 404:
                provider_code, provider_message = _response_diagnostics(
                    response,
                    sensitive_values,
                )
                raise InvalidIntelligenceResponseError(
                    "GoPlus did not return intelligence for this subject.",
                    provider_code=provider_code,
                    provider_message=provider_message,
                )
            if response.status_code != 200:
                provider_code, provider_message = _response_diagnostics(
                    response,
                    sensitive_values,
                )
                raise IntelligenceUpstreamError(
                    "GoPlus rejected the intelligence request.",
                    provider_code=provider_code,
                    provider_message=provider_message,
                )

            try:
                payload = response.json()
            except ValueError as error:
                raise InvalidIntelligenceResponseError(
                    "GoPlus returned malformed JSON."
                ) from error
            if not isinstance(payload, dict):
                raise InvalidIntelligenceResponseError(
                    "GoPlus returned an invalid response shape."
                )
            provider_code, provider_message = _payload_diagnostics(
                payload,
                sensitive_values,
            )
            if provider_code not in {"1", "2"}:
                _raise_provider_error(provider_code, provider_message)
            result = payload.get("result")
            if not isinstance(result, dict):
                raise InvalidIntelligenceResponseError(
                    "GoPlus returned an invalid result object.",
                    provider_code=provider_code,
                    provider_message=provider_message,
                )
            return GoPlusFetchResult(
                result=result,
                status="complete" if provider_code == "1" else "partial",
                provider_code=provider_code,
                provider_message=provider_message,
            )

        raise IntelligenceUpstreamError("GoPlus intelligence request failed.")

    async def _wait_before_retry(
        self,
        attempt: int,
        retry_after: int | None,
    ) -> None:
        delay = _retry_delay(self.settings, attempt, retry_after)
        await self._sleep(delay)


class GoPlusMintIntelligenceAdapter(_GoPlusAdapterBase):
    """Normalize GoPlus Solana SPL and Token-2022 security data."""

    supported_subject_types = ("mint",)

    async def lookup(
        self,
        subject: IntelligenceSubject,
    ) -> ProviderIntelligenceResult:
        retrieved_at = datetime.now(timezone.utc)
        fetched = await self._fetch_result(
            "/api/v1/solana/token_security",
            params={"contract_addresses": subject.address},
        )
        result = fetched.result
        mint = result.get(subject.address)
        if not isinstance(mint, dict):
            raise InvalidIntelligenceResponseError(
                "GoPlus did not return the requested Solana mint."
            )

        findings: list[IntelligenceFinding] = []
        checked_fields: list[str] = []
        unavailable_fields: list[str] = []
        for field, (category, code, label) in _MINT_FIELDS.items():
            if field not in mint:
                unavailable_fields.append(field)
                continue
            checked_fields.append(field)
            value = mint.get(field)
            if value is None:
                continue
            findings.append(
                IntelligenceFinding(
                    category=category,
                    code=code,
                    label=label,
                    description=label,
                    value=_bounded_value(value),
                    source_pointer=f"$.result.{subject.address}.{field}",
                )
            )

        limitations = [
            *THIRD_PARTY_LIMITATIONS,
            "GoPlus Solana token security is documented as Beta.",
            "GoPlus did not provide an observation timestamp; freshness is unknown.",
        ]
        return ProviderIntelligenceResult(
            provider=GOPLUS_ATTRIBUTION,
            status=fetched.status,
            retrieved_at=retrieved_at,
            provider_observed_at=None,
            freshness="unknown",
            response_hash=_response_hash(
                self.provider_id,
                subject,
                mint,
            ),
            provider_code=fetched.provider_code,
            provider_message=fetched.provider_message,
            findings=findings,
            coverage=IntelligenceCoverage(
                checked_fields=checked_fields,
                unavailable_fields=unavailable_fields,
                limitations=limitations,
            ),
            warnings=[
                "Third-party GoPlus evidence is not an automatic verdict.",
            ],
        )


class GoPlusWalletIntelligenceAdapter(_GoPlusAdapterBase):
    """Normalize GoPlus Solana address reputation data."""

    supported_subject_types = ("wallet",)

    async def lookup(
        self,
        subject: IntelligenceSubject,
    ) -> ProviderIntelligenceResult:
        retrieved_at = datetime.now(timezone.utc)
        fetched = await self._fetch_result(
            f"/api/v1/address_security/{subject.address}",
            params={"chain_id": "solana"},
        )
        result = fetched.result
        findings: list[IntelligenceFinding] = []
        checked_fields: list[str] = []
        unavailable_fields: list[str] = []

        for field, (category, label) in _WALLET_FLAGS.items():
            if field not in result:
                unavailable_fields.append(field)
                continue
            checked_fields.append(field)
            value = result.get(field)
            if not _risk_flag_present(field, value):
                continue
            findings.append(
                IntelligenceFinding(
                    category=category,
                    code=f"GOPLUS_{field.upper()}",
                    label=label,
                    description=label,
                    value=_bounded_value(value),
                    source_pointer=f"$.result.{field}",
                )
            )

        contract_address = result.get("contract_address")
        if contract_address is not None:
            checked_fields.append("contract_address")
            if _risk_flag_present("contract_address", contract_address):
                findings.append(
                    IntelligenceFinding(
                        category="program_reputation",
                        code="GOPLUS_CONTRACT_ADDRESS",
                        label="Provider identifies the address as a contract",
                        description=(
                            "Provider identifies the address as a contract"
                        ),
                        value=_bounded_value(contract_address),
                        source_pointer="$.result.contract_address",
                    )
                )
        else:
            unavailable_fields.append("contract_address")

        context_fields = {
            key: result[key]
            for key in ("address_label", "data_source")
            if result.get(key) not in (None, "")
        }
        if context_fields:
            findings.append(
                IntelligenceFinding(
                    category="provider_context",
                    code="GOPLUS_ADDRESS_CONTEXT",
                    label="Provider-supplied address context",
                    description="Provider-supplied address context",
                    value=_bounded_value(context_fields),
                    source_pointer="$.result",
                )
            )

        limitations = [
            *THIRD_PARTY_LIMITATIONS,
            "GoPlus did not provide an observation timestamp; freshness is unknown.",
        ]
        return ProviderIntelligenceResult(
            provider=GOPLUS_ATTRIBUTION,
            status=fetched.status,
            retrieved_at=retrieved_at,
            provider_observed_at=None,
            freshness="unknown",
            response_hash=_response_hash(
                self.provider_id,
                subject,
                result,
            ),
            provider_code=fetched.provider_code,
            provider_message=fetched.provider_message,
            findings=findings,
            coverage=IntelligenceCoverage(
                checked_fields=checked_fields,
                unavailable_fields=unavailable_fields,
                limitations=limitations,
            ),
            warnings=[
                "Third-party GoPlus evidence is not an automatic verdict.",
            ],
        )


_AUTH_PROVIDER_CODES = {"4010", "4011", "4012", "4023"}
_RATE_LIMIT_PROVIDER_CODES = {"4029"}
_UPSTREAM_PROVIDER_CODES = {"5000"}


def _raise_provider_error(
    provider_code: str,
    provider_message: str | None,
) -> None:
    if provider_code in _AUTH_PROVIDER_CODES:
        raise IntelligenceAuthenticationError(
            "GoPlus authentication failed.",
            provider_code=provider_code,
            provider_message=provider_message,
        )
    if provider_code in _RATE_LIMIT_PROVIDER_CODES:
        raise IntelligenceRateLimitError(
            "GoPlus rate limit exceeded. Try again later.",
            provider_code=provider_code,
            provider_message=provider_message,
        )
    if provider_code in _UPSTREAM_PROVIDER_CODES:
        raise IntelligenceUpstreamError(
            "GoPlus reported an internal service error.",
            provider_code=provider_code,
            provider_message=provider_message,
        )
    raise InvalidIntelligenceResponseError(
        "GoPlus returned an unsuccessful response.",
        provider_code=provider_code,
        provider_message=provider_message,
    )


def _response_diagnostics(
    response: httpx.Response,
    sensitive_values: tuple[str, ...],
) -> tuple[str | None, str | None]:
    try:
        payload = response.json()
    except ValueError:
        return None, None
    if not isinstance(payload, dict):
        return None, None
    return _payload_diagnostics(payload, sensitive_values)


def _payload_diagnostics(
    payload: dict[str, Any],
    sensitive_values: tuple[str, ...],
) -> tuple[str, str | None]:
    code = _safe_provider_code(payload.get("code"))
    message = _sanitize_provider_message(
        payload.get("message"),
        sensitive_values,
    )
    return code, message


def _safe_provider_code(value: Any) -> str:
    if isinstance(value, bool) or not isinstance(value, (int, str)):
        return "unknown"
    candidate = str(value).strip()
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,32}", candidate):
        return "unknown"
    return candidate


def _sanitize_provider_message(
    value: Any,
    sensitive_values: tuple[str, ...],
) -> str | None:
    if not isinstance(value, str):
        return None
    message = " ".join(value.split())
    for secret in sensitive_values:
        if secret:
            message = message.replace(secret, "[redacted]")
    message = re.sub(
        r"(?i)(bearer\s+)[^\s]+",
        r"\1[redacted]",
        message,
    )
    return message[:200] or None


def _risk_flag_present(field: str, value: Any) -> bool:
    if field == "number_of_malicious_contracts_created":
        try:
            return int(value) > 0
        except (TypeError, ValueError):
            return False
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    if isinstance(value, str):
        normalized = value.strip().lower()
        return normalized not in {"", "0", "false", "null", "none"}
    return value not in (None, {}, [])


def _response_hash(
    provider_id: str,
    subject: IntelligenceSubject,
    result: dict[str, Any],
) -> str:
    payload = {
        "provider_id": provider_id,
        "subject": subject.model_dump(mode="json"),
        "result": _bounded_value(result),
    }
    encoded = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    ).encode()
    return hashlib.sha256(encoded).hexdigest()


def _bounded_value(value: Any, depth: int = 0) -> Any:
    if depth >= 4:
        return "[truncated]"
    if isinstance(value, str):
        return value[:500]
    if isinstance(value, list):
        return [_bounded_value(item, depth + 1) for item in value[:20]]
    if isinstance(value, dict):
        return {
            str(key)[:100]: _bounded_value(item, depth + 1)
            for key, item in list(value.items())[:40]
        }
    return value


def _retry_delay(
    settings: Settings,
    attempt: int,
    retry_after: int | None,
) -> float:
    exponential = settings.goplus_retry_base_seconds * (2**attempt)
    jitter = random.uniform(0, settings.goplus_retry_base_seconds)
    delay = exponential + jitter
    if retry_after is not None:
        delay = max(delay, float(retry_after))
    return min(delay, settings.goplus_retry_max_seconds)


def _bounded_retry_after(
    settings: Settings,
    retry_after: int | None,
) -> int:
    if retry_after is None:
        return math.ceil(settings.goplus_retry_max_seconds)
    return min(retry_after, math.ceil(settings.goplus_retry_max_seconds))


def _parse_retry_after(value: str | None) -> int | None:
    if value is None:
        return None
    try:
        return max(math.ceil(float(value)), 0)
    except ValueError:
        pass
    try:
        retry_at = parsedate_to_datetime(value)
    except (TypeError, ValueError, OverflowError):
        return None
    if retry_at.tzinfo is None:
        retry_at = retry_at.replace(tzinfo=timezone.utc)
    return max(
        math.ceil(
            (retry_at - datetime.now(timezone.utc)).total_seconds()
        ),
        0,
    )
