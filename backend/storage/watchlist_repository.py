import hashlib
import json
import sqlite3
import uuid
from datetime import datetime, timezone
from typing import Any

from api.schemas.watchlists import (
    AssociatedAlertSummary,
    WatchEventRecord,
    WatchEventListResponse,
    WatchlistDetailResponse,
    WatchlistListResponse,
    WatchlistSummary,
    WatchlistTargetCreateRequest,
    WatchlistTargetRecord,
    WatchlistTargetUpdateRequest,
    WatchlistMonitorConfig,
    WatchlistMonitorUpdateRequest,
    WatchlistUpdateRequest,
    WatchTargetSnapshotListResponse,
    WatchTargetSnapshotRecord,
)

from .correlations import linked_alerts_by_evaluation
from .database import SQLiteDatabase
from .errors import (
    DuplicateWatchlistEntryError,
    WatchlistNotFoundError,
    WatchlistPersistenceError,
    WatchlistTargetNotFoundError,
)


class WatchlistRepository:
    """Persist watchlists, targets and immutable scan/event history."""

    def __init__(self, database: SQLiteDatabase) -> None:
        self.database = database
        self.database.initialize()

    def create_watchlist(
        self,
        name: str,
        description: str | None,
    ) -> WatchlistDetailResponse:
        watchlist_id = uuid.uuid4().hex
        now = _iso(datetime.now(timezone.utc))
        try:
            with self.database.transaction() as connection:
                connection.execute(
                    """
                    INSERT INTO watchlists (
                        id, name, description, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?)
                    """,
                    (watchlist_id, name, description, now, now),
                )
        except sqlite3.IntegrityError as error:
            raise DuplicateWatchlistEntryError(
                "An active watchlist with that name already exists."
            ) from error
        except sqlite3.Error as error:
            raise WatchlistPersistenceError(
                "The watchlist could not be created."
            ) from error

        detail = self.get_watchlist(watchlist_id)
        if detail is None:
            raise WatchlistPersistenceError(
                "The newly created watchlist could not be read."
            )
        return detail

    def list_watchlists(self) -> WatchlistListResponse:
        try:
            with self.database.connect() as connection:
                rows = connection.execute(
                    f"""
                    SELECT {_watchlist_summary_columns()}
                    FROM watchlists w
                    WHERE w.deleted_at IS NULL
                    ORDER BY w.updated_at DESC
                    """
                ).fetchall()
        except sqlite3.Error as error:
            raise WatchlistPersistenceError(
                "Watchlists could not be read."
            ) from error
        items = [_watchlist_summary(row) for row in rows]
        return WatchlistListResponse(items=items, total=len(items))

    def get_watchlist(
        self,
        watchlist_id: str,
        *,
        target_type: str | None = None,
        network: str | None = None,
        active: bool | None = None,
    ) -> WatchlistDetailResponse | None:
        clauses = ["w.id = ?", "w.deleted_at IS NULL"]
        parameters: list[Any] = [watchlist_id]
        if target_type is not None:
            clauses.append("t.target_type = ?")
            parameters.append(target_type)
        if network is not None:
            clauses.append("t.network = ?")
            parameters.append(network)
        if active is not None:
            clauses.append("t.active = ?")
            parameters.append(1 if active else 0)

        try:
            with self.database.connect() as connection:
                watchlist_row = connection.execute(
                    f"""
                    SELECT {_watchlist_summary_columns()}
                    FROM watchlists w
                    WHERE w.id = ? AND w.deleted_at IS NULL
                    """,
                    (watchlist_id,),
                ).fetchone()
                if watchlist_row is None:
                    return None

                target_rows = connection.execute(
                    f"""
                    SELECT {_target_columns()}
                    FROM watchlist_targets t
                    LEFT JOIN watch_target_snapshots latest
                        ON latest.id = (
                            SELECT s.id
                            FROM watch_target_snapshots s
                            WHERE s.target_id = t.id
                            ORDER BY s.scanned_at DESC
                            LIMIT 1
                        )
                    LEFT JOIN watch_target_snapshots latest_success
                        ON latest_success.id = (
                            SELECT s.id
                            FROM watch_target_snapshots s
                            WHERE s.target_id = t.id
                              AND s.scan_status != 'failed'
                            ORDER BY s.scanned_at DESC
                            LIMIT 1
                        )
                    LEFT JOIN watch_target_snapshots latest_failure
                        ON latest_failure.id = (
                            SELECT s.id
                            FROM watch_target_snapshots s
                            WHERE s.target_id = t.id
                              AND s.scan_status = 'failed'
                            ORDER BY s.scanned_at DESC
                            LIMIT 1
                        )
                    WHERE t.watchlist_id = ?
                      AND t.deleted_at IS NULL
                      AND {" AND ".join(clauses[2:]) if len(clauses) > 2 else "1 = 1"}
                    ORDER BY t.created_at DESC
                    """,
                    [watchlist_id, *parameters[1:]],
                ).fetchall()
        except sqlite3.Error as error:
            raise WatchlistPersistenceError(
                "The watchlist could not be read."
            ) from error

        summary = _watchlist_summary(watchlist_row)
        return WatchlistDetailResponse(
            **summary.model_dump(),
            targets=[_target_record(row) for row in target_rows],
        )

    def update_watchlist(
        self,
        watchlist_id: str,
        request: WatchlistUpdateRequest,
    ) -> WatchlistDetailResponse:
        assignments: list[str] = []
        parameters: list[Any] = []
        if "name" in request.model_fields_set:
            assignments.append("name = ?")
            parameters.append(request.name)
        if "description" in request.model_fields_set:
            assignments.append("description = ?")
            parameters.append(request.description)
        assignments.append("updated_at = ?")
        parameters.append(_iso(datetime.now(timezone.utc)))

        try:
            with self.database.transaction() as connection:
                cursor = connection.execute(
                    f"""
                    UPDATE watchlists
                    SET {", ".join(assignments)}
                    WHERE id = ? AND deleted_at IS NULL
                    """,
                    [*parameters, watchlist_id],
                )
                if cursor.rowcount == 0:
                    raise WatchlistNotFoundError("Watchlist not found.")
        except sqlite3.IntegrityError as error:
            raise DuplicateWatchlistEntryError(
                "An active watchlist with that name already exists."
            ) from error
        except WatchlistNotFoundError:
            raise
        except sqlite3.Error as error:
            raise WatchlistPersistenceError(
                "The watchlist could not be updated."
            ) from error

        detail = self.get_watchlist(watchlist_id)
        if detail is None:
            raise WatchlistNotFoundError("Watchlist not found.")
        return detail

    def delete_watchlist(self, watchlist_id: str) -> None:
        now = _iso(datetime.now(timezone.utc))
        try:
            with self.database.transaction() as connection:
                cursor = connection.execute(
                    """
                    UPDATE watchlists
                    SET deleted_at = ?, updated_at = ?
                    WHERE id = ? AND deleted_at IS NULL
                    """,
                    (now, now, watchlist_id),
                )
                if cursor.rowcount == 0:
                    raise WatchlistNotFoundError("Watchlist not found.")
                connection.execute(
                    """
                    UPDATE watchlist_targets
                    SET active = 0, updated_at = ?
                    WHERE watchlist_id = ? AND deleted_at IS NULL
                    """,
                    (now, watchlist_id),
                )
        except WatchlistNotFoundError:
            raise
        except sqlite3.Error as error:
            raise WatchlistPersistenceError(
                "The watchlist could not be deleted."
            ) from error

    def add_target(
        self,
        watchlist_id: str,
        request: WatchlistTargetCreateRequest,
    ) -> WatchlistTargetRecord:
        target_id = uuid.uuid4().hex
        now = _iso(datetime.now(timezone.utc))
        try:
            with self.database.transaction() as connection:
                watchlist = connection.execute(
                    """
                    SELECT id FROM watchlists
                    WHERE id = ? AND deleted_at IS NULL
                    """,
                    (watchlist_id,),
                ).fetchone()
                if watchlist is None:
                    raise WatchlistNotFoundError("Watchlist not found.")

                duplicate = connection.execute(
                    """
                    SELECT id FROM watchlist_targets
                    WHERE watchlist_id = ?
                      AND address = ?
                      AND target_type = ?
                      AND network = ?
                      AND deleted_at IS NULL
                    """,
                    (
                        watchlist_id,
                        request.address,
                        request.target_type,
                        request.network,
                    ),
                ).fetchone()
                if duplicate is not None:
                    raise DuplicateWatchlistEntryError(
                        "That address is already in this watchlist."
                    )

                connection.execute(
                    """
                    INSERT INTO watchlist_targets (
                        id, watchlist_id, address, target_type, network,
                        label, description, active, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?, ?)
                    """,
                    (
                        target_id,
                        watchlist_id,
                        request.address,
                        request.target_type,
                        request.network,
                        request.label,
                        request.description,
                        now,
                        now,
                    ),
                )
                connection.execute(
                    """
                    UPDATE watchlists SET updated_at = ? WHERE id = ?
                    """,
                    (now, watchlist_id),
                )
        except (WatchlistNotFoundError, DuplicateWatchlistEntryError):
            raise
        except sqlite3.IntegrityError as error:
            raise DuplicateWatchlistEntryError(
                "That address is already in this watchlist."
            ) from error
        except sqlite3.Error as error:
            raise WatchlistPersistenceError(
                "The watchlist target could not be created."
            ) from error

        target = self.get_target(target_id)
        if target is None:
            raise WatchlistPersistenceError(
                "The newly created target could not be read."
            )
        return target

    def get_monitor_config(
        self,
        *,
        default_enabled: bool,
        default_interval_seconds: int,
    ) -> WatchlistMonitorConfig:
        now = _iso(datetime.now(timezone.utc))
        try:
            with self.database.transaction() as connection:
                row = connection.execute(
                    "SELECT * FROM watchlist_monitor_config WHERE id = 1"
                ).fetchone()
                if row is None:
                    connection.execute(
                        """
                        INSERT INTO watchlist_monitor_config (
                            id, enabled, poll_interval_seconds, updated_at
                        ) VALUES (1, ?, ?, ?)
                        """,
                        (
                            1 if default_enabled else 0,
                            default_interval_seconds,
                            now,
                        ),
                    )
                    row = connection.execute(
                        "SELECT * FROM watchlist_monitor_config WHERE id = 1"
                    ).fetchone()
        except sqlite3.Error as error:
            raise WatchlistPersistenceError(
                "Watchlist monitoring configuration could not be read."
            ) from error
        return _monitor_config(row)

    def update_monitor_config(
        self,
        request: WatchlistMonitorUpdateRequest,
        *,
        default_enabled: bool,
        default_interval_seconds: int,
    ) -> WatchlistMonitorConfig:
        current = self.get_monitor_config(
            default_enabled=default_enabled,
            default_interval_seconds=default_interval_seconds,
        )
        enabled = current.enabled if request.enabled is None else request.enabled
        interval = (
            current.poll_interval_seconds
            if request.poll_interval_seconds is None
            else request.poll_interval_seconds
        )
        now = _iso(datetime.now(timezone.utc))
        try:
            with self.database.transaction() as connection:
                connection.execute(
                    """
                    UPDATE watchlist_monitor_config
                    SET enabled = ?, poll_interval_seconds = ?, updated_at = ?
                    WHERE id = 1
                    """,
                    (1 if enabled else 0, interval, now),
                )
        except sqlite3.Error as error:
            raise WatchlistPersistenceError(
                "Watchlist monitoring configuration could not be updated."
            ) from error
        return WatchlistMonitorConfig(
            enabled=enabled,
            poll_interval_seconds=interval,
            min_poll_interval_seconds=30,
            max_poll_interval_seconds=3600,
            updated_at=now,
        )

    def list_monitoring_targets(self) -> list[WatchlistTargetRecord]:
        try:
            with self.database.connect() as connection:
                rows = connection.execute(
                    f"""
                    SELECT {_target_columns()}
                    FROM watchlist_targets t
                    JOIN watchlists w ON w.id = t.watchlist_id
                    LEFT JOIN watch_target_snapshots latest
                        ON latest.id = (
                            SELECT s.id
                            FROM watch_target_snapshots s
                            WHERE s.target_id = t.id
                            ORDER BY s.scanned_at DESC
                            LIMIT 1
                        )
                    LEFT JOIN watch_target_snapshots latest_success
                        ON latest_success.id = (
                            SELECT s.id
                            FROM watch_target_snapshots s
                            WHERE s.target_id = t.id
                              AND s.scan_status != 'failed'
                            ORDER BY s.scanned_at DESC
                            LIMIT 1
                        )
                    LEFT JOIN watch_target_snapshots latest_failure
                        ON latest_failure.id = (
                            SELECT s.id
                            FROM watch_target_snapshots s
                            WHERE s.target_id = t.id
                              AND s.scan_status = 'failed'
                            ORDER BY s.scanned_at DESC
                            LIMIT 1
                        )
                    WHERE t.active = 1
                      AND t.deleted_at IS NULL
                      AND w.deleted_at IS NULL
                    ORDER BY t.network, t.id
                    """
                ).fetchall()
        except sqlite3.Error as error:
            raise WatchlistPersistenceError(
                "Active monitoring targets could not be read."
            ) from error
        return [_target_record(row) for row in rows]

    def get_target(self, target_id: str) -> WatchlistTargetRecord | None:
        try:
            with self.database.connect() as connection:
                row = connection.execute(
                    f"""
                    SELECT {_target_columns()}
                    FROM watchlist_targets t
                    JOIN watchlists w ON w.id = t.watchlist_id
                    LEFT JOIN watch_target_snapshots latest
                        ON latest.id = (
                            SELECT s.id
                            FROM watch_target_snapshots s
                            WHERE s.target_id = t.id
                            ORDER BY s.scanned_at DESC
                            LIMIT 1
                        )
                    LEFT JOIN watch_target_snapshots latest_success
                        ON latest_success.id = (
                            SELECT s.id
                            FROM watch_target_snapshots s
                            WHERE s.target_id = t.id
                              AND s.scan_status != 'failed'
                            ORDER BY s.scanned_at DESC
                            LIMIT 1
                        )
                    LEFT JOIN watch_target_snapshots latest_failure
                        ON latest_failure.id = (
                            SELECT s.id
                            FROM watch_target_snapshots s
                            WHERE s.target_id = t.id
                              AND s.scan_status = 'failed'
                            ORDER BY s.scanned_at DESC
                            LIMIT 1
                        )
                    WHERE t.id = ?
                      AND t.deleted_at IS NULL
                      AND w.deleted_at IS NULL
                    """,
                    (target_id,),
                ).fetchone()
        except sqlite3.Error as error:
            raise WatchlistPersistenceError(
                "The watchlist target could not be read."
            ) from error
        return _target_record(row) if row is not None else None

    def update_target(
        self,
        watchlist_id: str,
        target_id: str,
        request: WatchlistTargetUpdateRequest,
    ) -> WatchlistTargetRecord:
        assignments: list[str] = []
        parameters: list[Any] = []
        if "label" in request.model_fields_set:
            assignments.append("label = ?")
            parameters.append(request.label)
        if "description" in request.model_fields_set:
            assignments.append("description = ?")
            parameters.append(request.description)
        if "active" in request.model_fields_set:
            assignments.append("active = ?")
            parameters.append(1 if request.active else 0)
        assignments.append("updated_at = ?")
        now = _iso(datetime.now(timezone.utc))
        parameters.append(now)

        try:
            with self.database.transaction() as connection:
                cursor = connection.execute(
                    f"""
                    UPDATE watchlist_targets
                    SET {", ".join(assignments)}
                    WHERE id = ?
                      AND watchlist_id = ?
                      AND deleted_at IS NULL
                    """,
                    [*parameters, target_id, watchlist_id],
                )
                if cursor.rowcount == 0:
                    raise WatchlistTargetNotFoundError(
                        "Watchlist target not found."
                    )
                connection.execute(
                    """
                    UPDATE watchlists SET updated_at = ? WHERE id = ?
                    """,
                    (now, watchlist_id),
                )
        except WatchlistTargetNotFoundError:
            raise
        except sqlite3.Error as error:
            raise WatchlistPersistenceError(
                "The watchlist target could not be updated."
            ) from error

        target = self.get_target(target_id)
        if target is None:
            raise WatchlistTargetNotFoundError(
                "Watchlist target not found."
            )
        return target

    def delete_target(self, watchlist_id: str, target_id: str) -> None:
        now = _iso(datetime.now(timezone.utc))
        try:
            with self.database.transaction() as connection:
                cursor = connection.execute(
                    """
                    UPDATE watchlist_targets
                    SET deleted_at = ?, active = 0, updated_at = ?
                    WHERE id = ?
                      AND watchlist_id = ?
                      AND deleted_at IS NULL
                    """,
                    (now, now, target_id, watchlist_id),
                )
                if cursor.rowcount == 0:
                    raise WatchlistTargetNotFoundError(
                        "Watchlist target not found."
                    )
                connection.execute(
                    """
                    UPDATE watchlists SET updated_at = ? WHERE id = ?
                    """,
                    (now, watchlist_id),
                )
        except WatchlistTargetNotFoundError:
            raise
        except sqlite3.Error as error:
            raise WatchlistPersistenceError(
                "The watchlist target could not be deleted."
            ) from error

    def record_scan(
        self,
        target_id: str,
        *,
        observed_state: dict[str, Any],
        evidence_provenance: dict[str, Any],
        scan_status: str,
        evidence_completeness: str,
        warnings: list[str],
        detection_evaluation_id: str | None = None,
    ) -> tuple[WatchTargetSnapshotRecord, list[WatchEventRecord]]:
        snapshot_id = uuid.uuid4().hex
        observed_at = _iso(datetime.now(timezone.utc))
        observed_json = _json(observed_state)
        provenance_json = _json(evidence_provenance)
        warnings_json = _json(warnings)
        snapshot_hash = hashlib.sha256(observed_json.encode()).hexdigest()
        detection_evaluation_id = detection_evaluation_id or _optional_string(
            evidence_provenance.get("detection_evaluation_id")
        )
        events: list[WatchEventRecord] = []
        associated_alerts: dict[str, list[AssociatedAlertSummary]] = {}

        try:
            with self.database.transaction() as connection:
                target = connection.execute(
                    """
                    SELECT t.id, t.network
                    FROM watchlist_targets t
                    JOIN watchlists w ON w.id = t.watchlist_id
                    WHERE t.id = ?
                      AND t.deleted_at IS NULL
                      AND w.deleted_at IS NULL
                    """,
                    (target_id,),
                ).fetchone()
                if target is None:
                    raise WatchlistTargetNotFoundError(
                        "Watchlist target not found."
                    )

                previous = connection.execute(
                    """
                    SELECT *
                    FROM watch_target_snapshots
                    WHERE target_id = ? AND scan_status != 'failed'
                    ORDER BY scanned_at DESC
                    LIMIT 1
                    """,
                    (target_id,),
                ).fetchone()

                connection.execute(
                    """
                    INSERT INTO watch_target_snapshots (
                        id, target_id, scanned_at, observed_state_json,
                        snapshot_hash, evidence_provenance_json,
                        scan_status, evidence_completeness, warnings_json,
                        detection_evaluation_id
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        snapshot_id,
                        target_id,
                        observed_at,
                        observed_json,
                        snapshot_hash,
                        provenance_json,
                        scan_status,
                        evidence_completeness,
                        warnings_json,
                        detection_evaluation_id,
                    ),
                )

                if scan_status != "failed" and (
                    previous is None or previous["snapshot_hash"] != snapshot_hash
                ):
                    event_id = uuid.uuid4().hex
                    event_type = (
                        "initial_observation"
                        if previous is None
                        else "state_changed"
                    )
                    previous_json = (
                        "{}"
                        if previous is None
                        else previous["observed_state_json"]
                    )
                    connection.execute(
                        """
                        INSERT INTO watch_events (
                            id, target_id, snapshot_id, event_type,
                            previous_state_json, current_state_json,
                            observed_at, evidence_provenance_json
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            event_id,
                            target_id,
                            snapshot_id,
                            event_type,
                            previous_json,
                            observed_json,
                            observed_at,
                            provenance_json,
                        ),
                    )
                    events.append(
                        WatchEventRecord(
                            id=event_id,
                            target_id=target_id,
                            snapshot_id=snapshot_id,
                            event_type=event_type,
                            previous_state=json.loads(previous_json),
                            current_state=observed_state,
                            observed_at=observed_at,
                            evidence_provenance=evidence_provenance,
                        )
                    )
                if detection_evaluation_id:
                    associated_alerts = linked_alerts_by_evaluation(
                        connection,
                        [detection_evaluation_id],
                    )
        except WatchlistTargetNotFoundError:
            raise
        except sqlite3.Error as error:
            raise WatchlistPersistenceError(
                "The scan result could not be stored."
            ) from error

        snapshot = WatchTargetSnapshotRecord(
            id=snapshot_id,
            target_id=target_id,
            network=target["network"],
            detection_evaluation_id=detection_evaluation_id,
            scanned_at=observed_at,
            observed_state=observed_state,
            snapshot_hash=snapshot_hash,
            evidence_provenance=evidence_provenance,
            scan_status=scan_status,
            evidence_completeness=evidence_completeness,
            warnings=warnings,
            associated_alerts=associated_alerts.get(
                str(detection_evaluation_id),
                [],
            ),
        )
        return snapshot, events

    def list_scans(
        self,
        target_id: str,
        *,
        limit: int,
        offset: int,
    ) -> WatchTargetSnapshotListResponse:
        try:
            with self.database.connect() as connection:
                target_exists = connection.execute(
                    "SELECT id FROM watchlist_targets WHERE id = ?",
                    (target_id,),
                ).fetchone()
                if target_exists is None:
                    raise WatchlistTargetNotFoundError(
                        "Watchlist target not found."
                    )
                total = connection.execute(
                    """
                    SELECT COUNT(*) FROM watch_target_snapshots
                    WHERE target_id = ?
                    """,
                    (target_id,),
                ).fetchone()[0]
                rows = connection.execute(
                    """
                    SELECT * FROM watch_target_snapshots
                    WHERE target_id = ?
                    ORDER BY scanned_at DESC
                    LIMIT ? OFFSET ?
                    """,
                    (target_id, limit, offset),
                ).fetchall()
                evaluation_ids = [
                    str(row["detection_evaluation_id"])
                    for row in rows
                    if row["detection_evaluation_id"]
                ]
                associated_alerts = linked_alerts_by_evaluation(
                    connection,
                    evaluation_ids,
                )
        except WatchlistTargetNotFoundError:
            raise
        except sqlite3.Error as error:
            raise WatchlistPersistenceError(
                "Watchlist scan history could not be read."
            ) from error
        return WatchTargetSnapshotListResponse(
            items=[
                _snapshot(
                    row,
                    associated_alerts.get(
                        str(row["detection_evaluation_id"]),
                        [],
                    ),
                )
                for row in rows
            ],
            total=int(total),
            limit=limit,
            offset=offset,
        )

    def list_events(
        self,
        target_id: str,
        *,
        limit: int,
        offset: int,
    ) -> WatchEventListResponse:
        try:
            with self.database.connect() as connection:
                target_exists = connection.execute(
                    "SELECT id FROM watchlist_targets WHERE id = ?",
                    (target_id,),
                ).fetchone()
                if target_exists is None:
                    raise WatchlistTargetNotFoundError(
                        "Watchlist target not found."
                    )
                total = connection.execute(
                    """
                    SELECT COUNT(*) FROM watch_events
                    WHERE target_id = ?
                    """,
                    (target_id,),
                ).fetchone()[0]
                rows = connection.execute(
                    """
                    SELECT * FROM watch_events
                    WHERE target_id = ?
                    ORDER BY observed_at DESC
                    LIMIT ? OFFSET ?
                    """,
                    (target_id, limit, offset),
                ).fetchall()
        except WatchlistTargetNotFoundError:
            raise
        except sqlite3.Error as error:
            raise WatchlistPersistenceError(
                "Watchlist events could not be read."
            ) from error
        return WatchEventListResponse(
            items=[_event(row) for row in rows],
            total=int(total),
            limit=limit,
            offset=offset,
        )

