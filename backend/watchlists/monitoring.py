import asyncio
import logging
from datetime import datetime, timedelta, timezone

from api.schemas.watchlists import (
    WatchlistMonitorHealth,
    WatchlistMonitorResponse,
    WatchlistTargetRecord,
)
from config import Settings

from .errors import WatchlistScanInProgress
from .locks import ScanLockRegistry
from .service import WatchlistService

logger = logging.getLogger(__name__)


class WatchlistMonitor:
    """Run bounded watchlist scans from the FastAPI application lifespan."""

    def __init__(
        self,
        settings: Settings,
        service: WatchlistService,
        locks: ScanLockRegistry,
    ) -> None:
        self.settings = settings
        self.service = service
        self.locks = locks
        self._task: asyncio.Task | None = None
        self._wake = asyncio.Event()
        self._stopping = False
        self._cycle_lock = asyncio.Lock()
        self._cycle_running = False
        self._cycle_completed = False
        self._last_cycle_started_at: datetime | None = None
        self._last_cycle_completed_at: datetime | None = None
        self._last_error: str | None = None
        self._next_run_at: datetime | None = None

    async def start(self) -> None:
        if self._task is not None and not self._task.done():
            return
        self._stopping = False
        self._task = asyncio.create_task(
            self._run_loop(),
            name="watchlist-monitor",
        )
        logger.info("Watchlist monitor scheduler started")

    async def stop(self) -> None:
        self._stopping = True
        self._wake.set()
        task = self._task
        self._task = None
        if task is not None and not task.done():
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        logger.info("Watchlist monitor scheduler stopped")

    def notify_configuration_changed(self) -> None:
        self._wake.set()

    def response(self) -> WatchlistMonitorResponse:
        config = self.service.get_monitor_config()
        targets = self.service.list_monitoring_targets()
        now = datetime.now(timezone.utc)
        due_count = sum(
            target.next_scheduled_scan_at is not None
            and target.next_scheduled_scan_at <= now
            and target.monitoring_state
            in {"active", "never_scanned", "stale"}
            for target in targets
        )
        health = WatchlistMonitorHealth(
            scheduler_started=bool(
                self._task is not None and not self._task.done()
            ),
            cycle_running=self._cycle_running,
            active_scan_count=len(self.locks.active_target_ids),
            active_target_count=len(targets),
            due_target_count=due_count,
            last_cycle_started_at=self._last_cycle_started_at,
            last_cycle_completed_at=self._last_cycle_completed_at,
            last_error=self._last_error,
            next_run_at=self._next_run_at,
        )
        return WatchlistMonitorResponse(config=config, health=health)

    async def run_cycle(self) -> None:
        if self._cycle_lock.locked():
            return
        async with self._cycle_lock:
            config = self.service.get_monitor_config()
            if not config.enabled:
                return
            self._cycle_running = True
            self._last_cycle_started_at = datetime.now(timezone.utc)
            self._cycle_completed = False
            self._last_error = None
            targets = self.service.list_monitoring_targets()
            now = datetime.now(timezone.utc)
            due_targets = [
                target
                for target in targets
                if target.monitoring_state
                in {"active", "never_scanned", "stale"}
                and target.next_scheduled_scan_at is not None
                and target.next_scheduled_scan_at <= now
            ]
            semaphore = asyncio.Semaphore(
                self.settings.watchlist_monitor_max_concurrency
            )

            async def scan_one(target: WatchlistTargetRecord) -> None:
                async with semaphore:
                    if target.network != self.settings.solana_network:
                        return
                    try:
                        await self.service.scan_target(target.id)
                    except WatchlistScanInProgress:
                        return
                    except Exception:
                        self._last_error = "watchlist_monitor_scan_failed"
                        logger.warning(
                            "Scheduled watchlist scan failed for target %s",
                            target.id,
                        )

            try:
                await asyncio.gather(
                    *(scan_one(target) for target in due_targets)
                )
            finally:
                self._cycle_running = False
                self._cycle_completed = True
                self._last_cycle_completed_at = datetime.now(timezone.utc)

    async def _run_loop(self) -> None:
        while not self._stopping:
            try:
                config = self.service.get_monitor_config()
                if config.enabled:
                    await self.run_cycle()
                    self._next_run_at = datetime.now(timezone.utc) + timedelta(
                        seconds=config.poll_interval_seconds
                    )
                    wait_seconds = float(config.poll_interval_seconds)
                else:
                    self._next_run_at = None
                    wait_seconds = None

                try:
                    await asyncio.wait_for(
                        self._wake.wait(),
                        timeout=wait_seconds,
                    )
                except TimeoutError:
                    pass
                self._wake.clear()
            except asyncio.CancelledError:
                raise
            except Exception:
                self._last_error = "watchlist_monitor_loop_failed"
                logger.exception("Watchlist monitor scheduler iteration failed")
                self._next_run_at = datetime.now(timezone.utc) + timedelta(
                    seconds=30
                )
                await asyncio.sleep(30)
        self._next_run_at = None
