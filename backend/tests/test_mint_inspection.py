import base64
import json
import struct
from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncIterator, Callable
from unittest import IsolatedAsyncioTestCase, TestCase

import httpx
from pydantic import ValidationError

from api.watchtower import get_mint_inspector
from config import Settings
from main import create_app
from watchtower.addresses import encode_base58
from watchtower.mint_inspector import (
    SPL_TOKEN_PROGRAM_ID,
    TOKEN_2022_PROGRAM_ID,
    SolanaMintInspector,
)

TEST_MINT = "So11111111111111111111111111111111111111112"
ORDINARY_MINT = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
AUTHORITY_BYTES = bytes(range(1, 33))
FREEZE_BYTES = bytes(range(33, 65))


def coption(value: bytes | None, *, tag_override: int | None = None) -> bytes:
    if tag_override is not None:
        return struct.pack("<I", tag_override) + bytes(32)

    if value is None:
        return struct.pack("<I", 0) + bytes(32)

    return struct.pack("<I", 1) + value


def base_mint(
    *,
    mint_authority: bytes | None,
    freeze_authority: bytes | None,
    supply: int = 1_234_567_890,
    decimals: int = 6,
    mint_authority_tag: int | None = None,
) -> bytes:
    return (
        coption(mint_authority, tag_override=mint_authority_tag)
        + struct.pack("<Q", supply)
        + struct.pack("<B", decimals)
        + struct.pack("<B", 1)
        + coption(freeze_authority)
    )


def token_2022_mint_with_extensions() -> bytes:
    data = base_mint(
        mint_authority=AUTHORITY_BYTES,
        freeze_authority=None,
        supply=42_000_000,
        decimals=9,
    )
    data += bytes(165 - len(data))
    data += struct.pack("<B", 1)
    data += struct.pack("<HH", 3, 32) + FREEZE_BYTES
    data += struct.pack("<HH", 12, 32) + AUTHORITY_BYTES
    data += struct.pack("<HH", 18, 64) + AUTHORITY_BYTES + FREEZE_BYTES
    data += struct.pack("<HH", 9, 0)
    return data


def rpc_response(
    data: bytes,
    *,
    owner: str = SPL_TOKEN_PROGRAM_ID,
    slot: int = 12345,
) -> dict:
    return {
        "jsonrpc": "2.0",
        "id": 1,
        "result": {
            "context": {"slot": slot},
            "value": {
                "data": [base64.b64encode(data).decode("ascii"), "base64"],
                "executable": False,
                "lamports": 1_461_600,
                "owner": owner,
                "rentEpoch": 0,
                "space": len(data),
            },
        },
    }


@asynccontextmanager
async def test_client(
    handler: Callable[[httpx.Request], httpx.Response],
    *,
    network: str = "mainnet-beta",
    rpc_url: str = "https://api.mainnet-beta.solana.com",
) -> AsyncIterator[httpx.AsyncClient]:
    settings = Settings(
        _env_file=None,
        log_level="CRITICAL",
        solana_network=network,
        solana_rpc_url=rpc_url,
        solana_rpc_timeout_seconds=5,
    )
    upstream_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    inspector = SolanaMintInspector(settings, client=upstream_client)
    application = create_app(settings)
    application.dependency_overrides[get_mint_inspector] = lambda: inspector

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


