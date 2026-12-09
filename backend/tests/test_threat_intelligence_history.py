import sqlite3
import tempfile
from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncIterator, Callable
from unittest import IsolatedAsyncioTestCase

import httpx

from api.threat_intelligence import get_threat_intelligence_service
from config import Settings
from main import create_app
from storage import AlertRepository
from storage.database import SCHEMA_VERSION
from storage.intelligence_repository import IntelligenceRepository
from tests.test_alerts import request
from tests.test_threat_intelligence import (
    GOPLUS_MINT_RESPONSE,
    TEST_ACCESS_TOKEN,
    TEST_MINT,
)
from threat_intelligence.service import ThreatIntelligenceService


def history_settings(database_path: Path) -> Settings:
    return Settings(
        _env_file=None,
        log_level="CRITICAL",
        goplus_enabled=True,
        goplus_access_token=TEST_ACCESS_TOKEN,
        goplus_api_base_url="https://api.gopluslabs.io",
        goplus_timeout_seconds=1,
        goplus_max_attempts=1,
        database_path=database_path,
    )


@asynccontextmanager
async def history_client(
    handler: Callable[[httpx.Request], httpx.Response],
    *,
    settings: Settings,
) -> AsyncIterator[httpx.AsyncClient]:
    alert_repository = AlertRepository(settings.database_path)
    intelligence_repository = IntelligenceRepository(
        alert_repository.database
    )
    upstream = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    service = ThreatIntelligenceService(
        settings,
        client=upstream,
        repository=intelligence_repository,
    )
    application = create_app(
        settings,
        alert_repository=alert_repository,
    )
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
        await upstream.aclose()


