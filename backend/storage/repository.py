import hashlib
import json
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from api.schemas.alerts import (
    AlertDetailResponse,
    AlertObservation,
    AlertRecord,
    AlertStatus,
    AlertStatusChange,
    DetectionEvaluationListResponse,
    DetectionEvaluationRecord,
    DetectionEvaluationSummary,
    EvaluationAlertCorrelation,
)
from api.schemas.detection import DetectionAlert, DetectionResponse

from .database import SQLiteDatabase
from .correlations import linked_alerts_by_evaluation
from .errors import InvalidAlertTransitionError

ALLOWED_TRANSITIONS: dict[AlertStatus, set[AlertStatus]] = {
    "NEW": {"ACKNOWLEDGED", "INVESTIGATING", "RESOLVED"},
    "ACKNOWLEDGED": {"INVESTIGATING", "RESOLVED"},
    "INVESTIGATING": {"ACKNOWLEDGED", "RESOLVED"},
    "RESOLVED": {"ACKNOWLEDGED", "INVESTIGATING"},
}


class AlertRepository:
    """Persist evaluations and expose evidence-backed alert lifecycle data."""

    def __init__(self, database_path: str | Path) -> None:
        self.database = SQLiteDatabase(database_path)
        self.database.initialize()

    def record_evaluation(self, response: DetectionResponse) -> str:
        evaluation_id = uuid.uuid4().hex
        observed_at = _iso(response.observed_at)
        created_at = _iso(datetime.now(timezone.utc))
        insufficient_count = sum(
            result.status in {"insufficient_data", "not_evaluated", "stale"}
            for result in response.rule_results
        )
        response_json = json.dumps(
            response.model_dump(mode="json"),
            separators=(",", ":"),
            ensure_ascii=True,
        )

        with self.database.transaction() as connection:
            connection.execute(
                """
                INSERT INTO detection_evaluations (
                    id, mint_address, network, rpc_host, observed_at,
                    overall_status, verdict, response_json, alert_count,
                    insufficient_rule_count, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    evaluation_id,
                    response.mint_address,
                    response.network,
                    response.rpc_host,
                    observed_at,
                    response.overall_status,
                    response.verdict,
                    response_json,
                    len(response.alerts),
                    insufficient_count,
                    created_at,
                ),
            )

            for alert in response.alerts:
                self._upsert_alert(
                    connection,
                    alert,
                    evaluation_id,
                    observed_at,
                    created_at,
                )

        return evaluation_id

    def _upsert_alert(
        self,
        connection: sqlite3.Connection,
        alert: DetectionAlert,
        evaluation_id: str,
        observed_at: str,
        created_at: str,
    ) -> None:
        alert_id = _finding_key(alert)
        existing = connection.execute(
            "SELECT * FROM alerts WHERE id = ?",
            (alert_id,),
        ).fetchone()
        observed_facts_json = _json(alert.observed_facts)
        contextual_json = _json(alert.contextual_indicators)
        hypotheses_json = _json(alert.unverified_hypotheses)

        if existing is None:
            connection.execute(
                """
                INSERT INTO alerts (
                    id, evidence_fingerprint, rule_id, rule_version,
                    mint_address, network, severity, title, description,
                    evidence_source, evidence_completeness,
                    observed_facts_json, contextual_indicators_json,
                    unverified_hypotheses_json, current_status,
                    first_seen_at, last_seen_at, latest_evaluation_id,
                    evidence_updated_at, created_at, updated_at
                ) VALUES (
                    ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'NEW',
                    ?, ?, ?, ?, ?, ?
                )
                """,
                (
                    alert_id,
                    alert.alert_id,
                    alert.rule_id,
                    alert.rule_version,
                    alert.mint_address,
                    alert.network,
                    alert.severity,
                    alert.title,
                    alert.description,
                    alert.evidence_source,
                    alert.evidence_completeness,
                    observed_facts_json,
                    contextual_json,
                    hypotheses_json,
                    observed_at,
                    observed_at,
                    evaluation_id,
                    observed_at,
                    created_at,
                    created_at,
                ),
            )
            connection.execute(
                """
                INSERT INTO alert_status_history (
                    id, alert_id, from_status, to_status, changed_at, note
                ) VALUES (?, ?, NULL, 'NEW', ?, ?)
                """,
                (
                    uuid.uuid4().hex,
                    alert_id,
                    created_at,
                    f"Alert created by evaluation {evaluation_id}.",
                ),
            )
        else:
            evidence_changed = (
                existing["evidence_fingerprint"] != alert.alert_id
            )
            updated_at = created_at if evidence_changed else existing["updated_at"]
            evidence_updated_at = (
                observed_at
                if evidence_changed
                else existing["evidence_updated_at"]
            )
            connection.execute(
                """
                UPDATE alerts SET
                    evidence_fingerprint = ?,
                    severity = ?,
                    title = ?,
                    description = ?,
                    evidence_source = ?,
                    evidence_completeness = ?,
                    observed_facts_json = ?,
                    contextual_indicators_json = ?,
                    unverified_hypotheses_json = ?,
                    last_seen_at = ?,
                    latest_evaluation_id = ?,
                    evidence_updated_at = ?,
                    updated_at = ?
                WHERE id = ?
                """,
                (
                    alert.alert_id,
                    alert.severity,
                    alert.title,
                    alert.description,
                    alert.evidence_source,
                    alert.evidence_completeness,
                    observed_facts_json,
                    contextual_json,
                    hypotheses_json,
                    observed_at,
                    evaluation_id,
                    evidence_updated_at,
                    updated_at,
                    alert_id,
                ),
            )

        connection.execute(
            """
            INSERT INTO alert_observations (
                id, alert_id, evaluation_id, evidence_fingerprint,
                observed_at, observed_facts_json,
                contextual_indicators_json, unverified_hypotheses_json,
                evidence_source, evidence_completeness
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                uuid.uuid4().hex,
                alert_id,
                evaluation_id,
                alert.alert_id,
                observed_at,
                observed_facts_json,
                contextual_json,
                hypotheses_json,
                alert.evidence_source,
                alert.evidence_completeness,
            ),
        )

    def list_alerts(
        self,
        *,
        status: AlertStatus | None = None,
        network: str | None = None,
        rule_id: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[AlertRecord], int]:
        clauses: list[str] = []
        parameters: list[Any] = []
        if status is not None:
            clauses.append("current_status = ?")
            parameters.append(status)
        if network is not None:
            clauses.append("network = ?")
            parameters.append(network)
        if rule_id is not None:
            clauses.append("rule_id = ?")
            parameters.append(rule_id)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""

        with self.database.connect() as connection:
            total = connection.execute(
                f"SELECT COUNT(*) FROM alerts {where}",
                parameters,
            ).fetchone()[0]
            rows = connection.execute(
                f"""
                SELECT * FROM alerts {where}
                ORDER BY
                    CASE current_status
                        WHEN 'NEW' THEN 0
                        WHEN 'ACKNOWLEDGED' THEN 1
                        WHEN 'INVESTIGATING' THEN 2
                        ELSE 3
                    END,
                    last_seen_at DESC
                LIMIT ? OFFSET ?
                """,
                [*parameters, limit, offset],
            ).fetchall()
        return [_alert_record(row) for row in rows], int(total)

    def get_alert(self, alert_id: str) -> AlertRecord | None:
        with self.database.connect() as connection:
            row = connection.execute(
                "SELECT * FROM alerts WHERE id = ?",
                (alert_id,),
            ).fetchone()
        return _alert_record(row) if row is not None else None

    def get_alert_detail(self, alert_id: str) -> AlertDetailResponse | None:
        with self.database.connect() as connection:
            alert_row = connection.execute(
                "SELECT * FROM alerts WHERE id = ?",
                (alert_id,),
            ).fetchone()
            if alert_row is None:
                return None
            observation_rows = connection.execute(
                """
                SELECT * FROM alert_observations
                WHERE alert_id = ?
                ORDER BY observed_at DESC
                LIMIT 100
                """,
                (alert_id,),
            ).fetchall()
            history_rows = connection.execute(
                """
                SELECT * FROM alert_status_history
                WHERE alert_id = ?
                ORDER BY changed_at ASC
                """,
                (alert_id,),
            ).fetchall()

        return AlertDetailResponse(
            alert=_alert_record(alert_row),
            observations=[
                _alert_observation(row) for row in observation_rows
            ],
            status_history=[
                _status_change(row) for row in history_rows
            ],
        )

    def update_alert_status(
        self,
        alert_id: str,
        requested_status: AlertStatus,
        note: str | None = None,
    ) -> AlertRecord | None:
        with self.database.transaction() as connection:
            row = connection.execute(
                "SELECT current_status FROM alerts WHERE id = ?",
                (alert_id,),
            ).fetchone()
            if row is None:
                return None

            current_status = row["current_status"]
            if requested_status not in ALLOWED_TRANSITIONS[current_status]:
                raise InvalidAlertTransitionError(
                    current_status,
                    requested_status,
                )

            changed_at = _iso(datetime.now(timezone.utc))
            connection.execute(
                """
                UPDATE alerts
                SET current_status = ?, updated_at = ?
                WHERE id = ?
                """,
                (requested_status, changed_at, alert_id),
            )
            connection.execute(
                """
                INSERT INTO alert_status_history (
                    id, alert_id, from_status, to_status, changed_at, note
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    uuid.uuid4().hex,
                    alert_id,
                    current_status,
                    requested_status,
                    changed_at,
                    note.strip() if note and note.strip() else None,
                ),
            )

        return self.get_alert(alert_id)

    def list_evaluations(
        self,
        *,
        mint_address: str | None = None,
        network: str | None = None,
        overall_status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> DetectionEvaluationListResponse:
        clauses: list[str] = []
        parameters: list[Any] = []
        if mint_address is not None:
            clauses.append("mint_address = ?")
            parameters.append(mint_address)
        if network is not None:
            clauses.append("network = ?")
            parameters.append(network)
        if overall_status is not None:
            clauses.append("overall_status = ?")
            parameters.append(overall_status)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""

        with self.database.connect() as connection:
            total = connection.execute(
                f"SELECT COUNT(*) FROM detection_evaluations {where}",
                parameters,
            ).fetchone()[0]
            rows = connection.execute(
                f"""
                SELECT * FROM detection_evaluations {where}
                ORDER BY observed_at DESC
                LIMIT ? OFFSET ?
                """,
                [*parameters, limit, offset],
            ).fetchall()

        return DetectionEvaluationListResponse(
            items=[_evaluation_summary(row) for row in rows],
            total=int(total),
            limit=limit,
            offset=offset,
        )

    def get_evaluation(
        self,
        evaluation_id: str,
    ) -> DetectionEvaluationRecord | None:
        with self.database.connect() as connection:
            row = connection.execute(
                """
                SELECT response_json
                FROM detection_evaluations
                WHERE id = ?
                """,
                (evaluation_id,),
            ).fetchone()
        if row is None:
            return None

        payload = json.loads(row["response_json"])
        return DetectionEvaluationRecord(
            evaluation_id=evaluation_id,
            **payload,
        )

    def get_evaluation_alerts(
        self,
        evaluation_id: str,
    ) -> EvaluationAlertCorrelation | None:
        """Return only alerts explicitly observed by this evaluation."""

        with self.database.connect() as connection:
            exists = connection.execute(
                "SELECT id FROM detection_evaluations WHERE id = ?",
                (evaluation_id,),
            ).fetchone()
            if exists is None:
                return None
            alerts = linked_alerts_by_evaluation(
                connection,
                [evaluation_id],
            ).get(evaluation_id, [])
        return EvaluationAlertCorrelation(
            evaluation_id=evaluation_id,
            alert_count=len(alerts),
            items=alerts,
        )


def _finding_key(alert: DetectionAlert) -> str:
    identity = {
        "rule_id": alert.rule_id,
        "rule_version": alert.rule_version,
        "mint_address": alert.mint_address,
        "network": alert.network,
    }
    return hashlib.sha256(_json(identity).encode()).hexdigest()[:32]


def _alert_record(row: sqlite3.Row) -> AlertRecord:
    return AlertRecord(
        id=row["id"],
        evidence_fingerprint=row["evidence_fingerprint"],
        rule_id=row["rule_id"],
        rule_version=row["rule_version"],
        severity=row["severity"],
        title=row["title"],
        description=row["description"],
        observed_facts=json.loads(row["observed_facts_json"]),
        contextual_indicators=json.loads(row["contextual_indicators_json"]),
        unverified_hypotheses=json.loads(row["unverified_hypotheses_json"]),
        evidence_source=row["evidence_source"],
        evidence_completeness=row["evidence_completeness"],
        mint_address=row["mint_address"],
        network=row["network"],
        first_seen_at=row["first_seen_at"],
        last_seen_at=row["last_seen_at"],
        current_status=row["current_status"],
        latest_evaluation_id=row["latest_evaluation_id"],
        evidence_updated_at=row["evidence_updated_at"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def _alert_observation(row: sqlite3.Row) -> AlertObservation:
    return AlertObservation(
        id=row["id"],
        evaluation_id=row["evaluation_id"],
        evidence_fingerprint=row["evidence_fingerprint"],
        observed_at=row["observed_at"],
        observed_facts=json.loads(row["observed_facts_json"]),
        contextual_indicators=json.loads(
            row["contextual_indicators_json"]
        ),
        unverified_hypotheses=json.loads(
            row["unverified_hypotheses_json"]
        ),
        evidence_source=row["evidence_source"],
        evidence_completeness=row["evidence_completeness"],
    )


def _status_change(row: sqlite3.Row) -> AlertStatusChange:
    return AlertStatusChange(
        id=row["id"],
        from_status=row["from_status"],
        to_status=row["to_status"],
        changed_at=row["changed_at"],
        note=row["note"],
    )


def _evaluation_summary(row: sqlite3.Row) -> DetectionEvaluationSummary:
    payload = json.loads(row["response_json"])
    return DetectionEvaluationSummary(
        evaluation_id=row["id"],
        mint_address=row["mint_address"],
        network=row["network"],
        rpc_host=row["rpc_host"],
        observed_at=row["observed_at"],
        overall_status=row["overall_status"],
        alert_count=row["alert_count"],
        insufficient_rule_count=row["insufficient_rule_count"],
        rule_results=payload["rule_results"],
        evidence=payload["evidence"],
    )


def _json(value: Any) -> str:
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    )


def _iso(value: datetime) -> str:
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
