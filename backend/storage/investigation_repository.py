import json
import sqlite3
from typing import Any

from pydantic import ValidationError

from api.schemas.investigations import (
    InvestigationListResponse,
    InvestigationReport,
    InvestigationSummary,
)

from .database import SQLiteDatabase
from .errors import InvestigationPersistenceError


class InvestigationRepository:
    """Immutable persistence for validated Sentinel reports."""

    def __init__(self, database: SQLiteDatabase) -> None:
        self.database = database
        self.database.initialize()

    def record(
        self,
        report: InvestigationReport,
        evidence_packet_json: str,
    ) -> InvestigationReport:
        report_json = json.dumps(
            report.model_dump(mode="json"),
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=True,
        )
        alert_id = (
            report.source_id
            if report.source_type == "alert"
            else None
        )
        evaluation_id = (
            report.source_id
            if report.source_type == "evaluation"
            else None
        )

        try:
            with self.database.transaction() as connection:
                connection.execute(
                    """
                    INSERT INTO investigations (
                        id, source_type, source_id, alert_id,
                        evaluation_id, mint_address, network, provider,
                        model, status, evidence_packet_json, report_json,
                        created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        report.investigation_id,
                        report.source_type,
                        report.source_id,
                        alert_id,
                        evaluation_id,
                        report.mint_address,
                        report.network,
                        report.provider,
                        report.model,
                        report.status,
                        evidence_packet_json,
                        report_json,
                        report.created_at.isoformat().replace("+00:00", "Z"),
                    ),
                )
        except sqlite3.Error as error:
            raise InvestigationPersistenceError(
                "The validated investigation report could not be stored."
            ) from error
        return report

    def get(self, investigation_id: str) -> InvestigationReport | None:
        try:
            with self.database.connect() as connection:
                row = connection.execute(
                    """
                    SELECT report_json FROM investigations
                    WHERE id = ?
                    """,
                    (investigation_id,),
                ).fetchone()
        except sqlite3.Error as error:
            raise InvestigationPersistenceError(
                "Investigation history could not be read."
            ) from error

        if row is None:
            return None
        try:
            return InvestigationReport.model_validate_json(row["report_json"])
        except (ValidationError, ValueError) as error:
            raise InvestigationPersistenceError(
                "A stored investigation report is invalid."
            ) from error

    def list(
        self,
        *,
        source_type: str | None = None,
        source_id: str | None = None,
        mint_address: str | None = None,
        network: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> InvestigationListResponse:
        clauses: list[str] = []
        parameters: list[Any] = []
        if source_type is not None:
            clauses.append("source_type = ?")
            parameters.append(source_type)
        if source_id is not None:
            clauses.append("source_id = ?")
            parameters.append(source_id)
        if mint_address is not None:
            clauses.append("mint_address = ?")
            parameters.append(mint_address)
        if network is not None:
            clauses.append("network = ?")
            parameters.append(network)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""

        try:
            with self.database.connect() as connection:
                total = connection.execute(
                    f"SELECT COUNT(*) FROM investigations {where}",
                    parameters,
                ).fetchone()[0]
                rows = connection.execute(
                    f"""
                    SELECT * FROM investigations {where}
                    ORDER BY created_at DESC
                    LIMIT ? OFFSET ?
                    """,
                    [*parameters, limit, offset],
                ).fetchall()
        except sqlite3.Error as error:
            raise InvestigationPersistenceError(
                "Investigation history could not be read."
            ) from error

        try:
            return InvestigationListResponse(
                items=[_summary(row) for row in rows],
                total=int(total),
                limit=limit,
                offset=offset,
            )
        except (ValidationError, ValueError, KeyError, TypeError) as error:
            raise InvestigationPersistenceError(
                "Stored investigation history is invalid."
            ) from error


def _summary(row: sqlite3.Row) -> InvestigationSummary:
    report = json.loads(row["report_json"])
    return InvestigationSummary(
        investigation_id=row["id"],
        source_type=row["source_type"],
        source_id=row["source_id"],
        mint_address=row["mint_address"],
        network=row["network"],
        provider=row["provider"],
        model=row["model"],
        status=row["status"],
        created_at=row["created_at"],
        investigation_summary=report["investigation_summary"],
        confidence_level=report["confidence_assessment"]["level"],
    )