class ThreatIntelligenceHistoryTests(IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.database_path = (
            Path(self.temporary_directory.name) / "intelligence.db"
        )
        self.settings = history_settings(self.database_path)

    def tearDown(self) -> None:
        self.temporary_directory.cleanup()

    async def test_migration_six_creates_history_tables(self) -> None:
        repository = AlertRepository(self.database_path)
        with repository.database.connect() as connection:
            versions = [
                row["version"]
                for row in connection.execute(
                    "SELECT version FROM schema_migrations ORDER BY version"
                )
            ]
            tables = {
                row["name"]
                for row in connection.execute(
                    """
                    SELECT name FROM sqlite_master
                    WHERE type = 'table'
                    """
                )
            }

        self.assertEqual(versions, list(range(1, SCHEMA_VERSION + 1)))
        self.assertIn("intelligence_lookups", tables)
        self.assertIn("intelligence_provider_observations", tables)

    async def test_complete_lookup_persists_history_and_detail(self) -> None:
        def handler(request_value: httpx.Request) -> httpx.Response:
            return httpx.Response(200, json=GOPLUS_MINT_RESPONSE)

        async with history_client(
            handler,
            settings=self.settings,
        ) as client:
            created = await client.post(
                "/api/v1/threat-intelligence/lookup",
                json={
                    "subject_type": "mint",
                    "address": TEST_MINT,
                    "network": "mainnet-beta",
                },
            )
            lookup_id = created.json()["lookup_id"]
            history = await client.get(
                "/api/v1/threat-intelligence/history"
            )
            detail = await client.get(
                f"/api/v1/threat-intelligence/history/{lookup_id}"
            )

        self.assertEqual(created.status_code, 200)
        self.assertEqual(history.status_code, 200)
        self.assertEqual(history.json()["total"], 1)
        self.assertEqual(
            history.json()["items"][0]["status"],
            "complete",
        )
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(
            detail.json()["result"]["lookup_id"],
            lookup_id,
        )
        self.assertIsNone(detail.json()["error"])

    async def test_partial_lookup_status_is_preserved(self) -> None:
        def handler(request_value: httpx.Request) -> httpx.Response:
            return httpx.Response(
                200,
                json={
                    **GOPLUS_MINT_RESPONSE,
                    "code": 2,
                    "message": "Partial data obtained",
                },
            )

        async with history_client(
            handler,
            settings=self.settings,
        ) as client:
            created = await client.post(
                "/api/v1/threat-intelligence/lookup",
                json={
                    "subject_type": "mint",
                    "address": TEST_MINT,
                },
            )
            history = await client.get(
                "/api/v1/threat-intelligence/history"
            )

        self.assertEqual(created.status_code, 200)
        self.assertEqual(created.json()["status"], "partial")
        self.assertEqual(history.json()["items"][0]["status"], "partial")

    async def test_repeated_identical_lookups_preserve_history(self) -> None:
        def handler(request_value: httpx.Request) -> httpx.Response:
            return httpx.Response(200, json=GOPLUS_MINT_RESPONSE)

        async with history_client(
            handler,
            settings=self.settings,
        ) as client:
            first = await client.post(
                "/api/v1/threat-intelligence/lookup",
                json={
                    "subject_type": "mint",
                    "address": TEST_MINT,
                },
            )
            second = await client.post(
                "/api/v1/threat-intelligence/lookup",
                json={
                    "subject_type": "mint",
                    "address": TEST_MINT,
                },
            )
            history = await client.get(
                "/api/v1/threat-intelligence/history"
            )

        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 200)
        self.assertNotEqual(
            first.json()["lookup_id"],
            second.json()["lookup_id"],
        )
        self.assertEqual(history.json()["total"], 2)
        self.assertEqual(len(history.json()["items"]), 2)

    async def test_history_limit_and_offset_pagination(self) -> None:
        def handler(request_value: httpx.Request) -> httpx.Response:
            return httpx.Response(200, json=GOPLUS_MINT_RESPONSE)

        async with history_client(
            handler,
            settings=self.settings,
        ) as client:
            lookup_ids = []
            for _ in range(3):
                created = await client.post(
                    "/api/v1/threat-intelligence/lookup",
                    json={
                        "subject_type": "mint",
                        "address": TEST_MINT,
                    },
                )
                lookup_ids.append(created.json()["lookup_id"])
            page = await client.get(
                "/api/v1/threat-intelligence/history?limit=1&offset=1"
            )

        self.assertEqual(page.status_code, 200)
        self.assertEqual(page.json()["total"], 3)
        self.assertEqual(page.json()["limit"], 1)
        self.assertEqual(page.json()["offset"], 1)
        self.assertEqual(len(page.json()["items"]), 1)
        self.assertEqual(
            page.json()["items"][0]["lookup_id"],
            lookup_ids[1],
        )

    async def test_provider_error_is_persisted_without_secrets(self) -> None:
        def handler(request_value: httpx.Request) -> httpx.Response:
            return httpx.Response(
                200,
                json={
                    "code": 4012,
                    "message": (
                        "signature verification failure "
                        f"token={TEST_ACCESS_TOKEN}"
                    ),
                    "result": None,
                },
            )

        async with history_client(
            handler,
            settings=self.settings,
        ) as client:
            failed = await client.post(
                "/api/v1/threat-intelligence/lookup",
                json={
                    "subject_type": "mint",
                    "address": TEST_MINT,
                },
            )
            history = await client.get(
                "/api/v1/threat-intelligence/history"
            )
            providers = await client.get(
                "/api/v1/threat-intelligence/providers"
            )

        self.assertEqual(failed.status_code, 503)
        self.assertEqual(history.json()["total"], 1)
        summary = history.json()["items"][0]
        self.assertEqual(summary["status"], "unavailable")
        self.assertEqual(summary["provider_code"], "4012")
        self.assertIn("signature verification failure", summary["provider_message"])
        self.assertNotIn(TEST_ACCESS_TOKEN, history.text)
        self.assertEqual(
            providers.json()["items"][0]["live_status"],
            "degraded",
        )
        self.assertEqual(
            providers.json()["items"][0]["last_provider_code"],
            "4012",
        )
        self.assertTrue(
            any(
                "4012" in item
                for item in providers.json()["items"][0]["known_limitations"]
            )
        )

        connection = sqlite3.connect(self.database_path)
        try:
            stored_message = connection.execute(
                """
                SELECT provider_message
                FROM intelligence_provider_observations
                """
            ).fetchone()[0]
        finally:
            connection.close()
        self.assertNotIn(TEST_ACCESS_TOKEN, stored_message)

    async def test_provider_status_is_unverified_before_live_attempt(
        self,
    ) -> None:
        application = create_app(self.settings)
        response = await request(
            application,
            "GET",
            "/api/v1/threat-intelligence/providers",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json()["items"][0]["live_status"],
            "configured_unverified",
        )
        self.assertNotIn(TEST_ACCESS_TOKEN, response.text)

    async def test_successful_lookup_changes_provider_to_operational(
        self,
    ) -> None:
        def handler(request_value: httpx.Request) -> httpx.Response:
            return httpx.Response(200, json=GOPLUS_MINT_RESPONSE)

        async with history_client(
            handler,
            settings=self.settings,
        ) as client:
            await client.post(
                "/api/v1/threat-intelligence/lookup",
                json={
                    "subject_type": "mint",
                    "address": TEST_MINT,
                },
            )
            providers = await client.get(
                "/api/v1/threat-intelligence/providers"
            )

        self.assertEqual(
            providers.json()["items"][0]["live_status"],
            "operational",
        )
        self.assertIsNotNone(
            providers.json()["items"][0]["last_success_at"]
        )

    async def test_malformed_response_is_persisted_as_unavailable(
        self,
    ) -> None:
        def handler(request_value: httpx.Request) -> httpx.Response:
            return httpx.Response(200, content=b"not-json")

        async with history_client(
            handler,
            settings=self.settings,
        ) as client:
            failed = await client.post(
                "/api/v1/threat-intelligence/lookup",
                json={
                    "subject_type": "wallet",
                    "address": "11111111111111111111111111111111",
                },
            )
            history = await client.get(
                "/api/v1/threat-intelligence/history"
            )

        self.assertEqual(failed.status_code, 502)
        self.assertEqual(history.json()["items"][0]["status"], "unavailable")

    async def test_invalid_address_is_rejected_without_history(self) -> None:
        calls = 0

        def handler(request_value: httpx.Request) -> httpx.Response:
            nonlocal calls
            calls += 1
            return httpx.Response(200, json=GOPLUS_MINT_RESPONSE)

        async with history_client(
            handler,
            settings=self.settings,
        ) as client:
            invalid = await client.post(
                "/api/v1/threat-intelligence/lookup",
                json={
                    "subject_type": "mint",
                    "address": "not-a-solana-key",
                },
            )
            history = await client.get(
                "/api/v1/threat-intelligence/history"
            )

        self.assertEqual(invalid.status_code, 422)
        self.assertEqual(calls, 0)
        self.assertEqual(history.json()["total"], 0)
