import hashlib
import io
import json
import logging
import re
from contextlib import asynccontextmanager
from typing import AsyncIterator, Callable
from unittest import IsolatedAsyncioTestCase
from unittest.mock import patch

import httpx

from api.schemas.threat_intelligence import IntelligenceSubject
from api.threat_intelligence import get_threat_intelligence_service
from config import Settings
from main import create_app
from threat_intelligence.goplus import (
    GoPlusAccessTokenProvider,
    GoPlusMintIntelligenceAdapter,
)
from threat_intelligence.service import ThreatIntelligenceService

TEST_MINT = "So11111111111111111111111111111111111111112"
TEST_WALLET = "vines1vzrYbzLMRdu58ou5XTby4qAqVRLmqo36NKPTg"
TEST_API_KEY = "test-goplus-secret"
TEST_APP_SECRET = "test-goplus-app-secret"
TEST_ACCESS_TOKEN = "test-goplus-access-token"
FLOW_ACCESS_TOKEN = "flow-access-token-value"

GOPLUS_MINT_RESPONSE = {
    "code": 1,
    "message": "OK",
    "result": {
        TEST_MINT: {
            "mintable": {
                "status": "1",
                "authority": [
                    {
                        "address": TEST_WALLET,
                        "malicious_address": 0,
                    }
                ],
            },
            "freezable": {
                "status": "0",
                "authority": [],
            },
            "metadata_mutable": {
                "status": "1",
                "metadata_upgrade_authority": [
                    {
                        "address": TEST_WALLET,
                        "malicious_address": 0,
                    }
                ],
            },
            "transfer_hook": [],
            "holders": [
                {
                    "address": TEST_WALLET,
                    "balance": "1000",
                    "tag": "exchange",
                }
            ],
            "lp_holders": [
                {
                    "address": TEST_WALLET,
                    "balance": "500",
                    "is_locked": 0,
                }
            ],
            "trusted_token": "0",
        }
    },
}

GOPLUS_WALLET_RESPONSE = {
    "code": 1,
    "message": "OK",
    "result": {
        "phishing_activities": "1",
        "stealing_attack": "0",
        "sanctioned": "1",
        "mixer": "0",
        "data_source": "GoPlus/SlowMist",
    },
}


def settings(
    *,
    api_key: str | None = TEST_API_KEY,
    app_secret: str | None = None,
    access_token: str | None = TEST_ACCESS_TOKEN,
    enabled: bool = True,
    max_attempts: int = 1,
) -> Settings:
    return Settings(
        _env_file=None,
        log_level="CRITICAL",
        goplus_enabled=enabled,
        goplus_api_key=api_key,
        goplus_app_secret=app_secret,
        goplus_access_token=access_token,
        goplus_api_base_url="https://api.gopluslabs.io",
        goplus_timeout_seconds=1,
        goplus_max_attempts=max_attempts,
        goplus_retry_base_seconds=0.1,
        goplus_retry_max_seconds=0.5,
    )


@asynccontextmanager
async def test_client(
    handler: Callable[[httpx.Request], httpx.Response],
    *,
    app_settings: Settings | None = None,
) -> AsyncIterator[httpx.AsyncClient]:
    active_settings = app_settings or settings()
    upstream_client = httpx.AsyncClient(
        transport=httpx.MockTransport(handler)
    )
    service = ThreatIntelligenceService(
        active_settings,
        client=upstream_client,
    )
    application = create_app(active_settings)
    application.dependency_overrides[get_threat_intelligence_service] = (
        lambda: service
    )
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


