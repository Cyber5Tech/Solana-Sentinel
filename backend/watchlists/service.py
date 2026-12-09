from datetime import datetime, timedelta, timezone

from api.schemas.watchlists import (
    WatchEventListResponse,
    WatchlistCreateRequest,
    WatchlistDetailResponse,
    WatchlistListResponse,
    WatchlistTargetCreateRequest,
    WatchlistTargetRecord,
    WatchlistTargetUpdateRequest,
    WatchlistUpdateRequest,
    WatchlistMonitorConfig,
    WatchlistMonitorUpdateRequest,
    WatchTargetScanResponse,
    WatchTargetSnapshotListResponse,
)
from config import Settings
from storage.errors import (
    DuplicateWatchlistEntryError,
    WatchlistNotFoundError,
    WatchlistPersistenceError,
    WatchlistTargetNotFoundError,
)
from storage.repository import AlertRepository
from storage.watchlist_repository import WatchlistRepository
from watchtower.addresses import normalize_solana_address
from watchtower.watchlist_scanner import WatchlistScanner

from .errors import (
    DuplicateWatchlistEntry,
    WatchlistNotFound,
    WatchlistStorageFailure,
    WatchlistTargetNotFound,
    WatchlistValidationError,
    WatchlistScanInProgress,
)
from .locks import ScanLockRegistry


