import asyncio
import math
import random
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any

import httpx

from config import Settings

from .errors import (
    HolderAnalysisDeadlineError,
    SolanaRpcAuthenticationError,
    SolanaRpcRateLimitError,
    SolanaRpcScanLimitError,
    SolanaRpcTimeoutError,
    SolanaRpcUpstreamError,
    WatchtowerError,
)

RETRYABLE_STATUS_CODES = {408, 429, 500, 502, 503, 504}


async def post_solana_rpc(
    client: httpx.AsyncClient,
    settings: Settings,
    method: str,
    params: list[Any],
    *,
    deadline: float | None = None,
    deadline_error: type[WatchtowerError] = HolderAnalysisDeadlineError,
) -> dict[str, Any] | list[Any]:
    """POST one read-only JSON-RPC method with a bounded retry policy."""

    for attempt in range(settings.solana_rpc_max_attempts):
        remaining = _remaining_seconds(deadline, deadline_error)
        request_timeout = min(settings.solana_rpc_timeout_seconds, remaining)

        try:
            response = await client.post(
                settings.solana_rpc_url,
                json={
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": method,
                    "params": params,
                },
                timeout=request_timeout,
            )
        except httpx.TimeoutException as error:
            if attempt + 1 >= settings.solana_rpc_max_attempts:
                raise SolanaRpcTimeoutError(
                    "Solana RPC did not respond before the configured timeout."
                ) from error
            await _wait_for_retry(
                settings,
                attempt,
                None,
                deadline,
                deadline_error,
            )
            continue
        except httpx.RequestError as error:
            if attempt + 1 >= settings.solana_rpc_max_attempts:
                raise SolanaRpcUpstreamError(
                    "Solana RPC could not be reached."
                ) from error
            await _wait_for_retry(
                settings,
                attempt,
                None,
                deadline,
                deadline_error,
            )
            continue

        if response.status_code in {401, 403}:
            raise SolanaRpcAuthenticationError(
                "Solana RPC authentication failed."
            )

        if response.status_code in RETRYABLE_STATUS_CODES:
            retry_after = _parse_retry_after(response.headers.get("retry-after"))

            if attempt + 1 >= settings.solana_rpc_max_attempts:
                if response.status_code == 429:
                    delay = _retry_delay(settings, attempt, retry_after)
                    advertised_retry = (
                        min(
                            float(retry_after),
                            settings.solana_rpc_retry_max_seconds,
                        )
                        if retry_after is not None
                        else delay
                    )
                    raise SolanaRpcRateLimitError(
                        "Solana RPC rate limit exceeded. Try again later.",
                        retry_after=math.ceil(advertised_retry),
                    )
                if response.status_code in {408, 504}:
                    raise SolanaRpcTimeoutError("Solana RPC timed out.")
                raise SolanaRpcUpstreamError(
                    "Solana RPC is temporarily unavailable."
                )

            await _wait_for_retry(
                settings,
                attempt,
                retry_after,
                deadline,
                deadline_error,
            )
            continue

        if response.status_code != 200:
            raise SolanaRpcUpstreamError(
                "Solana RPC rejected the request."
            )

        try:
            payload = response.json()
        except ValueError as error:
            raise SolanaRpcUpstreamError(
                "Solana RPC returned malformed JSON."
            ) from error

        if not isinstance(payload, dict):
            raise SolanaRpcUpstreamError(
                "Solana RPC returned an invalid response shape."
            )

        if payload.get("error") is not None:
            error_data = payload["error"]
            code = (
                error_data.get("code")
                if isinstance(error_data, dict)
                else None
            )
            if code in {-32429, -32005}:
                if attempt + 1 < settings.solana_rpc_max_attempts:
                    await _wait_for_retry(
                        settings,
                        attempt,
                        None,
                        deadline,
                        deadline_error,
                    )
                    continue
                raise SolanaRpcRateLimitError(
                    "Solana RPC rate limit exceeded. Try again later.",
                    retry_after=math.ceil(
                        _retry_delay(settings, attempt, None)
                    ),
                )
            if code == -32012:
                raise SolanaRpcScanLimitError(
                    "Solana RPC aborted the account scan because the "
                    "provider result limit was exceeded."
                )
            raise SolanaRpcUpstreamError(
                "Solana RPC returned an error response."
            )

        result = payload.get("result")
        if not isinstance(result, (dict, list)):
            raise SolanaRpcUpstreamError(
                "Solana RPC returned an invalid response shape."
            )
        return result

    raise SolanaRpcUpstreamError("Solana RPC request failed.")


def _remaining_seconds(
    deadline: float | None,
    deadline_error: type[WatchtowerError],
) -> float:
    if deadline is None:
        return float("inf")

    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise deadline_error(
            "Solana RPC scan exceeded its configured overall deadline."
        )
    return remaining


async def _wait_for_retry(
    settings: Settings,
    attempt: int,
    retry_after: int | None,
    deadline: float | None,
    deadline_error: type[WatchtowerError],
) -> None:
    delay = _retry_delay(settings, attempt, retry_after)
    remaining = _remaining_seconds(deadline, deadline_error)

    if delay >= remaining:
        raise deadline_error(
            "The scan deadline would be exceeded by the retry delay."
        )

    await asyncio.sleep(delay)


def _retry_delay(
    settings: Settings,
    attempt: int,
    retry_after: int | None,
) -> float:
    exponential = settings.solana_rpc_retry_base_seconds * (2**attempt)
    jitter = random.uniform(0, settings.solana_rpc_retry_base_seconds)
    delay = exponential + jitter

    if retry_after is not None:
        delay = max(delay, float(retry_after))

    return min(delay, settings.solana_rpc_retry_max_seconds)


def _parse_retry_after(value: str | None) -> int | None:
    if value is None:
        return None

    try:
        seconds = float(value)
        return max(math.ceil(seconds), 0)
    except ValueError:
        pass

    try:
        retry_at = parsedate_to_datetime(value)
    except (TypeError, ValueError, OverflowError):
        return None

    if retry_at.tzinfo is None:
        retry_at = retry_at.replace(tzinfo=timezone.utc)
    seconds = (retry_at - datetime.now(timezone.utc)).total_seconds()
    return max(math.ceil(seconds), 0)
