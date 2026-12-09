import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import IsolatedAsyncioTestCase

import httpx

from api.schemas.detection import (
    DetectionAlert,
    DetectionEvidenceSnapshot,
    DetectionResponse,
    RuleResult,
)
from api.watchtower import get_detection_engine
from config import Settings
from main import create_app
from storage import AlertRepository
from storage.errors import InvalidAlertTransitionError

MINT = "So11111111111111111111111111111111111111112"
OBSERVED_AT = datetime(2026, 12, 8, 10, 0, tzinfo=timezone.utc)


def alert(
    *,
    evidence_id: str = "evidence-a",
    observed_at: datetime = OBSERVED_AT,
    facts: dict | None = None,
    network: str = "devnet",
    rule_id: str = "ACTIVE_MINT_AUTHORITY",
    rule_version: str = "1.0.0",
    severity: str = "medium",
    title: str = "Mint authority is active",
    description: str = "The mint can issue additional tokens.",
    evidence_source: str = "Solana JSON-RPC mint account",
) -> DetectionAlert:
    return DetectionAlert(
        alert_id=evidence_id,
        rule_id=rule_id,
        rule_version=rule_version,
        severity=severity,
        title=title,
        description=description,
        observed_facts=facts or {"mint_authority": "Authority111"},
        contextual_indicators=["An active authority permits future supply changes."],
        unverified_hypotheses=[],
        evidence_source=evidence_source,
        evidence_completeness="complete",
        mint_address=MINT,
        network=network,
        observed_at=observed_at,
    )


def rule_result(
    *,
    status: str = "alert",
    rule_id: str = "ACTIVE_MINT_AUTHORITY",
) -> RuleResult:
    return RuleResult(
        rule_id=rule_id,
        version="1.0.0",
        title=rule_id.replace("_", " ").title(),
        status=status,
        summary="Observed rule outcome.",
        evidence_completeness=(
            "unavailable"
            if status in {"insufficient_data", "not_evaluated"}
            else "complete"
        ),
    )


def detection_response(
    *,
    observed_at: datetime = OBSERVED_AT,
    alert_value: DetectionAlert | None = None,
    rules: list[RuleResult] | None = None,
    overall_status: str = "alerts_present",
    warnings: list[str] | None = None,
    network: str = "devnet",
) -> DetectionResponse:
    return DetectionResponse(
        mint_address=MINT,
        network=network,
        rpc_host="solana-devnet.g.alchemy.com",
        observed_at=observed_at,
        overall_status=overall_status,
        alerts=[alert_value] if alert_value is not None else [],
        rule_results=rules or [rule_result()],
        evidence=DetectionEvidenceSnapshot(
            mint_available=True,
            holder_analysis_available=False,
            market_data_available=False,
            holder_coverage="unavailable",
            market_network_matches=False,
            data_warnings=warnings or [],
        ),
        deduplicated_alert_count=0,
    )


async def request(
    application,
    method: str,
    path: str,
    *,
    json: dict | None = None,
) -> httpx.Response:
    transport = httpx.ASGITransport(app=application)
    async with httpx.AsyncClient(
        transport=transport,
        base_url="http://testserver",
    ) as client:
        return await client.request(method, path, json=json)


