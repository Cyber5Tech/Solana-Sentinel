import asyncio
import base64
import logging
import struct
from pathlib import Path
from unittest import IsolatedAsyncioTestCase, TestCase
from unittest.mock import AsyncMock, patch

import httpx

from api.schemas.holder_analysis import HolderAnalysisResponse
from config import Settings
from logging_config import configure_logging
from watchtower.errors import (
    HolderAnalysisDeadlineError,
    SolanaRpcAuthenticationError,
    SolanaRpcRateLimitError,
    SolanaRpcScanLimitError,
)
from watchtower.holder_analysis import HolderAnalysisService
from watchtower.mint_inspector import SolanaMintInspector
from watchtower.solana_rpc import post_solana_rpc

SECRET = "never-print-this-alchemy-key"
RPC_URL = f"https://solana-mainnet.g.alchemy.com/v2/{SECRET}"
MINT = "So11111111111111111111111111111111111111112"


class CaptureHandler(logging.Handler):
    def __init__(self) -> None:
        super().__init__()
        self.messages: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.messages.append(record.getMessage())


def settings(**overrides) -> Settings:
    values = {
        "_env_file": None,
        "solana_network": "mainnet-beta",
        "solana_rpc_url": RPC_URL,
        "solana_rpc_timeout_seconds": 30,
        "holder_analysis_timeout_seconds": 100,
        "solana_rpc_max_attempts": 3,
        "solana_rpc_retry_base_seconds": 0.1,
        "solana_rpc_retry_max_seconds": 1,
        "log_level": "CRITICAL",
    }
    values.update(overrides)
    return Settings(**values)


def mint_account_response() -> dict:
    data = (
        struct.pack("<I", 0)
        + bytes(32)
        + struct.pack("<Q", 0)
        + struct.pack("<B", 9)
        + struct.pack("<B", 1)
        + struct.pack("<I", 0)
        + bytes(32)
    )
    return {
        "jsonrpc": "2.0",
        "id": 1,
        "result": {
            "context": {"slot": 10},
            "value": {
                "data": [base64.b64encode(data).decode("ascii"), "base64"],
                "executable": False,
                "lamports": 1000,
                "owner": "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA",
                "rentEpoch": 0,
                "space": len(data),
            },
        },
    }