class MintInspectionTests(IsolatedAsyncioTestCase):
    async def test_inspects_legacy_mint_with_revoked_authorities(self) -> None:
        mint_data = base_mint(
            mint_authority=None,
            freeze_authority=None,
            supply=0,
        )

        def handler(request: httpx.Request) -> httpx.Response:
            body = json.loads(request.content)
            self.assertEqual(body["method"], "getAccountInfo")
            self.assertEqual(body["params"][0], TEST_MINT)
            self.assertEqual(body["params"][1]["encoding"], "base64")
            self.assertEqual(body["params"][1]["commitment"], "confirmed")
            return httpx.Response(200, json=rpc_response(mint_data))

        async with test_client(handler) as client:
            response = await client.post(
                "/api/v1/watchtower/inspect-mint",
                json={"mint_address": f" {TEST_MINT} "},
            )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["account"]["token_program"], "spl-token")
        self.assertEqual(payload["mint_authority"]["status"], "revoked")
        self.assertIsNone(payload["mint_authority"]["address"])
        self.assertEqual(payload["freeze_authority"]["status"], "revoked")
        self.assertEqual(payload["decimals"], 6)
        self.assertEqual(payload["supply_raw"], "0")
        self.assertEqual(payload["supply_ui"], "0.000000")
        self.assertEqual(payload["account"]["slot"], 12345)
        self.assertEqual(payload["extensions"], [])
        self.assertTrue(payload["is_native_mint"])
        self.assertEqual(
            payload["supply_semantics"],
            "native-mint-zero-supply",
        )
        self.assertIn("native token accounts", payload["supply_note"])
        self.assertEqual(payload["source"]["network"], "mainnet-beta")
        self.assertEqual(
            payload["source"]["rpc_host"],
            "api.mainnet-beta.solana.com",
        )
        self.assertEqual(payload["risk_analysis"], "not_provided")

    async def test_ordinary_spl_token_keeps_standard_supply_semantics(
        self,
    ) -> None:
        mint_data = base_mint(
            mint_authority=None,
            freeze_authority=None,
            supply=1_234_567_890,
        )

        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, json=rpc_response(mint_data))

        async with test_client(handler) as client:
            response = await client.post(
                "/api/v1/watchtower/inspect-mint",
                json={"mint_address": ORDINARY_MINT},
            )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertFalse(payload["is_native_mint"])
        self.assertEqual(payload["supply_semantics"], "standard-mint-supply")
        self.assertEqual(payload["supply_raw"], "1234567890")
        self.assertEqual(payload["supply_ui"], "1234.567890")

    async def test_inspects_token_2022_mint_and_extensions(self) -> None:
        mint_data = token_2022_mint_with_extensions()

        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(
                200,
                json=rpc_response(
                    mint_data,
                    owner=TOKEN_2022_PROGRAM_ID,
                    slot=54321,
                ),
            )

        async with test_client(handler) as client:
            response = await client.post(
                "/api/v1/watchtower/inspect-mint",
                json={"mint_address": ORDINARY_MINT},
            )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["account"]["token_program"], "token-2022")
        self.assertEqual(payload["mint_authority"]["status"], "present")
        self.assertEqual(payload["freeze_authority"]["status"], "revoked")
        self.assertEqual(payload["decimals"], 9)
        self.assertEqual(payload["supply_ui"], "0.042000000")

        extensions = {item["name"]: item for item in payload["extensions"]}
        self.assertEqual(
            extensions["MintCloseAuthority"]["details"]["close_authority"],
            encode_base58(FREEZE_BYTES),
        )
        self.assertEqual(
            extensions["PermanentDelegate"]["details"]["delegate"],
            encode_base58(AUTHORITY_BYTES),
        )
        self.assertEqual(
            extensions["MetadataPointer"]["details"]["metadata_address"],
            encode_base58(FREEZE_BYTES),
        )
        self.assertEqual(extensions["NonTransferable"]["data_length"], 0)
        self.assertFalse(payload["is_native_mint"])
        self.assertEqual(payload["supply_semantics"], "standard-mint-supply")

    async def test_mainnet_network_identity_is_reported(self) -> None:
        mint_data = base_mint(mint_authority=None, freeze_authority=None)

        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, json=rpc_response(mint_data))

        async with test_client(
            handler,
            network="mainnet-beta",
            rpc_url="https://api.mainnet-beta.solana.com",
        ) as client:
            response = await client.post(
                "/api/v1/watchtower/inspect-mint",
                json={"mint_address": ORDINARY_MINT},
            )

        self.assertEqual(response.status_code, 200)
        source = response.json()["source"]
        self.assertEqual(source["network"], "mainnet-beta")
        self.assertEqual(source["rpc_host"], "api.mainnet-beta.solana.com")

    async def test_mainnet_rpc_credentials_are_not_returned(self) -> None:
        mint_data = base_mint(mint_authority=None, freeze_authority=None)

        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, json=rpc_response(mint_data))

        async with test_client(
            handler,
            rpc_url=(
                "https://rpc-user:rpc-secret@"
                "solana-mainnet.g.alchemy.com/"
                "solana?api-key=top-secret"
            ),
        ) as client:
            response = await client.post(
                "/api/v1/watchtower/inspect-mint",
                json={"mint_address": ORDINARY_MINT},
            )

        self.assertEqual(response.status_code, 200)
        source = response.json()["source"]
        self.assertEqual(source["network"], "mainnet-beta")
        self.assertEqual(
            source["rpc_host"],
            "solana-mainnet.g.alchemy.com",
        )
        self.assertNotIn("rpc-user", response.text)
        self.assertNotIn("rpc-secret", response.text)
        self.assertNotIn("top-secret", response.text)

    async def test_unknown_authority_tag_returns_unknown_status(self) -> None:
        mint_data = base_mint(
            mint_authority=AUTHORITY_BYTES,
            freeze_authority=None,
            mint_authority_tag=2,
        )

        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, json=rpc_response(mint_data))

        async with test_client(handler) as client:
            response = await client.post(
                "/api/v1/watchtower/inspect-mint",
                json={"mint_address": TEST_MINT},
            )

        self.assertEqual(response.status_code, 200)
        authority = response.json()["mint_authority"]
        self.assertEqual(authority["status"], "unknown")
        self.assertIsNone(authority["address"])

    async def test_unknown_account_returns_not_found(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(
                200,
                json={
                    "jsonrpc": "2.0",
                    "id": 1,
                    "result": {"context": {"slot": 10}, "value": None},
                },
            )

        async with test_client(handler) as client:
            response = await client.post(
                "/api/v1/watchtower/inspect-mint",
                json={"mint_address": TEST_MINT},
            )

        self.assertEqual(response.status_code, 404)

    async def test_invalid_address_does_not_call_rpc(self) -> None:
        calls = 0

        def handler(request: httpx.Request) -> httpx.Response:
            nonlocal calls
            calls += 1
            return httpx.Response(500)

        async with test_client(handler) as client:
            response = await client.post(
                "/api/v1/watchtower/inspect-mint",
                json={"mint_address": "invalid"},
            )

        self.assertEqual(response.status_code, 422)
        self.assertEqual(calls, 0)

    async def test_unsupported_owner_returns_422(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(
                200,
                json=rpc_response(
                    base_mint(mint_authority=None, freeze_authority=None),
                    owner="11111111111111111111111111111111",
                ),
            )

        async with test_client(handler) as client:
            response = await client.post(
                "/api/v1/watchtower/inspect-mint",
                json={"mint_address": TEST_MINT},
            )

        self.assertEqual(response.status_code, 422)


class SolanaNetworkValidationTests(TestCase):
    def test_defaults_to_mainnet_beta_primary_environment(self) -> None:
        settings = Settings(_env_file=None)

        self.assertEqual(settings.solana_network, "mainnet-beta")
        self.assertEqual(
            settings.solana_rpc_url,
            "https://api.mainnet-beta.solana.com",
        )
        self.assertEqual(settings.solana_evidence_max_age_seconds, 300)
        self.assertTrue(settings.trading_history_enabled)
        self.assertEqual(settings.trading_history_window_days, 7)
        self.assertEqual(settings.trading_history_min_observations, 5)
        self.assertEqual(settings.trading_history_max_age_seconds, 172_800)
        self.assertEqual(settings.trading_volume_deviation_multiplier, 3)
        self.assertEqual(
            settings.trading_volume_to_liquidity_warning_ratio,
            5,
        )
        self.assertEqual(
            settings.trading_volume_to_liquidity_critical_ratio,
            10,
        )
        self.assertFalse(settings.watchlist_monitor_enabled)
        self.assertEqual(
            settings.watchlist_monitor_poll_interval_seconds,
            300,
        )

    def test_devnet_selection_is_rejected(self) -> None:
        with self.assertRaises(ValidationError):
            Settings(
                _env_file=None,
                solana_network="devnet",
                solana_rpc_url="https://api.devnet.solana.com",
            )

    def test_environment_examples_default_to_mainnet_beta(self) -> None:
        backend_directory = Path(__file__).resolve().parents[1]
        backend_example = (
            backend_directory / ".env.example"
        ).read_text(encoding="utf-8")
        frontend_example = (
            backend_directory.parent / "frontend" / ".env.example"
        ).read_text(encoding="utf-8")

        self.assertIn("SOLANA_NETWORK=mainnet-beta", backend_example)
        self.assertIn(
            "https://solana-mainnet.g.alchemy.com/v2/"
            "YOUR_ALCHEMY_API_KEY",
            backend_example,
        )
        self.assertNotIn("SOLANA_NETWORK=devnet", backend_example)
        self.assertIn(
            "SENTINEL_AUTH_MODE=local",
            frontend_example,
        )
        self.assertNotRegex(frontend_example, r"(?m)^NEXT_PUBLIC_")

    def test_unsupported_network_overrides_are_rejected(self) -> None:
        with self.assertRaises(ValidationError):
            Settings(
                _env_file=None,
                solana_network="testnet",
                solana_rpc_url="https://api.mainnet-beta.solana.com",
            )
        with self.assertRaises(ValidationError):
            Settings(
                _env_file=None,
                solana_network="custom",
                solana_rpc_url="https://rpc.example.invalid",
            )

    def test_mainnet_rejects_official_devnet_rpc(self) -> None:
        with self.assertRaises(ValidationError):
            Settings(
                _env_file=None,
                solana_network="mainnet-beta",
                solana_rpc_url="https://api.devnet.solana.com",
            )

    def test_mainnet_rejects_malformed_rpc_url(self) -> None:
        with self.assertRaises(ValidationError):
            Settings(
                _env_file=None,
                solana_rpc_url="not-an-absolute-rpc-url",
            )

    def test_trading_threshold_relationships_are_validated(self) -> None:
        with self.assertRaises(ValidationError):
            Settings(
                _env_file=None,
                trading_volume_to_liquidity_warning_ratio=10,
                trading_volume_to_liquidity_critical_ratio=10,
            )
        with self.assertRaises(ValidationError):
            Settings(
                _env_file=None,
                trading_history_window_days=5,
                trading_history_min_observations=6,
            )