def _watchlist_summary_columns() -> str:
    return """
        w.id, w.name, w.description, w.created_at, w.updated_at,
        (
            SELECT COUNT(*)
            FROM watchlist_targets t
            WHERE t.watchlist_id = w.id AND t.deleted_at IS NULL
        ) AS target_count,
        (
            SELECT COUNT(*)
            FROM watchlist_targets t
            WHERE t.watchlist_id = w.id
              AND t.deleted_at IS NULL
              AND t.active = 1
        ) AS active_target_count,
        (
            SELECT MAX(s.scanned_at)
            FROM watch_target_snapshots s
            JOIN watchlist_targets t ON t.id = s.target_id
            WHERE t.watchlist_id = w.id AND t.deleted_at IS NULL
        ) AS last_scan_at
    """


def _target_columns() -> str:
    return """
        t.id, t.watchlist_id, t.address, t.target_type, t.network,
        t.label, t.description, t.active, t.created_at, t.updated_at,
        latest.scanned_at AS latest_scan_at,
        latest.scan_status AS latest_scan_status,
        latest.evidence_completeness AS latest_evidence_completeness,
        latest_success.scanned_at AS last_successful_scan_at,
        latest_failure.scanned_at AS last_failure_at,
        latest_failure.warnings_json AS last_failure_warnings_json
    """


