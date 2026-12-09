import json
import sqlite3
from typing import Any

from pydantic import ValidationError

from api.schemas.due_diligence import (
    DueDiligenceListResponse,
    DueDiligenceSummary,
    TokenDueDiligenceReport,
)
from sentinel.errors import InvestigationStorageError

from .database import SQLiteDatabase


class DueDiligenceRepository:
    """Persist immutable, validated token due-diligence reports."""

    def __init__(self, database: SQLiteDatabase) -> None:
        self.database = database
        self.database.initialize()

    def record(
        self,
        report: TokenDueDiligenceReport,
        evidence_packet_json: str,
    ) -> TokenDueDiligenceReport:
        report_json = json.dumps(
            report.model_dump(mode="json"),
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=True,
        )
        try:
            with self.database.transaction() as connection:
                connection.execute(
                    """
                    INSERT INTO token_due_diligence_reports (
                        id, mint_address, network, provider, model, status,
                        collection_status, evidence_packet_json, report_json,
                        created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        report.due_diligence_id,
                        report.mint_address,
                        report.network,
                        report.provider,
                        report.model,
                        report.status,
                        report.collection.status,
                        evidence_packet_json,
                        report_json,
                        report.created_at.isoformat().replace("+00:00", "Z"),
                    ),
                )
        except sqlite3.Error as error:
            raise InvestigationStorageError(
                "The validated due-diligence report could not be stored."
            ) from error
        return report

    def get(self, report_id: str) -> TokenDueDiligenceReport | None:
        try:
            with self.database.connect() as connection:
                row = connection.execute(
                    """
                    SELECT report_json
                    FROM token_due_diligence_reports
                    WHERE id = ?
                    """,
                    (report_id,),
                ).fetchone()
        except sqlite3.Error as error:
            raise InvestigationStorageError(
                "Due-diligence history could not be read."
            ) from error

        if row is None:
            return None
        try:
            return TokenDueDiligenceReport.model_validate_json(
                row["report_json"]
            )
        except (ValidationError, ValueError) as error:
            raise InvestigationStorageError(
                "A stored due-diligence report is invalid."
            ) from error

    def list(
        self,
        *,
        mint_address: str | None = None,
        network: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> DueDiligenceListResponse:
        clauses: list[str] = []
        parameters: list[Any] = []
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
                    f"""
                    SELECT COUNT(*)
                    FROM token_due_diligence_reports
                    {where}
                    """,
                    parameters,
                ).fetchone()[0]
                rows = connection.execute(
                    f"""
                    SELECT *
                    FROM token_due_diligence_reports
                    {where}
                    ORDER BY created_at DESC
                    LIMIT ? OFFSET ?
                    """,
                    [*parameters, limit, offset],
                ).fetchall()
        except sqlite3.Error as error:
            raise InvestigationStorageError(
                "Due-diligence history could not be read."
            ) from error

        try:
            return DueDiligenceListResponse(
                items=[_summary(row) for row in rows],
                total=int(total),
                limit=limit,
                offset=offset,
            )
        except (ValidationError, ValueError, KeyError, TypeError) as error:
            raise InvestigationStorageError(
                "Stored due-diligence history is invalid."
            ) from error


def _summary(row: sqlite3.Row) -> DueDiligenceSummary:
    report = json.loads(row["report_json"])
    return DueDiligenceSummary(
        due_diligence_id=row["id"],
        mint_address=row["mint_address"],
        network=row["network"],
        provider=row["provider"],
        model=row["model"],
        created_at=row["created_at"],
        collection_status=report["collection"]["status"],
        confidence_level=report["confidence_assessment"]["level"],
        investigation_summary=report["investigation_summary"],
    )
