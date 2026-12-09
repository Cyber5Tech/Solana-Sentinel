import copy
import subprocess
import sys
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import AsyncIterator, Callable
from unittest import IsolatedAsyncioTestCase, TestCase

import httpx

from api.watchtower import get_token_scanner
from config import Settings
from main import create_app
from watchtower.scanner import TokenScanner

TEST_MINT = "8J69rbLTzWWgUJziFY8jeu5tDwEPBwUz4pKBMr5rpump"
TEST_API_KEY = "test-coingecko-key"

COINGECKO_TOKEN_RESPONSE = {
    "data": {
        "id": f"solana_{TEST_MINT}",
        "type": "token",
        "attributes": {
            "address": TEST_MINT,
            "name": "Wojak",
            "symbol": "WOJAK",
            "decimals": 6,
            "image_url": "https://example.com/wojak.png",
            "coingecko_coin_id": "wojak-4",
            "total_supply": "999846202569505.0",
            "normalized_total_supply": "999846202.569505",
            "price_usd": "0.002108045566",
            "fdv_usd": "2107721.35423239",
            "total_reserve_in_usd": "324836.6973243275",
            "volume_usd": {"h24": "235212.154504941"},
            "market_cap_usd": "2107721.3542324",
            "last_trade_timestamp": "1790730160",
        },
        "relationships": {
            "top_pools": {
                "data": [
                    {
                        "id": "solana_FDrY5i5kuadZ1ik8gPS26qjj9Rw9mpufXMegGC2HNSP7",
                        "type": "pool",
                    }
                ]
            }
        },
    },
    "included": [
        {
            "id": "solana_FDrY5i5kuadZ1ik8gPS26qjj9Rw9mpufXMegGC2HNSP7",
            "type": "pool",
            "attributes": {
                "base_token_price_usd": "0.00210804556622384",
                "base_token_balance": "89850308.783025",
                "base_token_liquidity_usd": "189262.497776893",
                "quote_token_price_usd": "119.104353060718",
                "quote_token_balance": "1587.903236302",
                "quote_token_liquidity_usd": "188980.358123107",
                "address": "FDrY5i5kuadZ1ik8gPS26qjj9Rw9mpufXMegGC2HNSP7",
                "name": "WOJAK / SOL",
                "pool_created_at": "2025-11-03T20:41:29Z",
                "price_change_percentage": {"h24": "-18.37"},
                "transactions": {
                    "h24": {
                        "buys": 133,
                        "sells": 103,
                        "buyers": 85,
                        "sellers": 73,
                        "unique_traders": 136,
                    }
                },
                "volume_usd": {"h24": "196594.914390978"},
                "reserve_in_usd": "378242.8559",
                "last_trade_timestamp": "1790730702",
            },
            "relationships": {
                "base_token": {
                    "data": {"id": f"solana_{TEST_MINT}", "type": "token"}
                },
                "quote_token": {
                    "data": {
                        "id": "solana_So11111111111111111111111111111111111111112",
                        "type": "token",
                    }
                },
                "dex": {
                    "data": {"id": "pumpswap", "type": "dex"}
                },
            },
        }
    ],
}


@asynccontextmanager
async def test_client(
    handler: Callable[[httpx.Request], httpx.Response],
    *,
    api_key: str | None = TEST_API_KEY,
    trading_history_enabled: bool = False,
) -> AsyncIterator[httpx.AsyncClient]:
    settings = Settings(
        _env_file=None,
        log_level="CRITICAL",
        coingecko_api_key=api_key,
        coingecko_api_base_url="https://pro-api.coingecko.com/api/v3",
        trading_history_enabled=trading_history_enabled,
    )
    upstream_client = httpx.AsyncClient(
        transport=httpx.MockTransport(handler),
    )
    scanner = TokenScanner(settings, client=upstream_client)
    application = create_app(settings)
    application.dependency_overrides[get_token_scanner] = lambda: scanner

    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(
                app=application,
                raise_app_exceptions=False,
            ),
            base_url="http://testserver",
        ) as client:
            yield client
    finally:
        await upstream_client.aclose()


