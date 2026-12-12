import tempfile
import re
from pathlib import Path
from unittest import IsolatedAsyncioTestCase

from api.schemas.investigations import InvestigationRequest
from api.schemas.watchlists import WatchlistTargetCreateRequest
from config import Settings
from demo.service import DEMO_MINT, DEMO_NETWORK, DemoSummaryService
from main import create_app
from sentinel.investigation import InvestigationService
from storage import AlertRepository
from storage.investigation_repository import InvestigationRepository
from storage.watchlist_repository import WatchlistRepository
from tests.test_alerts import alert, detection_response, request
from tests.test_sentinel import StubProvider, valid_draft


class DemoSummaryTests(IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.database_path = (
            Path(self.temporary_directory.name) / "demo.db"
        )
        self.settings = Settings(
            _env_file=None,
            database_path=self.database_path,
            deepseek_api_key=None,
        )

    def tearDown(self) -> None:
        self.temporary_directory.cleanup()

    def populate_demo_records(self) -> AlertRepository:
        alert_repo = AlertRepository(self.database_path)
        detection_alert = alert().model_copy(
            update={
                "mint_address": DEMO_MINT,
                "network": "mainnet-beta",
                "rpc_host": "solana-mainnet.g.alchemy.com",
            }
        )
        response = detection_response(
            alert_value=detection_alert
        ).model_copy(
            update={
                "mint_address": DEMO_MINT,
                "network": "mainnet-beta",
                "rpc_host": "solana-mainnet.g.alchemy.com",
            }
        )
        alert_repo.record_evaluation(response)

        watchlist_repo = WatchlistRepository(alert_repo.database)
        watchlist = watchlist_repo.create_watchlist(
            "Demo monitoring",
            "Actual Mainnet Beta demo records",
        )
        watchlist_repo.add_target(
            watchlist.id,
            WatchlistTargetCreateRequest(
                address=DEMO_MINT,
                target_type="mint",
                network="mainnet-beta",
            ),
        )
        return alert_repo

    async def test_empty_database_has_no_fabricated_demo_records(
        self,
    ) -> None:
        alert_repo = AlertRepository(self.database_path)
        summary = DemoSummaryService(
            alert_repo.database
        ).get_summary()

        self.assertEqual(summary.counts.alerts, 0)
        self.assertEqual(summary.counts.evaluations, 0)
        self.assertEqual(summary.counts.investigations, 0)
        self.assertEqual(summary.counts.watchlist_targets, 0)
        self.assertIsNone(summary.latest_alert)
        self.assertIsNone(summary.latest_evaluation)
        self.assertIsNone(summary.latest_investigation)
        self.assertIsNone(summary.watchlist_target)
        self.assertEqual(DEMO_NETWORK, "mainnet-beta")
        self.assertEqual(summary.token.network, "mainnet-beta")
        self.assertRegex(
            summary.token.mint_address,
            re.compile(r"^[1-9A-HJ-NP-Za-km-z]{32,44}$"),
        )

    async def test_reports_actual_alert_evaluation_investigation_and_target(
        self,
    ) -> None:
        alert_repo = self.populate_demo_records()
        investigation_repo = InvestigationRepository(alert_repo.database)
        alert_record = alert_repo.list_alerts()[0][0]
        await InvestigationService(
            self.settings,
            alert_repo,
            investigation_repo,
            provider=StubProvider(
                valid_draft(evidence_id="EV-ALERT-CURRENT")
            ),
        ).investigate(
            InvestigationRequest(alert_id=alert_record.id)
        )

        service = DemoSummaryService(alert_repo.database)
        first = service.get_summary()
        second = service.get_summary()

        self.assertEqual(first.counts.alerts, 1)
        self.assertEqual(first.counts.evaluations, 1)
        self.assertEqual(first.counts.investigations, 1)
        self.assertEqual(first.counts.watchlist_targets, 1)
        self.assertEqual(first.latest_alert.alert_id, alert_record.id)
        self.assertEqual(
            first.latest_alert.rule_id,
            "ACTIVE_MINT_AUTHORITY",
        )
        self.assertIsNotNone(first.latest_evaluation)
        self.assertIsNotNone(first.latest_investigation)
        self.assertEqual(
            first.latest_investigation.confidence_level,
            "low",
        )
        self.assertEqual(first.watchlist_target.watchlist_name, "Demo monitoring")
        self.assertEqual(first.counts, second.counts)
        self.assertEqual(
            first.latest_alert.alert_id,
            second.latest_alert.alert_id,
        )

    async def test_demo_api_handles_missing_and_available_records(
        self,
    ) -> None:
        empty_app = create_app(Settings(
            _env_file=None,
            database_path=Path(self.temporary_directory.name) / "empty.db",
        ))
        empty = await request(
            empty_app,
            "GET",
            "/api/v1/demo/summary",
        )
        self.assertEqual(empty.status_code, 200)
        self.assertIsNone(empty.json()["latest_alert"])
        self.assertIsNone(empty.json()["latest_investigation"])

        alert_repo = self.populate_demo_records()
        populated_app = create_app(
            self.settings,
            alert_repository=alert_repo,
        )
        populated = await request(
            populated_app,
            "GET",
            "/api/v1/demo/summary",
        )

        self.assertEqual(populated.status_code, 200)
        self.assertEqual(populated.json()["counts"]["alerts"], 1)
        self.assertEqual(
            populated.json()["latest_alert"]["rule_id"],
            "ACTIVE_MINT_AUTHORITY",
        )
        self.assertIsNone(populated.json()["latest_investigation"])
