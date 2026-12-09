import asyncio
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import IsolatedAsyncioTestCase

import httpx
from pydantic import ValidationError

from api.schemas.watchlists import (
    WatchlistCreateRequest,
    WatchlistMonitorUpdateRequest,
    WatchlistTargetCreateRequest,
)
from api.watchlists import get_watchlist_service
from config import Settings
from main import create_app
from storage import AlertRepository
from storage.watchlist_repository import WatchlistRepository
from tests.test_alerts import request
from tests.test_watchlists import WALLET, wallet_rpc_handler
from watchlists.errors import WatchlistScanInProgress
from watchlists.locks import ScanLockRegistry
from watchlists.monitoring import WatchlistMonitor
from watchlists.service import WatchlistService
from watchtower.watchlist_scanner import TargetScanResult, WatchlistScanner


class RecordingScanner:
    def __init__(self) -> None:
        self.targets: list[str] = []
        self.started = asyncio.Event()
        self.release = asyncio.Event()
        self.release.set()

    async def scan(self, target) -> TargetScanResult:
        self.targets.append(target.id)
        self.started.set()
        await self.release.wait()
        return TargetScanResult(
            observed_state={
                "target_kind": target.target_type,
                "account_status": "exists",
                "intent_or_reputation": "not_assessed",
            },
            evidence_provenance={
                "source": "test",
                "network": target.network,
                "observed_at": datetime.now(timezone.utc).isoformat(),
            },
            scan_status="complete",
            evidence_completeness="complete",
            warnings=[],
        )