class WatchtowerScanTests(IsolatedAsyncioTestCase):
    async def test_scan_normalizes_data_and_matches_base_token(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            self.assertEqual(
                request.url.path,
                f"/api/v3/onchain/networks/solana/tokens/{TEST_MINT}",
            )
            self.assertEqual(request.url.params["include"], "top_pools")
            self.assertEqual(
                request.url.params["include_composition"],
                "true",
            )
            self.assertEqual(
                request.headers["x-cg-pro-api-key"],
                TEST_API_KEY,
            )
            return httpx.Response(200, json=COINGECKO_TOKEN_RESPONSE)

        async with test_client(handler) as client:
            response = await client.post(
                "/api/v1/watchtower/scan",
                json={"mint_address": f"  {TEST_MINT}  "},
            )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["mint_address"], TEST_MINT)
        self.assertEqual(payload["token"]["name"], "Wojak")
        self.assertEqual(payload["token"]["symbol"], "WOJAK")
        self.assertEqual(payload["market"]["price_usd"], "0.002108045566")
        self.assertEqual(payload["liquidity"]["total_reserve_usd"], "324836.6973243275")
        self.assertEqual(
            payload["trading_activity"]["volume_24h_usd"],
            "235212.154504941",
        )
        self.assertEqual(payload["top_pools"][0]["name"], "WOJAK / SOL")
        self.assertEqual(payload["top_pools"][0]["dex_id"], "pumpswap")
        self.assertEqual(payload["top_pools"][0]["requested_token_side"], "base")
        self.assertEqual(
            payload["top_pools"][0]["transactions_24h"]["unique_traders"],
            136,
        )
        self.assertEqual(payload["source"]["network"], "solana")
        self.assertEqual(payload["risk_analysis"], "not_provided")
        self.assertEqual(payload["unavailable_fields"], [])

    async def test_scan_collects_completed_day_volume_baseline(self) -> None:
        history_calls = 0

        def handler(request: httpx.Request) -> httpx.Response:
            nonlocal history_calls
            if request.url.path.endswith("/ohlcv/day"):
                history_calls += 1
                self.assertEqual(
                    request.url.path,
                    (
                        "/api/v3/onchain/networks/solana/pools/"
                        "FDrY5i5kuadZ1ik8gPS26qjj9Rw9mpufXMegGC2HNSP7"
                        "/ohlcv/day"
                    ),
                )
                self.assertEqual(
                    request.url.params["include_empty_intervals"],
                    "true",
                )
                now = datetime.now(timezone.utc).date()
                values = [10, 20, 30, 40, 50, 60, 70]
                rows = [
                    [
                        int(
                            datetime.combine(
                                now - timedelta(days=offset),
                                datetime.min.time(),
                                tzinfo=timezone.utc,
                            ).timestamp()
                        ),
                        1,
                        1,
                        1,
                        1,
                        value,
                    ]
                    for offset, value in zip(
                        range(7, 0, -1),
                        values,
                        strict=True,
                    )
                ]
                return httpx.Response(
                    200,
                    json={
                        "data": {
                            "id": f"solana_{TEST_MINT}",
                            "type": "ohlcv_request_response",
                            "attributes": {"ohlcv_list": rows},
                        }
                    },
                )
            return httpx.Response(200, json=COINGECKO_TOKEN_RESPONSE)

        async with test_client(
            handler,
            trading_history_enabled=True,
        ) as client:
            response = await client.post(
                "/api/v1/watchtower/scan",
                json={"mint_address": TEST_MINT},
            )

        self.assertEqual(response.status_code, 200)
        baseline = response.json()["trading_activity"]["volume_baseline"]
        self.assertEqual(history_calls, 1)
        self.assertEqual(baseline["observation_count"], 7)
        self.assertEqual(baseline["window_days"], 7)
        self.assertEqual(baseline["baseline_volume_24h_usd"], "40")
        self.assertEqual(
            baseline["methodology"],
            "median_completed_daily_volume",
        )
        self.assertEqual(
            baseline["source"],
            "CoinGecko Onchain pool OHLCV",
        )

    async def test_history_failure_keeps_current_market_data(self) -> None:
        history_calls = 0

        def handler(request: httpx.Request) -> httpx.Response:
            nonlocal history_calls
            if request.url.path.endswith("/ohlcv/day"):
                history_calls += 1
                return httpx.Response(401, json={"error": "unauthorized"})
            return httpx.Response(200, json=COINGECKO_TOKEN_RESPONSE)

        async with test_client(
            handler,
            trading_history_enabled=True,
        ) as client:
            response = await client.post(
                "/api/v1/watchtower/scan",
                json={"mint_address": TEST_MINT},
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(history_calls, 1)
        payload = response.json()
        self.assertIsNone(
            payload["trading_activity"]["volume_baseline"]
        )
        self.assertTrue(
            any(
                item["field"] == "trading_activity.volume_baseline"
                and "authentication_error" in item["reason"]
                for item in payload["unavailable_fields"]
            )
        )

    async def test_insufficient_history_does_not_fabricate_baseline(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path.endswith("/ohlcv/day"):
                now = datetime.now(timezone.utc).date()
                rows = [
                    [
                        int(
                            datetime.combine(
                                now - timedelta(days=offset),
                                datetime.min.time(),
                                tzinfo=timezone.utc,
                            ).timestamp()
                        ),
                        1,
                        1,
                        1,
                        1,
                        100,
                    ]
                    for offset in range(4, 0, -1)
                ]
                return httpx.Response(
                    200,
                    json={
                        "data": {
                            "id": f"solana_{TEST_MINT}",
                            "type": "ohlcv_request_response",
                            "attributes": {"ohlcv_list": rows},
                        }
                    },
                )
            return httpx.Response(200, json=COINGECKO_TOKEN_RESPONSE)

        async with test_client(
            handler,
            trading_history_enabled=True,
        ) as client:
            response = await client.post(
                "/api/v1/watchtower/scan",
                json={"mint_address": TEST_MINT},
            )

        self.assertEqual(response.status_code, 200)
        baseline = response.json()["trading_activity"]["volume_baseline"]
        self.assertEqual(baseline["observation_count"], 4)
        self.assertIsNone(baseline["baseline_volume_24h_usd"])

    async def test_scan_matches_requested_token_as_quote_token(self) -> None:
        response_payload = copy.deepcopy(COINGECKO_TOKEN_RESPONSE)
        relationships = response_payload["included"][0]["relationships"]
        relationships["base_token"]["data"]["id"] = (
            "solana_2HeAfXbSTiEhbW4ENtScdwYonXzf1CMt3NJQv4ZVtUg7"
        )
        relationships["quote_token"]["data"]["id"] = f"solana_{TEST_MINT}"

        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, json=response_payload)

        async with test_client(handler) as client:
            response = await client.post(
                "/api/v1/watchtower/scan",
                json={"mint_address": TEST_MINT},
            )

        self.assertEqual(response.status_code, 200)
        pool = response.json()["top_pools"][0]
        self.assertEqual(pool["requested_token_side"], "quote")
        self.assertEqual(pool["dex_id"], "pumpswap")
        self.assertEqual(pool["quote_token_id"], f"solana_{TEST_MINT}")

    async def test_missing_relationship_does_not_guess_token_side(self) -> None:
        response_payload = copy.deepcopy(COINGECKO_TOKEN_RESPONSE)
        relationships = response_payload["included"][0]["relationships"]
        relationships.pop("quote_token")

        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, json=response_payload)

        async with test_client(handler) as client:
            response = await client.post(
                "/api/v1/watchtower/scan",
                json={"mint_address": TEST_MINT},
            )

        self.assertEqual(response.status_code, 200)
        pool = response.json()["top_pools"][0]
        self.assertEqual(pool["base_token_id"], f"solana_{TEST_MINT}")
        self.assertIsNone(pool["quote_token_id"])
        self.assertIsNone(pool["requested_token_side"])
        self.assertEqual(pool["dex_id"], "pumpswap")

    async def test_invalid_mint_address_is_rejected_before_upstream_call(
        self,
    ) -> None:
        calls = 0

        def handler(request: httpx.Request) -> httpx.Response:
            nonlocal calls
            calls += 1
            return httpx.Response(500)

        async with test_client(handler) as client:
            response = await client.post(
                "/api/v1/watchtower/scan",
                json={"mint_address": "not-a-solana-address"},
            )

        self.assertEqual(response.status_code, 422)
        self.assertEqual(calls, 0)

    async def test_missing_values_remain_null_and_include_explanations(
        self,
    ) -> None:
        response_payload = copy.deepcopy(COINGECKO_TOKEN_RESPONSE)
        response_payload["data"]["attributes"]["price_usd"] = None
        response_payload["data"]["attributes"]["market_cap_usd"] = None
        response_payload.pop("included")

        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, json=response_payload)

        async with test_client(handler) as client:
            response = await client.post(
                "/api/v1/watchtower/scan",
                json={"mint_address": TEST_MINT},
            )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertIsNone(payload["market"]["price_usd"])
        self.assertIsNone(payload["market"]["market_cap_usd"])
        self.assertEqual(payload["top_pools"], [])
        unavailable = {
            item["field"]: item["reason"]
            for item in payload["unavailable_fields"]
        }
        self.assertIn("market.price_usd", unavailable)
        self.assertIn("market.market_cap_usd", unavailable)
        self.assertIn("top_pools", unavailable)

    async def test_unsupported_token_maps_to_not_found(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(404, json={"error": "not found"})

        async with test_client(handler) as client:
            response = await client.post(
                "/api/v1/watchtower/scan",
                json={"mint_address": TEST_MINT},
            )

        self.assertEqual(response.status_code, 404)
        self.assertIn("not found", response.json()["detail"])

    async def test_rate_limit_maps_to_429_with_retry_after(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(
                429,
                headers={"Retry-After": "30"},
                json={"error": "rate limited"},
            )

        async with test_client(handler) as client:
            response = await client.post(
                "/api/v1/watchtower/scan",
                json={"mint_address": TEST_MINT},
            )

        self.assertEqual(response.status_code, 429)
        self.assertEqual(response.headers["retry-after"], "30")

    async def test_authentication_failure_maps_to_service_unavailable(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(401, json={"error": "invalid key"})

        async with test_client(handler) as client:
            response = await client.post(
                "/api/v1/watchtower/scan",
                json={"mint_address": TEST_MINT},
            )

        self.assertEqual(response.status_code, 503)
        self.assertNotIn("test-coingecko-key", response.text)

    async def test_timeout_maps_to_gateway_timeout(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            raise httpx.ReadTimeout("CoinGecko timeout", request=request)

        async with test_client(handler) as client:
            response = await client.post(
                "/api/v1/watchtower/scan",
                json={"mint_address": TEST_MINT},
            )

        self.assertEqual(response.status_code, 504)

    async def test_upstream_error_maps_to_bad_gateway(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(500, json={"error": "internal"})

        async with test_client(handler) as client:
            response = await client.post(
                "/api/v1/watchtower/scan",
                json={"mint_address": TEST_MINT},
            )

        self.assertEqual(response.status_code, 502)

    async def test_malformed_json_maps_to_bad_gateway(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(
                200,
                content=b"not-json",
                headers={"content-type": "application/json"},
            )

        async with test_client(handler) as client:
            response = await client.post(
                "/api/v1/watchtower/scan",
                json={"mint_address": TEST_MINT},
            )

        self.assertEqual(response.status_code, 502)

    async def test_missing_api_key_maps_to_service_unavailable(self) -> None:
        calls = 0

        def handler(request: httpx.Request) -> httpx.Response:
            nonlocal calls
            calls += 1
            return httpx.Response(200, json=COINGECKO_TOKEN_RESPONSE)

        async with test_client(handler, api_key=None) as client:
            response = await client.post(
                "/api/v1/watchtower/scan",
                json={"mint_address": TEST_MINT},
            )

        self.assertEqual(response.status_code, 503)
        self.assertEqual(calls, 0)


class WatchtowerImportTests(TestCase):
    def test_scanner_imports_without_fastapi_startup_order(self) -> None:
        backend_dir = Path(__file__).resolve().parents[1]
        result = subprocess.run(
            [
                sys.executable,
                "-B",
                "-c",
                (
                    "from watchtower.scanner import TokenScanner; "
                    "print(TokenScanner.__name__)"
                ),
            ],
            cwd=backend_dir,
            capture_output=True,
            text=True,
            check=False,
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "TokenScanner")
