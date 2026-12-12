import json
import sqlite3
from datetime import datetime, timezone

from api.schemas.demo import (
    DemoAlertSummary,
    DemoEvaluationSummary,
    DemoInvestigationSummary,
    DemoSummaryCounts,
    DemoSummaryResponse,
    DemoTokenSummary,
    DemoWatchlistTargetSummary,
)
from storage.database import SQLiteDatabase

DEMO_MINT = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
DEMO_NETWORK = "mainnet-beta"


class DemoSummaryService:
    """Read actual demo-token records without creating or updating data."""

    def __init__(self, database: SQLiteDatabase) -> None:
        self.database = database

    def get_summary(self) -> DemoSummaryResponse:
        try:
            with self.database.connect() as connection:
                alert_count = self._count(
                    connection,
                    "alerts",
                    "mint_address = ? AND network = ?",
                    (DEMO_MINT, DEMO_NETWORK),
                )
                evaluation_count = self._count(
                    connection,
                    "detection_evaluations",
                    "mint_address = ? AND network = ?",
                    (DEMO_MINT, DEMO_NETWORK),
                )
                investigation_count = self._count(
                    connection,
                    "investigations",
                    "mint_address = ? AND network = ?",
                    (DEMO_MINT, DEMO_NETWORK),
                )
                watchlist_count = self._count(
                    connection,
                    "watchlist_targets",
                    "address = ? AND network = ? AND deleted_at IS NULL",
                    (DEMO_MINT, DEMO_NETWORK),
                )

                latest_alert = self._latest_alert(connection)
                latest_evaluation = self._latest_evaluation(connection)
                latest_investigation = self._latest_investigation(connection)
                watchlist_target = self._watchlist_target(connection)
        except (sqlite3.Error, ValueError, KeyError, TypeError):
            raise DemoStorageError(
                "Demo-mode records could not be read."
            ) from None

        return DemoSummaryResponse(
            generated_at=datetime.now(timezone.utc),
            token=DemoTokenSummary(
                mint_address=DEMO_MINT,
                network=DEMO_NETWORK,
                label="USD Coin (Mainnet Beta public demo token)",
            ),
            counts=DemoSummaryCounts(
                alerts=alert_count,
                evaluations=evaluation_count,
                investigations=investigation_count,
                watchlist_targets=watchlist_count,
            ),
            latest_alert=latest_alert,
            latest_evaluation=latest_evaluation,
            latest_investigation=latest_investigation,
            watchlist_target=watchlist_target,
            safety_notice=(
                "Demo Mode is read-only at startup. It does not seed records, "
                "change alert statuses or create automatic security verdicts."
            ),
        )

    @staticmethod
    def _count(
        connection: sqlite3.Connection,
        table: str,
        where: str,
        parameters: tuple[str, str],
    ) -> int:
        return int(
            connection.execute(
                f"SELECT COUNT(*) FROM {table} WHERE {where}",
                parameters,
            ).fetchone()[0]
        )

    @staticmethod
    def _latest_alert(
        connection: sqlite3.Connection,
    ) -> DemoAlertSummary | None:
        row = connection.execute(
            """
            SELECT *
            FROM alerts
            WHERE mint_address = ? AND network = ?
            ORDER BY last_seen_at DESC
            LIMIT 1
            """,
            (DEMO_MINT, DEMO_NETWORK),
        ).fetchone()
        if row is None:
            return None
        return DemoAlertSummary(
            alert_id=row["id"],
            rule_id=row["rule_id"],
            rule_version=row["rule_version"],
            severity=row["severity"],
            title=row["title"],
            description=row["description"],
            current_status=row["current_status"],
            evidence_completeness=row["evidence_completeness"],
            observed_facts=json.loads(row["observed_facts_json"]),
            first_seen_at=row["first_seen_at"],
            last_seen_at=row["last_seen_at"],
            latest_evaluation_id=row["latest_evaluation_id"],
        )

    @staticmethod
    def _latest_evaluation(
        connection: sqlite3.Connection,
    ) -> DemoEvaluationSummary | None:
        row = connection.execute(
            """
            SELECT *
            FROM detection_evaluations
            WHERE mint_address = ? AND network = ?
            ORDER BY observed_at DESC
            LIMIT 1
            """,
            (DEMO_MINT, DEMO_NETWORK),
        ).fetchone()
        if row is None:
            return None
        return DemoEvaluationSummary(
            evaluation_id=row["id"],
            overall_status=row["overall_status"],
            alert_count=row["alert_count"],
            insufficient_rule_count=row["insufficient_rule_count"],
            observed_at=row["observed_at"],
        )

    @staticmethod
    def _latest_investigation(
        connection: sqlite3.Connection,
    ) -> DemoInvestigationSummary | None:
        row = connection.execute(
            """
            SELECT *
            FROM investigations
            WHERE mint_address = ? AND network = ?
            ORDER BY created_at DESC
            LIMIT 1
            """,
            (DEMO_MINT, DEMO_NETWORK),
        ).fetchone()
        if row is None:
            return None
        report = json.loads(row["report_json"])
        return DemoInvestigationSummary(
            investigation_id=row["id"],
            source_type=row["source_type"],
            source_id=row["source_id"],
            provider=row["provider"],
            model=row["model"],
            confidence_level=report["confidence_assessment"]["level"],
            investigation_summary=report["investigation_summary"],
            created_at=row["created_at"],
        )

    @staticmethod
    def _watchlist_target(
        connection: sqlite3.Connection,
    ) -> DemoWatchlistTargetSummary | None:
        row = connection.execute(
            """
            SELECT
                w.id AS watchlist_id,
                w.name AS watchlist_name,
                t.id AS target_id,
                t.active,
                (
                    SELECT MAX(s.scanned_at)
                    FROM watch_target_snapshots s
                    WHERE s.target_id = t.id
                ) AS latest_scan_at
            FROM watchlist_targets t
            JOIN watchlists w ON w.id = t.watchlist_id
            WHERE t.address = ?
              AND t.network = ?
              AND t.deleted_at IS NULL
              AND w.deleted_at IS NULL
            ORDER BY t.created_at DESC
            LIMIT 1
            """,
            (DEMO_MINT, DEMO_NETWORK),
        ).fetchone()
        if row is None:
            return None
        return DemoWatchlistTargetSummary(
            watchlist_id=row["watchlist_id"],
            watchlist_name=row["watchlist_name"],
            target_id=row["target_id"],
            active=bool(row["active"]),
            latest_scan_at=row["latest_scan_at"],
        )


class DemoStorageError(Exception):
    """Safe demo-summary storage failure."""

    status_code = 500
    code = "demo_storage_error"