def _watchlist_summary(row: sqlite3.Row) -> WatchlistSummary:
    return WatchlistSummary(
        id=row["id"],
        name=row["name"],
        description=row["description"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
        target_count=row["target_count"],
        active_target_count=row["active_target_count"],
        last_scan_at=row["last_scan_at"],
    )


def _target_record(row: sqlite3.Row) -> WatchlistTargetRecord:
    return WatchlistTargetRecord(
        id=row["id"],
        watchlist_id=row["watchlist_id"],
        address=row["address"],
        target_type=row["target_type"],
        network=row["network"],
        label=row["label"],
        description=row["description"],
        active=bool(row["active"]),
        created_at=row["created_at"],
        updated_at=row["updated_at"],
        latest_scan_at=row["latest_scan_at"],
        latest_scan_status=row["latest_scan_status"],
        latest_evidence_completeness=row["latest_evidence_completeness"],
        last_successful_scan_at=row["last_successful_scan_at"],
        last_failure_at=row["last_failure_at"],
        last_failure_code=_failure_code(
            row["last_failure_warnings_json"]
        ),
    )


def _snapshot(
    row: sqlite3.Row,
    associated_alerts: list[AssociatedAlertSummary],
) -> WatchTargetSnapshotRecord:
    provenance = json.loads(row["evidence_provenance_json"])
    return WatchTargetSnapshotRecord(
        id=row["id"],
        target_id=row["target_id"],
        network=_optional_network(provenance.get("network")),
        detection_evaluation_id=row["detection_evaluation_id"],
        scanned_at=row["scanned_at"],
        observed_state=json.loads(row["observed_state_json"]),
        snapshot_hash=row["snapshot_hash"],
        evidence_provenance=provenance,
        scan_status=row["scan_status"],
        evidence_completeness=row["evidence_completeness"],
        warnings=json.loads(row["warnings_json"]),
        associated_alerts=associated_alerts,
    )


def _event(row: sqlite3.Row) -> WatchEventRecord:
    return WatchEventRecord(
        id=row["id"],
        target_id=row["target_id"],
        snapshot_id=row["snapshot_id"],
        event_type=row["event_type"],
        previous_state=json.loads(row["previous_state_json"]),
        current_state=json.loads(row["current_state_json"]),
        observed_at=row["observed_at"],
        evidence_provenance=json.loads(
            row["evidence_provenance_json"]
        ),
    )


def _monitor_config(row: sqlite3.Row) -> WatchlistMonitorConfig:
    return WatchlistMonitorConfig(
        enabled=bool(row["enabled"]),
        poll_interval_seconds=row["poll_interval_seconds"],
        min_poll_interval_seconds=30,
        max_poll_interval_seconds=3600,
        updated_at=row["updated_at"],
    )


def _failure_code(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    try:
        warnings = json.loads(value)
    except (json.JSONDecodeError, TypeError):
        return None
    if not isinstance(warnings, list) or not warnings:
        return None
    first = warnings[0]
    if not isinstance(first, str):
        return None
    return first.split(":", 1)[0][:100]


def _json(value: Any) -> str:
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    )


def _optional_string(value: Any) -> str | None:
    return value if isinstance(value, str) and value else None


def _optional_network(value: Any) -> str | None:
    return (
        value
        if value in {"devnet", "mainnet-beta", "testnet", "custom"}
        else None
    )


def _iso(value: datetime) -> str:
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
