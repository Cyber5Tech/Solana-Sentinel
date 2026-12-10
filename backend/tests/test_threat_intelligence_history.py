import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import IsolatedAsyncioTestCase

import httpx

from api.schemas.threat_intelligence import (
    IntelligenceCoverage,
    IntelligenceFinding,
    IntelligenceProviderAttribution,
    IntelligenceSubject,
    ProviderIntelligenceResult,
    ThreatIntelligenceLookupResponse,
)
from config import Settings
from main import create_app
from storage import AlertRepository
from storage.database import SCHEMA_VERSION
from storage.intelligence_repository import IntelligenceRepository

MINT = "4rXmMRPR8ywSENLydegCPGKVsBDj7ytETqVSweQats42"
WALLET = "9xQeWvG816bUx9EPfK8fJ8n7yYxJm4YJH4nF8Q7Q7Q7Q"


def history_settings(database_path: Path) -> Settings:
    return Settings(
        _env_file=None,
        log_level="CRITICAL",
        database_path=database_path,
    )


def seed_observation(
    repository: IntelligenceRepository,
    *,
    lookup_id: str,
    provider_id: str,
    provider_name: str,
    subject_type: str = "mint",
    address: str = MINT,
    status: str = "complete",
    requested_at: datetime | None = None,
) -> ThreatIntelligenceLookupResponse:
    observed_at = requested_at or datetime.now(timezone.utc)
    attribution = IntelligenceProviderAttribution(
        provider_id=provider_id,
        provider_name=provider_name,
        attribution_url=f"https://{provider_id}.example/",
        documentation_url=f"https://{provider_id}.example/docs",
    )
    findings = [
        IntelligenceFinding(
            category=(
                "insider_network"
                if provider_id == "rugcheck"
                else "address_reputation"
            ),
            code=f"{provider_id.upper()}_LEGACY_FINDING",
            label="Historical provider finding",
            description="Offline compatibility fixture.",
            severity="medium",
            value={"retained": True},
            source_pointer="$.historical",
        )
    ]
    provider = ProviderIntelligenceResult(
        provider=attribution,
        status=status,
        retrieved_at=observed_at,
        provider_observed_at=None,
        freshness="unknown",
        response_hash="a" * 64,
        provider_code="legacy",
        provider_message="Historical offline observation.",
        findings=findings,
        coverage=IntelligenceCoverage(
            checked_fields=["historical_field"],
            unavailable_fields=[],
            limitations=["Historical compatibility fixture."],
        ),
        warnings=[],
    )
    response = ThreatIntelligenceLookupResponse(
        lookup_id=lookup_id,
        requested_at=observed_at,
        completed_at=observed_at,
        subject=IntelligenceSubject(
            subject_type=subject_type,
            address=address,
            network="mainnet-beta",
        ),
        status=status,
        providers=[provider],
    )
    repository.record_success(lookup_id, response)
    return response