class WatchlistMonitoringTests(IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.database_path = (
            Path(self.temporary_directory.name) / "scheduler.db"
        )
        self.settings = Settings(
            _env_file=None,
            solana_network="devnet",
            solana_rpc_url="https://solana-devnet.g.alchemy.com/v2/test",
            solana_rpc_timeout_seconds=1,
            solana_rpc_max_attempts=1,
            solana_rpc_retry_max_seconds=0.5,
            watchlist_monitor_enabled=False,
            watchlist_monitor_poll_interval_seconds=30,
            watchlist_monitor_max_concurrency=2,
            database_path=self.database_path,
        )
        self.alert_repository = AlertRepository(self.database_path)
        self.repository = WatchlistRepository(
            self.alert_repository.database
        )
        self.locks = ScanLockRegistry()
        self.scanner = RecordingScanner()
        self.service = WatchlistService(
            self.settings,
            self.repository,
            self.alert_repository,
            scanner=self.scanner,
            scan_locks=self.locks,
        )
        self.monitor = WatchlistMonitor(
            self.settings,
            self.service,
            self.locks,
        )
        self.watchlist_id = self.repository.create_watchlist(
            "Monitoring",
            None,
        ).id

    def tearDown(self) -> None:
        self.temporary_directory.cleanup()

    def add_target(
        self,
        address: str = WALLET,
        *,
        active: bool = True,
        network: str = "devnet",
    ):
        target = self.repository.add_target(
            self.watchlist_id,
            WatchlistTargetCreateRequest(
                address=address,
                target_type="wallet",
                network=network,
            ),
        )
        if not active:
            from api.schemas.watchlists import WatchlistTargetUpdateRequest

            target = self.repository.update_target(
                self.watchlist_id,
                target.id,
                WatchlistTargetUpdateRequest(active=False),
            )
        return target

    def enable_monitor(self) -> None:
        self.service.update_monitor_config(
            WatchlistMonitorUpdateRequest(
                enabled=True,
                poll_interval_seconds=30,
            )
        )

    async def test_scheduler_start_and_stop(self) -> None:
        await self.monitor.start()
        await asyncio.sleep(0)
        active = self.monitor.response().health
        self.assertTrue(active.scheduler_started)

        await self.monitor.stop()
        stopped = self.monitor.response().health
        self.assertFalse(stopped.scheduler_started)

    async def test_polling_only_due_active_devnet_targets(self) -> None:
        old_target = self.add_target()
        recent_target = self.add_target(
            address="vines1vzrYbzLMRdu58ou5XTby4qAqVRLmqo36NKPTg"
        )
        paused_target = self.add_target(
            address="TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA",
            active=False,
        )
        mainnet_target = self.add_target(
            address="BPFLoaderUpgradeab1e11111111111111111111111",
            network="mainnet-beta",
        )
        old_scan, _ = self.repository.record_scan(
            old_target.id,
            observed_state={"target_kind": "wallet"},
            evidence_provenance={"source": "test"},
            scan_status="complete",
            evidence_completeness="complete",
            warnings=[],
        )
        self.repository.record_scan(
            recent_target.id,
            observed_state={"target_kind": "wallet"},
            evidence_provenance={"source": "test"},
            scan_status="complete",
            evidence_completeness="complete",
            warnings=[],
        )
        old_time = (
            datetime.now(timezone.utc) - timedelta(minutes=2)
        ).isoformat().replace("+00:00", "Z")
        with self.repository.database.transaction() as connection:
            connection.execute(
                "UPDATE watch_target_snapshots SET scanned_at = ? WHERE id = ?",
                (old_time, old_scan.id),
            )
        self.enable_monitor()

        await self.monitor.run_cycle()

        self.assertEqual(self.scanner.targets, [old_target.id])
        self.assertNotIn(paused_target.id, self.scanner.targets)
        self.assertNotIn(mainnet_target.id, self.scanner.targets)
        detail = self.service.get_watchlist(self.watchlist_id)
        states = {target.id: target.monitoring_state for target in detail.targets}
        self.assertEqual(states[paused_target.id], "paused")
        self.assertEqual(states[mainnet_target.id], "network_mismatch")

    async def test_overlapping_manual_and_scheduled_scan_is_prevented(
        self,
    ) -> None:
        target = self.add_target()
        self.enable_monitor()
        self.scanner.release.clear()

        manual = asyncio.create_task(self.service.scan_target(target.id))
        await self.scanner.started.wait()
        with self.assertRaises(WatchlistScanInProgress):
            await self.service.scan_target(target.id)
        await self.monitor.run_cycle()
        self.assertEqual(self.scanner.targets, [target.id])

        self.scanner.release.set()
        await manual

    async def test_configuration_persists_across_restart(self) -> None:
        self.service.update_monitor_config(
            WatchlistMonitorUpdateRequest(
                enabled=True,
                poll_interval_seconds=120,
            )
        )
        restarted = WatchlistRepository(self.alert_repository.database)
        config = restarted.get_monitor_config(
            default_enabled=False,
            default_interval_seconds=300,
        )

        self.assertTrue(config.enabled)
        self.assertEqual(config.poll_interval_seconds, 120)
        self.assertEqual(config.min_poll_interval_seconds, 30)
        self.assertEqual(config.max_poll_interval_seconds, 3600)

    async def test_monitoring_interval_bounds_are_enforced(self) -> None:
        with self.assertRaises(ValidationError):
            WatchlistMonitorUpdateRequest(poll_interval_seconds=29)
        with self.assertRaises(ValidationError):
            WatchlistMonitorUpdateRequest(poll_interval_seconds=3601)

    async def test_monitoring_recovers_after_rpc_failure(self) -> None:
        target = self.add_target()
        failing = True

        def handler(request_value: httpx.Request) -> httpx.Response:
            if failing:
                return httpx.Response(
                    429,
                    headers={"Retry-After": "1"},
                )
            return wallet_rpc_handler(request_value)

        async with httpx.AsyncClient(
            transport=httpx.MockTransport(handler)
        ) as client:
            service = WatchlistService(
                self.settings,
                self.repository,
                self.alert_repository,
                scanner=WatchlistScanner(self.settings, client=client),
                scan_locks=self.locks,
            )
            failed = await service.scan_target(target.id)
            failing = False
            recovered = await service.scan_target(target.id)

        self.assertEqual(failed.snapshot.scan_status, "failed")
        self.assertEqual(recovered.snapshot.scan_status, "complete")
        current = next(
            item
            for item in service.get_watchlist(self.watchlist_id).targets
            if item.id == target.id
        )
        self.assertIsNotNone(current.last_failure_at)
        self.assertIsNotNone(current.last_successful_scan_at)
        self.assertEqual(current.monitoring_state, "monitoring_disabled")

    async def test_monitoring_api_configuration_and_health(self) -> None:
        application = create_app(
            self.settings,
            alert_repository=self.alert_repository,
        )
        application.dependency_overrides[get_watchlist_service] = (
            lambda: self.service
        )

        initial = await request(
            application,
            "GET",
            "/api/v1/watchlists/monitor",
        )
        updated = await request(
            application,
            "PATCH",
            "/api/v1/watchlists/monitor",
            json={"enabled": True, "poll_interval_seconds": 60},
        )
        health = await request(
            application,
            "GET",
            "/api/v1/watchlists/monitor/health",
        )

        self.assertEqual(initial.status_code, 200)
        self.assertFalse(initial.json()["config"]["enabled"])
        self.assertEqual(updated.status_code, 200)
        self.assertTrue(updated.json()["config"]["enabled"])
        self.assertEqual(
            updated.json()["config"]["poll_interval_seconds"],
            60,
        )
        self.assertEqual(health.status_code, 200)
        self.assertFalse(health.json()["scheduler_started"])