class GoPlusThreatIntelligenceTests(IsolatedAsyncioTestCase):
    async def test_solana_mint_lookup_is_provider_attributed(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            self.assertEqual(
                request.url.path,
                "/api/v1/solana/token_security",
            )
            self.assertEqual(
                request.url.params["contract_addresses"],
                TEST_MINT,
            )
            self.assertEqual(
                request.headers["Authorization"],
                f"Bearer {TEST_ACCESS_TOKEN}",
            )
            return httpx.Response(200, json=GOPLUS_MINT_RESPONSE)

        async with test_client(handler) as client:
            response = await client.post(
                "/api/v1/threat-intelligence/lookup",
                json={
                    "subject_type": "mint",
                    "address": f"  {TEST_MINT}  ",
                    "network": "mainnet-beta",
                },
            )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["subject"]["address"], TEST_MINT)
        self.assertEqual(payload["subject"]["network"], "mainnet-beta")
        self.assertEqual(payload["verdict"], "no_automatic_verdict")
        provider = payload["providers"][0]
        self.assertEqual(provider["provider"]["provider_id"], "goplus")
        self.assertEqual(provider["freshness"], "unknown")
        self.assertIsNone(provider["provider_risk_score"])
        findings = {item["code"]: item for item in provider["findings"]}
        self.assertIn("GOPLUS_MINTABLE_STATE", findings)
        self.assertIn("GOPLUS_FREEZE_AUTHORITY_STATE", findings)
        self.assertIn("GOPLUS_TOP_TOKEN_HOLDERS", findings)
        self.assertEqual(
            findings["GOPLUS_MINTABLE_STATE"]["claim_type"],
            "third_party_claim",
        )
        self.assertIn(
            "not Watchtower-verified",
            " ".join(provider["coverage"]["limitations"]),
        )
        self.assertNotIn(TEST_API_KEY, response.text)
        self.assertNotIn(TEST_ACCESS_TOKEN, response.text)

    async def test_documented_app_credentials_exchange_access_token(
        self,
    ) -> None:
        calls: list[str] = []

        def handler(request: httpx.Request) -> httpx.Response:
            calls.append(request.url.path)
            if request.url.path == "/api/v1/token":
                payload = json.loads(request.content)
                self.assertEqual(payload["app_key"], TEST_API_KEY)
                self.assertIsInstance(payload["time"], int)
                expected_signature = hashlib.sha1(
                    (
                        f"{TEST_API_KEY}{payload['time']}"
                        f"{TEST_APP_SECRET}"
                    ).encode()
                ).hexdigest()
                self.assertEqual(payload["sign"], expected_signature)
                return httpx.Response(
                    200,
                    json={
                        "code": 1,
                        "message": "OK",
                        "result": {
                            "access_token": TEST_ACCESS_TOKEN,
                            "expires_in": 7200,
                        },
                    },
                )
            self.assertEqual(
                request.url.path,
                "/api/v1/solana/token_security",
            )
            self.assertEqual(
                request.headers["Authorization"],
                f"Bearer {TEST_ACCESS_TOKEN}",
            )
            return httpx.Response(200, json=GOPLUS_MINT_RESPONSE)

        async with test_client(
            handler,
            app_settings=settings(
                access_token=None,
                app_secret=TEST_APP_SECRET,
            ),
        ) as client:
            response = await client.post(
                "/api/v1/threat-intelligence/lookup",
                json={
                    "subject_type": "mint",
                    "address": TEST_MINT,
                },
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            calls,
            ["/api/v1/token", "/api/v1/solana/token_security"],
        )
        self.assertNotIn(TEST_API_KEY, response.text)
        self.assertNotIn(TEST_APP_SECRET, response.text)
        self.assertNotIn(TEST_ACCESS_TOKEN, response.text)

    async def test_access_token_signature_contract_and_input_trimming(
        self,
    ) -> None:
        fixed_time = 1_700_000_000

        def handler(request: httpx.Request) -> httpx.Response:
            self.assertEqual(request.method, "POST")
            self.assertEqual(request.url.path, "/api/v1/token")
            payload = json.loads(request.content)
            self.assertEqual(
                set(payload),
                {"app_key", "time", "sign"},
            )
            self.assertEqual(payload["app_key"], TEST_API_KEY)
            self.assertIs(type(payload["time"]), int)
            self.assertEqual(payload["time"], fixed_time)
            expected_signature = hashlib.sha1(
                (
                    f"{TEST_API_KEY}{fixed_time}{TEST_APP_SECRET}"
                ).encode("utf-8")
            ).hexdigest()
            self.assertEqual(payload["sign"], expected_signature)
            self.assertEqual(
                payload["sign"],
                payload["sign"].lower(),
            )
            self.assertRegex(
                payload["sign"],
                re.compile(r"^[0-9a-f]{40}$"),
            )
            return httpx.Response(
                200,
                json={
                    "code": 1,
                    "message": "OK",
                    "result": {
                        "access_token": TEST_ACCESS_TOKEN,
                        "expires_in": 7200,
                    },
                },
            )

        with patch(
            "threat_intelligence.goplus.time.time",
            return_value=fixed_time + 0.987,
        ):
            upstream_client = httpx.AsyncClient(
                transport=httpx.MockTransport(handler)
            )
            try:
                await GoPlusAccessTokenProvider(
                    settings(
                        api_key=f"  {TEST_API_KEY}  ",
                        app_secret=f"  {TEST_APP_SECRET}  ",
                        access_token=None,
                    )
                ).get_access_token(upstream_client)
            finally:
                await upstream_client.aclose()

    async def test_complete_token_exchange_to_mint_request_contract(
        self,
    ) -> None:
        calls: list[tuple[str, str, str]] = []

        def handler(request: httpx.Request) -> httpx.Response:
            calls.append(
                (
                    request.method,
                    request.url.scheme,
                    request.url.host,
                )
            )
            if request.url.path == "/api/v1/token":
                return httpx.Response(
                    200,
                    json={
                        "code": 1,
                        "message": "OK",
                        "result": {
                            "access_token": f"  {FLOW_ACCESS_TOKEN}  ",
                            "expires_in": 7200,
                        },
                    },
                )

            self.assertEqual(
                request.url.path,
                "/api/v1/solana/token_security",
            )
            self.assertEqual(
                set(request.url.params.keys()),
                {"contract_addresses"},
            )
            self.assertEqual(
                request.url.params["contract_addresses"],
                TEST_MINT,
            )
            authorization_values = request.headers.get_list("authorization")
            self.assertEqual(len(authorization_values), 1)
            self.assertEqual(
                authorization_values[0],
                f"Bearer {FLOW_ACCESS_TOKEN}",
            )
            self.assertFalse(
                authorization_values[0].startswith("Bearer Bearer ")
            )
            self.assertNotIn("app_key", request.headers)
            self.assertNotIn("sign", request.headers)
            self.assertNotIn("time", request.headers)
            self.assertFalse(request.content)
            return httpx.Response(200, json=GOPLUS_MINT_RESPONSE)

        upstream_client = httpx.AsyncClient(
            transport=httpx.MockTransport(handler)
        )
        authenticator = GoPlusAccessTokenProvider(
            settings(
                app_secret=TEST_APP_SECRET,
                access_token=None,
            )
        )
        try:
            adapter = GoPlusMintIntelligenceAdapter(
                settings(
                    app_secret=TEST_APP_SECRET,
                    access_token=None,
                ),
                client=upstream_client,
                authenticator=authenticator,
            )
            result = await adapter.lookup(
                IntelligenceSubject(
                    subject_type="mint",
                    address=TEST_MINT,
                    network="mainnet-beta",
                )
            )
        finally:
            await upstream_client.aclose()

        self.assertEqual(
            calls,
            [
                ("POST", "https", "api.gopluslabs.io"),
                ("GET", "https", "api.gopluslabs.io"),
            ],
        )
        self.assertTrue(result.findings)

    async def test_expired_cached_token_is_not_reused(self) -> None:
        issued_tokens: list[str] = []
        exchange_count = 0

        def handler(request: httpx.Request) -> httpx.Response:
            nonlocal exchange_count
            exchange_count += 1
            issued_tokens.append(f"expiry-token-{exchange_count}")
            return httpx.Response(
                200,
                json={
                    "code": 1,
                    "message": "OK",
                    "result": {
                        "access_token": issued_tokens[-1],
                        "expires_in": 1,
                    },
                },
            )

        upstream_client = httpx.AsyncClient(
            transport=httpx.MockTransport(handler)
        )
        authenticator = GoPlusAccessTokenProvider(
            settings(
                app_secret=TEST_APP_SECRET,
                access_token=None,
            )
        )
        try:
            with patch(
                "threat_intelligence.goplus.time.monotonic",
                side_effect=[1000.0, 1002.0, 1002.0],
            ):
                first = await authenticator.get_access_token(upstream_client)
                second = await authenticator.get_access_token(upstream_client)
        finally:
            await upstream_client.aclose()

        self.assertNotEqual(first, second)
        self.assertEqual(exchange_count, 2)

    async def test_documented_partial_status_returns_partial(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(
                200,
                json={
                    **GOPLUS_MINT_RESPONSE,
                    "code": 2,
                    "message": "Partial data obtained",
                },
            )

        async with test_client(handler) as client:
            response = await client.post(
                "/api/v1/threat-intelligence/lookup",
                json={
                    "subject_type": "mint",
                    "address": TEST_MINT,
                },
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "partial")
        self.assertEqual(
            response.json()["providers"][0]["status"],
            "partial",
        )

    async def test_access_token_failure_is_safely_diagnosed(self) -> None:
        calls: list[str] = []

        def handler(request: httpx.Request) -> httpx.Response:
            calls.append(request.url.path)
            return httpx.Response(
                200,
                json={
                    "code": 4012,
                    "message": (
                        f"Wrong Signature for {TEST_API_KEY} "
                        f"using {TEST_APP_SECRET}"
                    ),
                    "result": None,
                },
            )

        async with test_client(
            handler,
            app_settings=settings(
                access_token=None,
                app_secret=TEST_APP_SECRET,
            ),
        ) as client:
            response = await client.post(
                "/api/v1/threat-intelligence/lookup",
                json={
                    "subject_type": "mint",
                    "address": TEST_MINT,
                },
            )

        self.assertEqual(response.status_code, 503)
        self.assertEqual(calls, ["/api/v1/token"])
        self.assertIn("Provider code: 4012", response.json()["detail"])
        self.assertIn("[redacted]", response.json()["detail"])
        self.assertNotIn(TEST_API_KEY, response.text)
        self.assertNotIn(TEST_APP_SECRET, response.text)

    async def test_provider_failure_diagnostics_are_bounded_and_redacted(
        self,
    ) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(
                200,
                json={
                    "code": 4010,
                    "message": (
                        f"App_key not exist: {TEST_API_KEY}; "
                        f"Authorization: Bearer {TEST_ACCESS_TOKEN}"
                    ),
                    "result": None,
                },
            )

        async with test_client(handler) as client:
            response = await client.post(
                "/api/v1/threat-intelligence/lookup",
                json={
                    "subject_type": "mint",
                    "address": TEST_MINT,
                },
            )

        self.assertEqual(response.status_code, 503)
        detail = response.json()["detail"]
        self.assertIn("Provider code: 4010", detail)
        self.assertIn("Provider message:", detail)
        self.assertIn("[redacted]", detail)
        self.assertNotIn(TEST_API_KEY, response.text)
        self.assertNotIn(TEST_ACCESS_TOKEN, response.text)

    async def test_solana_wallet_lookup_normalizes_risk_flags(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            self.assertEqual(
                request.url.path,
                f"/api/v1/address_security/{TEST_WALLET}",
            )
            self.assertEqual(request.url.params["chain_id"], "solana")
            return httpx.Response(200, json=GOPLUS_WALLET_RESPONSE)

        async with test_client(handler) as client:
            response = await client.post(
                "/api/v1/threat-intelligence/lookup",
                json={
                    "subject_type": "wallet",
                    "address": TEST_WALLET,
                },
            )

        self.assertEqual(response.status_code, 200)
        provider = response.json()["providers"][0]
        findings = {item["code"]: item for item in provider["findings"]}
        self.assertEqual(
            findings["GOPLUS_PHISHING_ACTIVITIES"]["category"],
            "phishing",
        )
        self.assertEqual(
            findings["GOPLUS_SANCTIONED"]["category"],
            "sanctions",
        )
        self.assertNotIn("GOPLUS_STEALING_ATTACK", findings)
        self.assertEqual(
            findings["GOPLUS_ADDRESS_CONTEXT"]["category"],
            "provider_context",
        )
        self.assertNotIn(TEST_API_KEY, response.text)
        self.assertNotIn(TEST_ACCESS_TOKEN, response.text)

    async def test_wallet_without_flags_is_not_labelled_safe(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(
                200,
                json={
                    "code": 1,
                    "result": {
                        "phishing_activities": "0",
                        "stealing_attack": "0",
                    },
                },
            )

        async with test_client(handler) as client:
            response = await client.post(
                "/api/v1/threat-intelligence/lookup",
                json={
                    "subject_type": "wallet",
                    "address": TEST_WALLET,
                },
            )

        payload = response.json()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(payload["providers"][0]["findings"], [])
        limitations = " ".join(
            payload["providers"][0]["coverage"]["limitations"]
        )
        self.assertIn("does not establish", limitations)
        self.assertNotIn('"safe"', response.text.lower())

    async def test_string_success_code_is_accepted(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            payload = {
                **GOPLUS_MINT_RESPONSE,
                "code": "1",
            }
            return httpx.Response(200, json=payload)

        async with test_client(handler) as client:
            response = await client.post(
                "/api/v1/threat-intelligence/lookup",
                json={
                    "subject_type": "mint",
                    "address": TEST_MINT,
                },
            )

        self.assertEqual(response.status_code, 200)

    async def test_missing_fields_are_reported_not_fabricated(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(
                200,
                json={
                    "code": 1,
                    "result": {TEST_MINT: {}},
                },
            )

        async with test_client(handler) as client:
            response = await client.post(
                "/api/v1/threat-intelligence/lookup",
                json={
                    "subject_type": "mint",
                    "address": TEST_MINT,
                },
            )

        provider = response.json()["providers"][0]
        self.assertEqual(response.status_code, 200)
        self.assertEqual(provider["findings"], [])
        self.assertTrue(provider["coverage"]["unavailable_fields"])
        self.assertIn("mintable", provider["coverage"]["unavailable_fields"])

    async def test_non_mainnet_lookup_is_rejected_before_upstream_call(
        self,
    ) -> None:
        calls = 0

        def handler(request: httpx.Request) -> httpx.Response:
            nonlocal calls
            calls += 1
            return httpx.Response(200, json=GOPLUS_MINT_RESPONSE)

        async with test_client(handler) as client:
            response = await client.post(
                "/api/v1/threat-intelligence/lookup",
                json={
                    "subject_type": "mint",
                    "address": TEST_MINT,
                    "network": "devnet",
                },
            )

        self.assertEqual(response.status_code, 422)
        self.assertEqual(calls, 0)

    async def test_invalid_address_is_rejected_before_upstream_call(
        self,
    ) -> None:
        calls = 0

        def handler(request: httpx.Request) -> httpx.Response:
            nonlocal calls
            calls += 1
            return httpx.Response(200, json=GOPLUS_MINT_RESPONSE)

        async with test_client(handler) as client:
            response = await client.post(
                "/api/v1/threat-intelligence/lookup",
                json={
                    "subject_type": "mint",
                    "address": "not-a-solana-key",
                },
            )

        self.assertEqual(response.status_code, 422)
        self.assertEqual(calls, 0)

    async def test_missing_credential_returns_safe_503_without_call(
        self,
    ) -> None:
        calls = 0

        def handler(request: httpx.Request) -> httpx.Response:
            nonlocal calls
            calls += 1
            return httpx.Response(200, json=GOPLUS_MINT_RESPONSE)

        async with test_client(
            handler,
            app_settings=settings(api_key=None, access_token=None),
        ) as client:
            response = await client.post(
                "/api/v1/threat-intelligence/lookup",
                json={
                    "subject_type": "mint",
                    "address": TEST_MINT,
                },
            )

        self.assertEqual(response.status_code, 503)
        self.assertEqual(calls, 0)
        self.assertNotIn(TEST_API_KEY, response.text)
        self.assertNotIn(TEST_ACCESS_TOKEN, response.text)

    async def test_app_key_without_secret_or_token_is_not_sent(
        self,
    ) -> None:
        calls = 0

        def handler(request: httpx.Request) -> httpx.Response:
            nonlocal calls
            calls += 1
            return httpx.Response(200, json=GOPLUS_MINT_RESPONSE)

        async with test_client(
            handler,
            app_settings=settings(
                api_key=TEST_API_KEY,
                app_secret=None,
                access_token=None,
            ),
        ) as client:
            response = await client.post(
                "/api/v1/threat-intelligence/lookup",
                json={
                    "subject_type": "mint",
                    "address": TEST_MINT,
                },
            )

        self.assertEqual(response.status_code, 503)
        self.assertEqual(calls, 0)
        self.assertIn("GOPLUS_APP_SECRET", response.json()["detail"])

    async def test_authentication_failure_is_not_retried(self) -> None:
        calls = 0

        def handler(request: httpx.Request) -> httpx.Response:
            nonlocal calls
            calls += 1
            return httpx.Response(401, json={"message": "invalid key"})

        async with test_client(
            handler,
            app_settings=settings(max_attempts=2),
        ) as client:
            response = await client.post(
                "/api/v1/threat-intelligence/lookup",
                json={
                    "subject_type": "mint",
                    "address": TEST_MINT,
                },
            )

        self.assertEqual(response.status_code, 503)
        self.assertEqual(calls, 1)
        self.assertNotIn(TEST_API_KEY, response.text)
        self.assertNotIn(TEST_ACCESS_TOKEN, response.text)

    async def test_rate_limit_is_bounded_and_exposes_retry_after(
        self,
    ) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(
                429,
                headers={"Retry-After": "30"},
            )

        async with test_client(handler) as client:
            response = await client.post(
                "/api/v1/threat-intelligence/lookup",
                json={
                    "subject_type": "mint",
                    "address": TEST_MINT,
                },
            )

        self.assertEqual(response.status_code, 429)
        self.assertEqual(response.headers["retry-after"], "1")

    async def test_timeout_and_malformed_json_are_safe(self) -> None:
        def timeout_handler(request: httpx.Request) -> httpx.Response:
            raise httpx.ReadTimeout("timed out", request=request)

        async with test_client(timeout_handler) as client:
            timeout_response = await client.post(
                "/api/v1/threat-intelligence/lookup",
                json={
                    "subject_type": "mint",
                    "address": TEST_MINT,
                },
            )

        def malformed_handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, content=b"not-json")

        async with test_client(malformed_handler) as client:
            malformed_response = await client.post(
                "/api/v1/threat-intelligence/lookup",
                json={
                    "subject_type": "mint",
                    "address": TEST_MINT,
                },
            )

        self.assertEqual(timeout_response.status_code, 504)
        self.assertEqual(malformed_response.status_code, 502)
        self.assertNotIn(TEST_API_KEY, timeout_response.text)
        self.assertNotIn(TEST_API_KEY, malformed_response.text)

    async def test_transient_rate_limit_retries_without_secret_leak(
        self,
    ) -> None:
        calls = 0

        def handler(request: httpx.Request) -> httpx.Response:
            nonlocal calls
            calls += 1
            if calls == 1:
                return httpx.Response(429, headers={"Retry-After": "0"})
            return httpx.Response(200, json=GOPLUS_MINT_RESPONSE)

        async def no_sleep(_: float) -> None:
            return None

        async with httpx.AsyncClient(
            transport=httpx.MockTransport(handler)
        ) as upstream:
            adapter = GoPlusMintIntelligenceAdapter(
                settings(max_attempts=2),
                client=upstream,
                sleep=no_sleep,
            )
            result = await adapter.lookup(
                subject=IntelligenceSubject(
                    subject_type="mint",
                    address=TEST_MINT,
                    network="mainnet-beta",
                )
            )

        self.assertEqual(calls, 2)
        self.assertTrue(result.findings)
        self.assertNotIn(TEST_API_KEY, result.model_dump_json())
        self.assertNotIn(TEST_ACCESS_TOKEN, result.model_dump_json())

    async def test_httpx_logs_never_include_goplus_credential(self) -> None:
        stream = io.StringIO()
        handler = logging.StreamHandler(stream)
        logger = logging.getLogger("httpx")
        previous_level = logger.level
        logger.addHandler(handler)
        logger.setLevel(logging.DEBUG)

        def upstream_handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, json=GOPLUS_MINT_RESPONSE)

        try:
            async with httpx.AsyncClient(
                transport=httpx.MockTransport(upstream_handler)
            ) as client:
                await GoPlusMintIntelligenceAdapter(
                    settings(),
                    client=client,
                ).lookup(
                    IntelligenceSubject(
                        subject_type="mint",
                        address=TEST_MINT,
                        network="mainnet-beta",
                    )
                )
        finally:
            logger.removeHandler(handler)
            logger.setLevel(previous_level)

        log_text = stream.getvalue()
        self.assertNotIn(TEST_API_KEY, log_text)
        self.assertNotIn(TEST_ACCESS_TOKEN, log_text)

    async def test_endpoint_is_in_openapi_schema(self) -> None:
        application = create_app(settings())
        paths = application.openapi()["paths"]
        self.assertIn(
            "/api/v1/threat-intelligence/lookup",
            paths,
        )