class WatchlistService:
    """Coordinate watchlist persistence and bounded on-demand scans."""

    def __init__(
        self,
        settings: Settings,
        repository: WatchlistRepository,
        alert_repository: AlertRepository,
        scanner: WatchlistScanner | None = None,
        scan_locks: ScanLockRegistry | None = None,
    ) -> None:
        self.settings = settings
        self.repository = repository
        self.alert_repository = alert_repository
        self.scanner = scanner or WatchlistScanner(settings)
        self.scan_locks = scan_locks or ScanLockRegistry()

    def create_watchlist(
        self,
        request: WatchlistCreateRequest,
    ) -> WatchlistDetailResponse:
        return self._storage(lambda: self.repository.create_watchlist(
            request.name,
            request.description,
        ))

    def list_watchlists(self) -> WatchlistListResponse:
        return self._storage(self.repository.list_watchlists)

    def get_watchlist(
        self,
        watchlist_id: str,
        *,
        target_type: str | None = None,
        network: str | None = None,
        active: bool | None = None,
    ) -> WatchlistDetailResponse:
        detail = self._storage(
            lambda: self.repository.get_watchlist(
                watchlist_id,
                target_type=target_type,
                network=network,
                active=active,
            )
        )
        if detail is None:
            raise WatchlistNotFound("Watchlist not found.")
        return self._enrich_watchlist(detail)

    def update_watchlist(
        self,
        watchlist_id: str,
        request: WatchlistUpdateRequest,
    ) -> WatchlistDetailResponse:
        detail = self._storage(
            lambda: self.repository.update_watchlist(watchlist_id, request)
        )
        return self._enrich_watchlist(detail)

    def delete_watchlist(self, watchlist_id: str) -> None:
        self._storage(lambda: self.repository.delete_watchlist(watchlist_id))

    def add_target(
        self,
        watchlist_id: str,
        request: WatchlistTargetCreateRequest,
    ) -> WatchlistTargetRecord:
        address = self._normalize_address(request.address)
        self._validate_network(request.network)
        normalized_request = request.model_copy(update={"address": address})
        target = self._storage(
            lambda: self.repository.add_target(
                watchlist_id,
                normalized_request,
            )
        )
        return self._enrich_target(target)

    def update_target(
        self,
        watchlist_id: str,
        target_id: str,
        request: WatchlistTargetUpdateRequest,
    ) -> WatchlistTargetRecord:
        target = self._storage(
            lambda: self.repository.update_target(
                watchlist_id,
                target_id,
                request,
            )
        )
        return self._enrich_target(target)

    def delete_target(self, watchlist_id: str, target_id: str) -> None:
        self._storage(
            lambda: self.repository.delete_target(watchlist_id, target_id)
        )

    async def scan_target(self, target_id: str) -> WatchTargetScanResponse:
        target = self._storage(lambda: self.repository.get_target(target_id))
        if target is None:
            raise WatchlistTargetNotFound("Watchlist target not found.")
        self._validate_network(target.network)
        if not await self.scan_locks.try_acquire(target_id):
            raise WatchlistScanInProgress(
                "A scan is already running for this target."
            )

        try:
            result = await self.scanner.scan(target)
            detection_evaluation_id: str | None = None
            if result.detection_response is not None:
                try:
                    detection_evaluation_id = (
                        self.alert_repository.record_evaluation(
                            result.detection_response
                        )
                    )
                    result.evidence_provenance[
                        "detection_evaluation_id"
                    ] = detection_evaluation_id
                except Exception:
                    result.warnings.append(
                        "detection_persistence: The detection evaluation could not "
                        "be persisted."
                    )
                    result.scan_status = "partial"
                    result.evidence_completeness = "partial"

            snapshot, events = self._storage(
                lambda: self.repository.record_scan(
                    target_id,
                    observed_state=result.observed_state,
                    evidence_provenance=result.evidence_provenance,
                    scan_status=result.scan_status,
                    evidence_completeness=result.evidence_completeness,
                    warnings=result.warnings,
                    detection_evaluation_id=detection_evaluation_id,
                )
            )
            updated_target = self.repository.get_target(target_id)
            if updated_target is None:
                raise WatchlistTargetNotFound("Watchlist target not found.")
            return WatchTargetScanResponse(
                target=self._enrich_target(updated_target),
                snapshot=snapshot,
                events=events,
            )
        finally:
            await self.scan_locks.release(target_id)

    def get_monitor_config(self) -> WatchlistMonitorConfig:
        return self._storage(
            lambda: self.repository.get_monitor_config(
                default_enabled=self.settings.watchlist_monitor_enabled,
                default_interval_seconds=(
                    self.settings.watchlist_monitor_poll_interval_seconds
                ),
            )
        )

    def update_monitor_config(
        self,
        request: WatchlistMonitorUpdateRequest,
    ) -> WatchlistMonitorConfig:
        return self._storage(
            lambda: self.repository.update_monitor_config(
                request,
                default_enabled=self.settings.watchlist_monitor_enabled,
                default_interval_seconds=(
                    self.settings.watchlist_monitor_poll_interval_seconds
                ),
            )
        )

    def list_monitoring_targets(self) -> list[WatchlistTargetRecord]:
        targets = self._storage(self.repository.list_monitoring_targets)
        config = self.get_monitor_config()
        now = datetime.now(timezone.utc)
        return [
            self._enrich_target(target, config=config, now=now)
            for target in targets
        ]

    def list_scans(
        self,
        target_id: str,
        *,
        limit: int,
        offset: int,
    ) -> WatchTargetSnapshotListResponse:
        return self._storage(
            lambda: self.repository.list_scans(
                target_id,
                limit=limit,
                offset=offset,
            )
        )

    def list_events(
        self,
        target_id: str,
        *,
        limit: int,
        offset: int,
    ) -> WatchEventListResponse:
        return self._storage(
            lambda: self.repository.list_events(
                target_id,
                limit=limit,
                offset=offset,
            )
        )

    def _normalize_address(self, address: str) -> str:
        try:
            return normalize_solana_address(address)
        except ValueError as error:
            raise WatchlistValidationError(str(error)) from error

    def _validate_network(self, network: str) -> None:
        if network != self.settings.solana_network:
            raise WatchlistValidationError(
                "Target network must match the backend's configured "
                f"{self.settings.solana_network} RPC network."
            )

    def _enrich_watchlist(
        self,
        detail: WatchlistDetailResponse,
    ) -> WatchlistDetailResponse:
        config = self.get_monitor_config()
        now = datetime.now(timezone.utc)
        return detail.model_copy(
            update={
                "targets": [
                    self._enrich_target(target, config=config, now=now)
                    for target in detail.targets
                ]
            }
        )

    def _enrich_target(
        self,
        target: WatchlistTargetRecord,
        *,
        config: WatchlistMonitorConfig | None = None,
        now: datetime | None = None,
    ) -> WatchlistTargetRecord:
        current_config = config or self.get_monitor_config()
        current_time = now or datetime.now(timezone.utc)
        interval = timedelta(seconds=current_config.poll_interval_seconds)
        next_scan = (
            (target.latest_scan_at or current_time) + interval
            if target.active and current_config.enabled
            else None
        )
        if not target.active:
            state = "paused"
        elif target.network != self.settings.solana_network:
            state = "network_mismatch"
        elif not current_config.enabled:
            state = "monitoring_disabled"
        elif target.id in self.scan_locks.active_target_ids:
            state = "scan_in_progress"
        elif target.last_successful_scan_at is None:
            state = "never_scanned"
        elif current_time - target.last_successful_scan_at > interval * 2:
            state = "stale"
        else:
            state = "active"
        return target.model_copy(
            update={
                "next_scheduled_scan_at": next_scan,
                "monitoring_state": state,
            }
        )

    def _storage(self, operation):
        try:
            return operation()
        except WatchlistNotFoundError as error:
            raise WatchlistNotFound("Watchlist not found.") from error
        except WatchlistTargetNotFoundError as error:
            raise WatchlistTargetNotFound(
                "Watchlist target not found."
            ) from error
        except DuplicateWatchlistEntryError as error:
            raise DuplicateWatchlistEntry(str(error)) from error
        except WatchlistPersistenceError as error:
            raise WatchlistStorageFailure(str(error)) from error