class AlertPersistenceTests(IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.database_path = (
            Path(self.temporary_directory.name) / "sentinel-test.db"
        )
        self.repository = AlertRepository(self.database_path)

    def tearDown(self) -> None:
        self.temporary_directory.cleanup()

    async def test_alert_survives_repository_restart(self) -> None:
        self.repository.record_evaluation(
            detection_response(alert_value=alert())
        )

        restarted = AlertRepository(self.database_path)
        items, total = restarted.list_alerts()

        self.assertEqual(total, 1)
        self.assertEqual(items[0].mint_address, MINT)
        self.assertEqual(items[0].current_status, "NEW")

    async def test_repeated_finding_is_deduplicated(self) -> None:
        first = detection_response(alert_value=alert())
        second_observed = OBSERVED_AT + timedelta(minutes=5)
        second = detection_response(
            alert_value=alert(observed_at=second_observed),
            observed_at=second_observed,
        )

        self.repository.record_evaluation(first)
        self.repository.record_evaluation(second)
        items, total = self.repository.list_alerts()
        detail = self.repository.get_alert_detail(items[0].id)

        self.assertEqual(total, 1)
        self.assertEqual(items[0].last_seen_at, second_observed)
        self.assertIsNotNone(detail)
        self.assertEqual(len(detail.observations), 2)

    async def test_material_evidence_change_updates_existing_alert(self) -> None:
        self.repository.record_evaluation(
            detection_response(alert_value=alert())
        )
        changed_at = OBSERVED_AT + timedelta(minutes=10)
        self.repository.record_evaluation(
            detection_response(
                observed_at=changed_at,
                alert_value=alert(
                    evidence_id="evidence-b",
                    observed_at=changed_at,
                    facts={"mint_authority": "Authority222"},
                ),
            )
        )

        items, total = self.repository.list_alerts()
        detail = self.repository.get_alert_detail(items[0].id)

        self.assertEqual(total, 1)
        self.assertEqual(items[0].evidence_fingerprint, "evidence-b")
        self.assertEqual(
            items[0].observed_facts["mint_authority"],
            "Authority222",
        )
        self.assertEqual(items[0].first_seen_at, OBSERVED_AT)
        self.assertEqual(items[0].last_seen_at, changed_at)
        self.assertEqual(len(detail.observations), 2)

    async def test_status_transitions_and_history_are_preserved(self) -> None:
        self.repository.record_evaluation(
            detection_response(alert_value=alert())
        )
        item = self.repository.list_alerts()[0][0]

        self.repository.update_alert_status(
            item.id,
            "ACKNOWLEDGED",
            "Triaged by analyst.",
        )
        self.repository.update_alert_status(item.id, "INVESTIGATING")
        self.repository.update_alert_status(
            item.id,
            "RESOLVED",
            "Authority rotation verified.",
        )
        detail = self.repository.get_alert_detail(item.id)

        self.assertEqual(detail.alert.current_status, "RESOLVED")
        self.assertEqual(
            [change.to_status for change in detail.status_history],
            ["NEW", "ACKNOWLEDGED", "INVESTIGATING", "RESOLVED"],
        )
        self.assertEqual(
            detail.status_history[1].note,
            "Triaged by analyst.",
        )

    async def test_repeated_evaluation_does_not_reset_existing_status(
        self,
    ) -> None:
        self.repository.record_evaluation(
            detection_response(alert_value=alert())
        )
        item = self.repository.list_alerts()[0][0]
        self.repository.update_alert_status(item.id, "ACKNOWLEDGED")
        later = OBSERVED_AT + timedelta(minutes=5)

        self.repository.record_evaluation(
            detection_response(
                observed_at=later,
                alert_value=alert(
                    evidence_id="evidence-b",
                    observed_at=later,
                    facts={"mint_authority": "Authority222"},
                ),
            )
        )
        current = self.repository.get_alert(item.id)

        self.assertEqual(current.current_status, "ACKNOWLEDGED")
        self.assertEqual(current.last_seen_at, later)

    async def test_resolved_alert_records_returning_condition_without_reopening(
        self,
    ) -> None:
        first_evaluation = self.repository.record_evaluation(
            detection_response(alert_value=alert())
        )
        item = self.repository.list_alerts()[0][0]
        self.repository.update_alert_status(
            item.id,
            "RESOLVED",
            "Analyst resolved the original finding.",
        )
        later = OBSERVED_AT + timedelta(minutes=10)

        second_evaluation = self.repository.record_evaluation(
            detection_response(
                observed_at=later,
                alert_value=alert(
                    evidence_id="evidence-returned",
                    observed_at=later,
                    facts={"mint_authority": "Authority333"},
                ),
            )
        )
        current = self.repository.get_alert(item.id)
        detail = self.repository.get_alert_detail(item.id)
        correlation = self.repository.get_evaluation_alerts(
            second_evaluation
        )

        self.assertEqual(current.current_status, "RESOLVED")
        self.assertEqual(current.last_seen_at, later)
        self.assertEqual(len(detail.observations), 2)
        self.assertEqual(
            {
                observation.observed_facts["mint_authority"]
                for observation in detail.observations
            },
            {"Authority111", "Authority333"},
        )
        self.assertIsNotNone(correlation)
        self.assertEqual(correlation.items[0].current_status, "RESOLVED")
        self.assertNotEqual(first_evaluation, second_evaluation)

        reopened = self.repository.update_alert_status(
            item.id,
            "INVESTIGATING",
            "Analyst reopened review after the condition returned.",
        )
        self.assertEqual(reopened.current_status, "INVESTIGATING")

    async def test_historical_rule_versions_remain_distinct(self) -> None:
        old_evaluation = self.repository.record_evaluation(
            detection_response(
                alert_value=alert(
                    evidence_id="trading-v11",
                    rule_id="TRADING_ANOMALY",
                    rule_version="1.1.0",
                    severity="low",
                    title="Elevated absolute 24-hour volume observed",
                    description="Legacy absolute-volume observation.",
                    evidence_source="CoinGecko Onchain DEX API",
                )
            )
        )
        old_alert = self.repository.list_alerts(rule_id="TRADING_ANOMALY")[0][0]
        self.repository.update_alert_status(old_alert.id, "ACKNOWLEDGED")
        later = OBSERVED_AT + timedelta(minutes=5)
        new_evaluation = self.repository.record_evaluation(
            detection_response(
                observed_at=later,
                alert_value=alert(
                    evidence_id="trading-v12",
                    observed_at=later,
                    rule_id="TRADING_ANOMALY",
                    rule_version="1.2.0",
                    severity="medium",
                    title="24-hour volume above historical baseline",
                    description="Historical-deviation observation.",
                    evidence_source="CoinGecko Onchain DEX API",
                ),
            )
        )
        alerts, total = self.repository.list_alerts(rule_id="TRADING_ANOMALY")
        versions = {item.rule_version for item in alerts}
        old_correlation = self.repository.get_evaluation_alerts(old_evaluation)
        new_correlation = self.repository.get_evaluation_alerts(new_evaluation)

        self.assertEqual(total, 2)
        self.assertEqual(versions, {"1.1.0", "1.2.0"})
        self.assertEqual(
            self.repository.get_alert(old_alert.id).current_status,
            "ACKNOWLEDGED",
        )
        self.assertIsNotNone(old_correlation)
        self.assertIsNotNone(new_correlation)
        self.assertEqual(old_correlation.items[0].rule_version, "1.1.0")
        self.assertEqual(new_correlation.items[0].rule_version, "1.2.0")

    async def test_invalid_transition_is_rejected(self) -> None:
        self.repository.record_evaluation(
            detection_response(alert_value=alert())
        )
        item = self.repository.list_alerts()[0][0]
        self.repository.update_alert_status(item.id, "RESOLVED")

        with self.assertRaises(InvalidAlertTransitionError):
            self.repository.update_alert_status(item.id, "RESOLVED")

    async def test_missing_evidence_never_resolves_existing_alert(self) -> None:
        self.repository.record_evaluation(
            detection_response(alert_value=alert())
        )
        item = self.repository.list_alerts()[0][0]
        self.repository.update_alert_status(item.id, "INVESTIGATING")
        later = OBSERVED_AT + timedelta(minutes=15)

        evaluation_id = self.repository.record_evaluation(
            detection_response(
                observed_at=later,
                rules=[
                    rule_result(status="insufficient_data"),
                    rule_result(
                        status="not_evaluated",
                        rule_id="LIQUIDITY_RISK",
                    ),
                ],
                overall_status="insufficient_data",
                warnings=["mint: solana_rpc_timeout"],
            )
        )
        alert_after = self.repository.get_alert(item.id)
        evaluation = self.repository.get_evaluation(evaluation_id)
        correlation = self.repository.get_evaluation_alerts(evaluation_id)

        self.assertEqual(alert_after.current_status, "INVESTIGATING")
        self.assertEqual(alert_after.last_seen_at, OBSERVED_AT)
        self.assertEqual(evaluation.overall_status, "insufficient_data")
        self.assertIsNotNone(correlation)
        self.assertEqual(correlation.alert_count, 0)
        self.assertIn(
            "mint: solana_rpc_timeout",
            evaluation.evidence.data_warnings,
        )

    async def test_historical_evaluations_include_rule_outcomes(self) -> None:
        evaluation_id = self.repository.record_evaluation(
            detection_response(
                rules=[rule_result(status="insufficient_data")],
                overall_status="insufficient_data",
            )
        )

        history = self.repository.list_evaluations(
            mint_address=MINT,
            overall_status="insufficient_data",
        )
        detail = self.repository.get_evaluation(evaluation_id)

        self.assertEqual(history.total, 1)
        self.assertEqual(history.items[0].insufficient_rule_count, 1)
        self.assertEqual(
            detail.rule_results[0].status,
            "insufficient_data",
        )

    async def test_evaluation_alert_correlation_uses_verified_links(
        self,
    ) -> None:
        first_evaluation_id = self.repository.record_evaluation(
            detection_response(alert_value=alert())
        )
        changed_at = OBSERVED_AT + timedelta(minutes=5)
        second_evaluation_id = self.repository.record_evaluation(
            detection_response(
                observed_at=changed_at,
                alert_value=alert(
                    evidence_id="evidence-b",
                    observed_at=changed_at,
                    facts={"mint_authority": "Authority222"},
                ),
            )
        )

        first = self.repository.get_evaluation_alerts(first_evaluation_id)
        second = self.repository.get_evaluation_alerts(second_evaluation_id)

        self.assertIsNotNone(first)
        self.assertIsNotNone(second)
        self.assertEqual(first.alert_count, 1)
        self.assertEqual(second.alert_count, 1)
        self.assertEqual(first.items[0].alert_id, second.items[0].alert_id)
        self.assertEqual(first.items[0].rule_version, "1.0.0")
        self.assertEqual(second.items[0].current_status, "NEW")

    async def test_evaluation_without_alerts_reports_explicit_zero(
        self,
    ) -> None:
        evaluation_id = self.repository.record_evaluation(
            detection_response(
                alert_value=None,
                overall_status="no_alerts",
            )
        )

        correlation = self.repository.get_evaluation_alerts(evaluation_id)

        self.assertIsNotNone(correlation)
        self.assertEqual(correlation.alert_count, 0)
        self.assertEqual(correlation.items, [])

    async def test_evaluation_alert_correlation_preserves_network_isolation(
        self,
    ) -> None:
        devnet_evaluation_id = self.repository.record_evaluation(
            detection_response(alert_value=alert())
        )
        mainnet_evaluation_id = self.repository.record_evaluation(
            detection_response(
                network="mainnet-beta",
                alert_value=alert(
                    evidence_id="mainnet-evidence",
                    network="mainnet-beta",
                ),
            )
        )

        devnet = self.repository.get_evaluation_alerts(
            devnet_evaluation_id
        )
        mainnet = self.repository.get_evaluation_alerts(
            mainnet_evaluation_id
        )

        self.assertIsNotNone(devnet)
        self.assertIsNotNone(mainnet)
        self.assertNotEqual(devnet.items[0].alert_id, mainnet.items[0].alert_id)
        devnet_alert = self.repository.get_alert(devnet.items[0].alert_id)
        mainnet_alert = self.repository.get_alert(mainnet.items[0].alert_id)
        self.assertEqual(devnet_alert.network, "devnet")
        self.assertEqual(mainnet_alert.network, "mainnet-beta")
        self.assertNotEqual(devnet_alert.id, mainnet_alert.id)


class AlertApiTests(IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory()
        database_path = (
            Path(self.temporary_directory.name) / "sentinel-api-test.db"
        )
        self.repository = AlertRepository(database_path)
        self.application = create_app(
            Settings(
                _env_file=None,
                database_path=database_path,
            ),
            alert_repository=self.repository,
        )

    def tearDown(self) -> None:
        self.temporary_directory.cleanup()

    async def test_detection_request_persists_alert(self) -> None:
        class StubEngine:
            async def evaluate(self, mint_address: str) -> DetectionResponse:
                return detection_response(alert_value=alert())

        self.application.dependency_overrides[get_detection_engine] = (
            lambda: StubEngine()
        )

        response = await request(
            self.application,
            "POST",
            "/api/v1/watchtower/detect",
            json={"mint_address": MINT},
        )
        alerts = await request(
            self.application,
            "GET",
            "/api/v1/watchtower/alerts",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(alerts.status_code, 200)
        self.assertEqual(alerts.json()["total"], 1)

    async def test_filters_detail_and_status_update(self) -> None:
        self.repository.record_evaluation(
            detection_response(alert_value=alert())
        )
        item = self.repository.list_alerts()[0][0]

        filtered = await request(
            self.application,
            "GET",
            "/api/v1/watchtower/alerts?status=NEW&network=devnet"
            "&rule_id=ACTIVE_MINT_AUTHORITY",
        )
        detail = await request(
            self.application,
            "GET",
            f"/api/v1/watchtower/alerts/{item.id}",
        )
        updated = await request(
            self.application,
            "PATCH",
            f"/api/v1/watchtower/alerts/{item.id}/status",
            json={"status": "ACKNOWLEDGED", "note": "Under review."},
        )

        self.assertEqual(filtered.status_code, 200)
        self.assertEqual(filtered.json()["total"], 1)
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(
            updated.json()["alert"]["current_status"],
            "ACKNOWLEDGED",
        )

    async def test_invalid_status_and_missing_records_are_safe(self) -> None:
        missing_id = "0" * 32
        invalid = await request(
            self.application,
            "PATCH",
            f"/api/v1/watchtower/alerts/{missing_id}/status",
            json={"status": "IGNORED"},
        )
        missing_alert = await request(
            self.application,
            "GET",
            f"/api/v1/watchtower/alerts/{missing_id}",
        )
        missing_evaluation = await request(
            self.application,
            "GET",
            f"/api/v1/watchtower/evaluations/{missing_id}",
        )
        missing_correlation = await request(
            self.application,
            "GET",
            f"/api/v1/watchtower/evaluations/{missing_id}/alerts",
        )

        self.assertEqual(invalid.status_code, 422)
        self.assertEqual(missing_alert.status_code, 404)
        self.assertEqual(missing_evaluation.status_code, 404)
        self.assertEqual(missing_correlation.status_code, 404)

    async def test_invalid_transition_returns_conflict(self) -> None:
        self.repository.record_evaluation(
            detection_response(alert_value=alert())
        )
        item = self.repository.list_alerts()[0][0]
        self.repository.update_alert_status(item.id, "RESOLVED")

        response = await request(
            self.application,
            "PATCH",
            f"/api/v1/watchtower/alerts/{item.id}/status",
            json={"status": "RESOLVED"},
        )

        self.assertEqual(response.status_code, 409)

    async def test_evaluation_alerts_endpoint_reports_explicit_zero(
        self,
    ) -> None:
        evaluation_id = self.repository.record_evaluation(
            detection_response(
                alert_value=None,
                overall_status="no_alerts",
            )
        )

        response = await request(
            self.application,
            "GET",
            f"/api/v1/watchtower/evaluations/{evaluation_id}/alerts",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["evaluation_id"], evaluation_id)
        self.assertEqual(response.json()["alert_count"], 0)
        self.assertEqual(response.json()["items"], [])

    async def test_evaluation_alerts_endpoint_returns_rule_version(
        self,
    ) -> None:
        evaluation_id = self.repository.record_evaluation(
            detection_response(alert_value=alert())
        )

        response = await request(
            self.application,
            "GET",
            f"/api/v1/watchtower/evaluations/{evaluation_id}/alerts",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["alert_count"], 1)
        self.assertEqual(
            response.json()["items"][0]["rule_version"],
            "1.0.0",
        )
