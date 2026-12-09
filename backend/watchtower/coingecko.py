from typing import Any
from urllib.parse import urlsplit

import httpx

from config import Settings

from .errors import (
    CoinGeckoAuthenticationError,
    CoinGeckoRateLimitError,
    CoinGeckoTimeoutError,
    CoinGeckoUpstreamError,
    InvalidCoinGeckoResponseError,
    TokenNotFoundError,
    WatchtowerConfigurationError,
)

SOLANA_NETWORK_ID = "solana"
PRO_API_HOST = "pro-api.coingecko.com"
DEMO_API_HOST = "api.coingecko.com"


class CoinGeckoOnchainClient:
    """Minimal CoinGecko Onchain client for Solana token data."""

    def __init__(
        self,
        settings: Settings,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self.settings = settings
        self.client = client

    def _request_configuration(self) -> tuple[str, dict[str, str]]:
        api_key = (self.settings.coingecko_api_key or "").strip()

        if not api_key:
            raise WatchtowerConfigurationError(
                "CoinGecko API access is not configured."
            )

        base_url = self.settings.coingecko_api_base_url.rstrip("/")
        parsed_url = urlsplit(base_url)

        if parsed_url.scheme != "https":
            raise WatchtowerConfigurationError(
                "CoinGecko API base URL must use HTTPS."
            )

        if parsed_url.hostname == PRO_API_HOST:
            auth_header = "x-cg-pro-api-key"
        elif parsed_url.hostname == DEMO_API_HOST:
            auth_header = "x-cg-demo-api-key"
        else:
            raise WatchtowerConfigurationError(
                "CoinGecko API base URL must use an official CoinGecko host."
            )

        headers = {
            "accept": "application/json",
            auth_header: api_key,
        }
        return base_url, headers

    async def fetch_solana_token(self, mint_address: str) -> dict[str, Any]:
        """Fetch one Solana token with its top pools from CoinGecko."""

        base_url, headers = self._request_configuration()
        endpoint = (
            f"{base_url}/onchain/networks/{SOLANA_NETWORK_ID}"
            f"/tokens/{mint_address}"
        )
        params = {
            "include": "top_pools",
            "include_composition": "true",
        }

        if self.client is not None:
            return await self._request(self.client, endpoint, headers, params)

        async with httpx.AsyncClient(
            timeout=self.settings.coingecko_timeout_seconds,
        ) as client:
            return await self._request(client, endpoint, headers, params)

    async def fetch_solana_pool_ohlcv(
        self,
        pool_address: str,
        *,
        before_timestamp: int,
    ) -> dict[str, Any]:
        """Fetch daily OHLCV history for one top pool."""

        base_url, headers = self._request_configuration()
        endpoint = (
            f"{base_url}/onchain/networks/{SOLANA_NETWORK_ID}"
            f"/pools/{pool_address}/ohlcv/day"
        )
        params = {
            "before_timestamp": str(before_timestamp),
            "include_empty_intervals": "true",
        }

        if self.client is not None:
            return await self._request(self.client, endpoint, headers, params)

        async with httpx.AsyncClient(
            timeout=self.settings.coingecko_timeout_seconds,
        ) as client:
            return await self._request(client, endpoint, headers, params)

    async def _request(
        self,
        client: httpx.AsyncClient,
        endpoint: str,
        headers: dict[str, str],
        params: dict[str, str],
    ) -> dict[str, Any]:
        try:
            response = await client.get(endpoint, headers=headers, params=params)
        except httpx.TimeoutException as error:
            raise CoinGeckoTimeoutError(
                "CoinGecko did not respond before the configured timeout."
            ) from error
        except httpx.RequestError as error:
            raise CoinGeckoUpstreamError(
                "CoinGecko could not be reached."
            ) from error

        if response.status_code == 404:
            raise TokenNotFoundError(
                "Token was not found in CoinGecko Onchain data."
            )

        if response.status_code in {401, 403}:
            raise CoinGeckoAuthenticationError(
                "CoinGecko API authentication failed."
            )

        if response.status_code == 429:
            retry_after = _parse_retry_after(response.headers.get("retry-after"))
            raise CoinGeckoRateLimitError(
                "CoinGecko rate limit exceeded. Try again later.",
                retry_after=retry_after,
            )

        if response.status_code in {408, 504}:
            raise CoinGeckoTimeoutError(
                "CoinGecko timed out while processing the request."
            )

        if response.status_code >= 500:
            raise CoinGeckoUpstreamError(
                "CoinGecko is currently unavailable."
            )

        if response.status_code != 200:
            raise CoinGeckoUpstreamError(
                "CoinGecko rejected the token data request."
            )

        try:
            payload = response.json()
        except ValueError as error:
            raise InvalidCoinGeckoResponseError(
                "CoinGecko returned malformed JSON."
            ) from error

        if not isinstance(payload, dict):
            raise InvalidCoinGeckoResponseError(
                "CoinGecko returned an invalid response shape."
            )

        return payload


def _parse_retry_after(value: str | None) -> int | None:
    if value is None:
        return None

    try:
        seconds = int(value)
    except ValueError:
        return None

    return max(seconds, 0)