class ThreatIntelligenceHistoryTests(IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.database_path = (
            Path(self.temporary_directory.name) / "intelligence.db"
        )
        self.settings = history_settings(self.database_path)
        self.alert_repository = AlertRepository(self.database_path)
        self.repository = IntelligenceRepository(
            self.alert_repository.database
        )

    def tearDown(self) -> None:
        self.temporary_directory.cleanup()

    def client(self) -> httpx.AsyncClient:
        application = create_app(
            self.settings,
            alert_repository=self.alert_repository,
        )
        return httpx.AsyncClient(
            transport=httpx.ASGITransport(app=application),
            base_url="http://testserver",
        )

    def test_migration_six_creates_history_tables(self) -> None:
        with self.alert_repository.database.connect() as connection:
            versions = [
                row["version"]
                for row in connection.execute(
                    "SELECT version FROM schema_migrations ORDER BY version"
                )
            ]
            tables = {
                row["name"]
                for row in connection.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'table'"
                )
            }

        self.assertEqual(versions, list(range(1, SCHEMA_VERSION + 1)))
        self.assertIn("intelligence_lookups", tables)
        self.assertIn("intelligence_provider_observations", tables)

    def test_both_legacy_provider_shapes_remain_readable(self) -> None:
        seed_observation(
            self.repository,
            lookup_id="a" * 32,
            provider_id="goplus",
            provider_name="GoPlus Security",
            subject_type="wallet",
            address=WALLET,
        )
        seed_observation(
            self.repository,
            lookup_id="b" * 32,
            provider_id="rugcheck",
            provider_name="RugCheck",
        )

        goplus = self.repository.get_lookup("a" * 32)
        rugcheck = self.repository.get_lookup("b" * 32)

        self.assertIsNotNone(goplus)
        self.assertIsNotNone(goplus.result)
        self.assertEqual(
            goplus.result.providers[0].provider.provider_name,
            "GoPlus Security",
        )
        self.assertEqual(
            goplus.result.providers[0].findings[0].category,
            "address_reputation",
        )
        self.assertIsNotNone(rugcheck)
        self.assertIsNotNone(rugcheck.result)
        self.assertEqual(
            rugcheck.result.providers[0].provider.provider_name,
            "RugCheck",
        )
        self.assertEqual(
            rugcheck.result.providers[0].findings[0].category,
            "insider_network",
        )

    def test_stored_failure_without_result_remains_readable(self) -> None:
        completed_at = datetime.now(timezone.utc)
        timestamp = completed_at.isoformat().replace("+00:00", "Z")
        with self.alert_repository.database.transaction() as connection:
            connection.execute(
                """
                INSERT INTO intelligence_lookups (
                    id, subject_type, subject_address, network, status,
                    requested_at, completed_at, error_code,
                    error_status_code, created_at
                ) VALUES (?, 'mint', ?, 'mainnet-beta', 'unavailable',
                          ?, ?, 'legacy_provider_error', 502, ?)
                """,
                ("c" * 32, MINT, timestamp, timestamp, timestamp),
            )
            connection.execute(
                """
                INSERT INTO intelligence_provider_observations (
                    lookup_id, provider_id, provider_name, provider_status,
                    retrieved_at, provider_observed_at, freshness,
                    response_hash, provider_code, provider_message,
                    findings_count, response_json
                ) VALUES (?, 'legacy', 'Legacy Provider', 'unavailable',
                          ?, NULL, 'unknown', NULL, '4012',
                          'Historical authentication failure.', 0, NULL)
                """,
                ("c" * 32, timestamp),
            )

        detail = self.repository.get_lookup("c" * 32)

        self.assertIsNotNone(detail)
        self.assertIsNone(detail.result)
        self.assertIsNotNone(detail.error)
        self.assertEqual(detail.summary.provider_name, "Legacy Provider")
        self.assertEqual(detail.error.code, "legacy_provider_error")
        self.assertEqual(detail.error.provider_code, "4012")

    async def test_history_api_lists_and_filters_without_live_lookup(self) -> None:
        seed_observation(
            self.repository,
            lookup_id="d" * 32,
            provider_id="goplus",
            provider_name="GoPlus Security",
            subject_type="wallet",
            address=WALLET,
            requested_at=datetime.now(timezone.utc) - timedelta(hours=1),
        )
        seed_observation(
            self.repository,
            lookup_id="e" * 32,
            provider_id="rugcheck",
            provider_name="RugCheck",
            status="partial",
        )

        async with self.client() as client:
            response = await client.get(
                "/api/v1/threat-intelligence/history",
                params={"subject_type": "mint", "status": "partial"},
            )
            detail = await client.get(
                "/api/v1/threat-intelligence/history/" + "e" * 32
            )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["total"], 1)
        self.assertEqual(payload["items"][0]["provider_name"], "RugCheck")
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(
            detail.json()["result"]["providers"][0]["provider"]["provider_name"],
            "RugCheck",
        )

    async def test_live_provider_routes_are_removed(self) -> None:
        async with self.client() as client:
            providers = await client.get(
                "/api/v1/threat-intelligence/providers"
            )
            lookup = await client.post(
                "/api/v1/threat-intelligence/lookup",
                json={
                    "subject_type": "mint",
                    "address": MINT,
                    "network": "mainnet-beta",
                },
            )

        self.assertEqual(providers.status_code, 404)
        self.assertEqual(lookup.status_code, 404)