class SolanaRpcResilienceTests(IsolatedAsyncioTestCase):
    async def test_httpx_logs_never_include_rpc_secret(self) -> None:
        configure_logging("INFO")
        capture = CaptureHandler()
        logger = logging.getLogger("httpx")
        logger.addHandler(capture)

        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, json=mint_account_response())

        client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        try:
            await SolanaMintInspector(settings(), client=client).inspect(MINT)
        finally:
            logger.removeHandler(capture)
            await client.aclose()

        self.assertFalse(any(SECRET in message for message in capture.messages))

    async def test_retry_succeeds_after_temporary_429(self) -> None:
        calls = 0

        def handler(request: httpx.Request) -> httpx.Response:
            nonlocal calls
            calls += 1
            if calls == 1:
                return httpx.Response(
                    429,
                    headers={"Retry-After": "2"},
                    json={"error": "temporary"},
                )
            return httpx.Response(
                200,
                json={"jsonrpc": "2.0", "id": 1, "result": {"value": 1}},
            )

        delays: list[float] = []

        async def capture_sleep(delay: float) -> None:
            delays.append(delay)

        client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        try:
            with patch(
                "watchtower.solana_rpc.asyncio.sleep",
                new=AsyncMock(side_effect=capture_sleep),
            ):
                result = await post_solana_rpc(
                    client,
                    settings(),
                    "getAccountInfo",
                    [MINT, {"encoding": "base64"}],
                )
        finally:
            await client.aclose()

        self.assertEqual(result["value"], 1)
        self.assertEqual(calls, 2)
        self.assertTrue(delays)
        self.assertLessEqual(max(delays), 1)

    async def test_retry_succeeds_after_transient_server_error(self) -> None:
        calls = 0

        def handler(request: httpx.Request) -> httpx.Response:
            nonlocal calls
            calls += 1
            if calls == 1:
                return httpx.Response(503, json={"error": "temporary"})
            return httpx.Response(
                200,
                json={"jsonrpc": "2.0", "id": 1, "result": {"value": 1}},
            )

        client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        try:
            with patch(
                "watchtower.solana_rpc.asyncio.sleep",
                new=AsyncMock(),
            ):
                result = await post_solana_rpc(
                    client,
                    settings(),
                    "getHealth",
                    [],
                )
        finally:
            await client.aclose()

        self.assertEqual(result["value"], 1)
        self.assertEqual(calls, 2)

    async def test_retry_exhaustion_is_bounded_and_respects_header(self) -> None:
        calls = 0

        def handler(request: httpx.Request) -> httpx.Response:
            nonlocal calls
            calls += 1
            return httpx.Response(
                429,
                headers={"Retry-After": "30"},
                json={"error": "rate limited"},
            )

        delays: list[float] = []

        async def capture_sleep(delay: float) -> None:
            delays.append(delay)

        client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        try:
            with patch(
                "watchtower.solana_rpc.asyncio.sleep",
                new=AsyncMock(side_effect=capture_sleep),
            ):
                with self.assertRaises(SolanaRpcRateLimitError) as raised:
                    await post_solana_rpc(client, settings(), "getHealth", [])
        finally:
            await client.aclose()

        self.assertEqual(calls, 3)
        self.assertTrue(delays)
        self.assertLessEqual(max(delays), 1)
        self.assertIsNotNone(raised.exception.retry_after)
        self.assertLessEqual(raised.exception.retry_after, 1)

    async def test_authentication_failure_is_not_retried(self) -> None:
        calls = 0

        def handler(request: httpx.Request) -> httpx.Response:
            nonlocal calls
            calls += 1
            return httpx.Response(401, json={"error": "invalid key"})

        client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        try:
            with self.assertRaises(SolanaRpcAuthenticationError):
                await post_solana_rpc(client, settings(), "getHealth", [])
        finally:
            await client.aclose()

        self.assertEqual(calls, 1)

    async def test_provider_scan_limit_is_explicit_and_not_retried(self) -> None:
        calls = 0

        def handler(request: httpx.Request) -> httpx.Response:
            nonlocal calls
            calls += 1
            return httpx.Response(
                200,
                json={
                    "jsonrpc": "2.0",
                    "id": 1,
                    "error": {
                        "code": -32012,
                        "message": "scan aborted: accumulated scan results exceeded the limit",
                    },
                },
            )

        client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        try:
            with self.assertRaises(SolanaRpcScanLimitError):
                await post_solana_rpc(
                    client,
                    settings(),
                    "getTokenLargestAccounts",
                    [MINT, {"commitment": "confirmed"}],
                )
        finally:
            await client.aclose()

        self.assertEqual(calls, 1)

    async def test_holder_analysis_overall_deadline_is_enforced(self) -> None:
        async def handler(request: httpx.Request) -> httpx.Response:
            await asyncio.sleep(0.2)
            return httpx.Response(200, json=mint_account_response())

        client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        service = HolderAnalysisService(
            settings(holder_analysis_timeout_seconds=0.05),
            client=client,
        )
        try:
            with self.assertRaises(HolderAnalysisDeadlineError):
                await service.analyze(MINT)
        finally:
            await client.aclose()


class TimeoutCoordinationTests(TestCase):
    def test_frontend_proxy_timeout_exceeds_backend_deadline(self) -> None:
        backend = settings()
        env_path = (
            Path(__file__).resolve().parents[2]
            / "frontend"
            / ".env.example"
        )
        proxy_timeout_ms = next(
            int(line.split("=", 1)[1])
            for line in env_path.read_text(encoding="utf-8").splitlines()
            if line.startswith("HOLDER_ANALYSIS_PROXY_TIMEOUT_MS=")
        )

        self.assertGreater(
            proxy_timeout_ms / 1000,
            backend.holder_analysis_timeout_seconds,
        )
