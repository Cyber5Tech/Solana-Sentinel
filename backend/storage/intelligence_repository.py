import sqlite3
from datetime import datetime, timezone
from typing import Any

from pydantic import ValidationError

from api.schemas.threat_intelligence import (
    IntelligenceErrorDetail,
    IntelligenceHistoryListResponse,
    IntelligenceHistorySummary,
    IntelligenceLookupDetailResponse,
    ThreatIntelligenceLookupRequest,
    ThreatIntelligenceLookupResponse,
)
from threat_intelligence.errors import (
    IntelligenceStorageError,
    ThreatIntelligenceError,
)

from .database import SQLiteDatabase

GOPLUS_NAME = "GoPlus Security"


class IntelligenceRepository:
    """Persist immutable normalized external-intelligence lookups."""

    def __init__(self, database: SQLiteDatabase) -> None:
        self.database = database
        self.database.initialize()

    def record_success(
        self,
        lookup_id: str,
        response: ThreatIntelligenceLookupResponse,
    ) -> None:
        if not response.providers:
            raise IntelligenceStorageError(
                "Intelligence result did not contain a provider observation."
            )
        provider = response.providers[0]
        response_json = response.model_dump_json()
        try:
            with self.database.transaction() as connection:
                self._insert_lookup(
                    connection,
                    lookup_id=lookup_id,
                    subject_type=response.subject.subject_type,
                    subject_address=response.subject.address,
                    requested_at=response.requested_at,
                    completed_at=response.completed_at,
                    status=response.status,
                    error_code=None,
                    error_status_code=None,
                )
                connection.execute(
                    """
                    INSERT INTO intelligence_provider_observations (
                        lookup_id, provider_id, provider_name,
                        provider_status, retrieved_at, provider_observed_at,
                        freshness, response_hash, provider_code,
                        provider_message, findings_count, response_json
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        lookup_id,
                        provider.provider.provider_id,
                        provider.provider.provider_name,
                        provider.status,
                        _iso(provider.retrieved_at),
                        _iso(provider.provider_observed_at),
                        provider.freshness,
                        provider.response_hash,
                        provider.provider_code,
                        provider.provider_message,
                        len(provider.findings),
                        response_json,
                    ),
                )
        except sqlite3.Error as error:
            raise IntelligenceStorageError(
                "The intelligence lookup could not be stored."
            ) from error

    def record_failure(
        self,
        lookup_id: str,
        request: ThreatIntelligenceLookupRequest,
        error: ThreatIntelligenceError,
        *,
        requested_at: datetime,
        completed_at: datetime,
    ) -> None:
        try:
            with self.database.transaction() as connection:
                self._insert_lookup(
                    connection,
                    lookup_id=lookup_id,
                    subject_type=request.subject_type,
                    subject_address=request.address,
                    requested_at=requested_at,
                    completed_at=completed_at,
                    status="unavailable",
                    error_code=error.code,
                    error_status_code=error.status_code,
                )
                connection.execute(
                    """
                    INSERT INTO intelligence_provider_observations (
                        lookup_id, provider_id, provider_name,
                        provider_status, retrieved_at, provider_observed_at,
                        freshness, response_hash, provider_code,
                        provider_message, findings_count, response_json
                    ) VALUES (?, 'goplus', ?, 'unavailable', ?, NULL,
                              'unknown', NULL, ?, ?, 0, NULL)
                    """,
                    (
                        lookup_id,
                        GOPLUS_NAME,
                        _iso(completed_at),
                        error.provider_code,
                        error.provider_message,
                    ),
                )
        except sqlite3.Error as storage_error:
            raise IntelligenceStorageError(
                "The failed intelligence lookup could not be stored."
            ) from storage_error

    def list_lookups(
        self,
        *,
        subject_type: str | None = None,
        subject_address: str | None = None,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> IntelligenceHistoryListResponse:
        clauses: list[str] = []
        parameters: list[Any] = []
        if subject_type:
            clauses.append("l.subject_type = ?")
            parameters.append(subject_type)
        if subject_address:
            clauses.append("l.subject_address = ?")
            parameters.append(subject_address)
        if status:
            clauses.append("l.status = ?")
            parameters.append(status)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""

        try:
            with self.database.connect() as connection:
                total = connection.execute(
                    f"""
                    SELECT COUNT(*)
                    FROM intelligence_lookups l
                    {where}
                    """,
                    parameters,
                ).fetchone()[0]
                rows = connection.execute(
                    f"""
                    SELECT l.*, o.*
                    FROM intelligence_lookups l
                    LEFT JOIN intelligence_provider_observations o
                        ON o.lookup_id = l.id
                    {where}
                    ORDER BY l.requested_at DESC
                    LIMIT ? OFFSET ?
                    """,
                    [*parameters, limit, offset],
                ).fetchall()
        except sqlite3.Error as error:
            raise IntelligenceStorageError(
                "Intelligence lookup history could not be read."
            ) from error

        return IntelligenceHistoryListResponse(
            items=[_summary(row) for row in rows],
            total=int(total),
            limit=limit,
            offset=offset,
        )

    def get_lookup(self, lookup_id: str) -> IntelligenceLookupDetailResponse | None:
        try:
            with self.database.connect() as connection:
                row = connection.execute(
                    """
                    SELECT l.*, o.*
                    FROM intelligence_lookups l
                    LEFT JOIN intelligence_provider_observations o
                        ON o.lookup_id = l.id
                    WHERE l.id = ?
                    """,
                    (lookup_id,),
                ).fetchone()
        except sqlite3.Error as error:
            raise IntelligenceStorageError(
                "The intelligence lookup could not be read."
            ) from error
        if row is None:
            return None

        result = None
        if row["response_json"]:
            try:
                result = ThreatIntelligenceLookupResponse.model_validate_json(
                    row["response_json"]
                )
            except (ValidationError, ValueError) as error:
                raise IntelligenceStorageError(
                    "Stored intelligence evidence is invalid."
                ) from error

        error_detail = None
        if row["error_code"]:
            error_detail = IntelligenceErrorDetail(
                code=row["error_code"],
                status_code=row["error_status_code"] or 502,
                provider_code=row["provider_code"],
                provider_message=row["provider_message"],
            )
        return IntelligenceLookupDetailResponse(
            summary=_summary(row),
            result=result,
            error=error_detail,
        )

    def latest_attempt(
        self,
        provider_id: str = "goplus",
    ) -> IntelligenceHistorySummary | None:
        try:
            with self.database.connect() as connection:
                row = connection.execute(
                    """
                    SELECT l.*, o.*
                    FROM intelligence_lookups l
                    JOIN intelligence_provider_observations o
                        ON o.lookup_id = l.id
                    WHERE o.provider_id = ?
                    ORDER BY l.requested_at DESC
                    LIMIT 1
                    """,
                    (provider_id,),
                ).fetchone()
        except sqlite3.Error as error:
            raise IntelligenceStorageError(
                "Provider availability history could not be read."
            ) from error
        return _summary(row) if row is not None else None

    def provider_health(self, provider_id: str = "goplus") -> dict[str, Any]:
        try:
            with self.database.connect() as connection:
                row = connection.execute(
                    """
                    SELECT
                        MAX(
                            CASE WHEN l.status != 'unavailable'
                                THEN l.completed_at END
                        ) AS last_success_at,
                        MAX(
                            CASE WHEN l.status = 'unavailable'
                                THEN l.completed_at END
                        ) AS last_failure_at
                    FROM intelligence_lookups l
                    JOIN intelligence_provider_observations o
                        ON o.lookup_id = l.id
                    WHERE o.provider_id = ?
                    """,
                    (provider_id,),
                ).fetchone()
        except sqlite3.Error as error:
            raise IntelligenceStorageError(
                "Provider availability history could not be read."
            ) from error
        return {
            "last_success_at": row["last_success_at"],
            "last_failure_at": row["last_failure_at"],
        }

    @staticmethod
    def _insert_lookup(
        connection: sqlite3.Connection,
        *,
        lookup_id: str,
        subject_type: str,
        subject_address: str,
        requested_at: datetime,
        completed_at: datetime,
        status: str,
        error_code: str | None,
        error_status_code: int | None,
    ) -> None:
        connection.execute(
            """
            INSERT INTO intelligence_lookups (
                id, subject_type, subject_address, network, status,
                requested_at, completed_at, error_code,
                error_status_code, created_at
            ) VALUES (?, ?, ?, 'mainnet-beta', ?, ?, ?, ?, ?, ?)
            """,
            (
                lookup_id,
                subject_type,
                subject_address,
                status,
                _iso(requested_at),
                _iso(completed_at),
                error_code,
                error_status_code,
                _iso(datetime.now(timezone.utc)),
            ),
        )


def _summary(row: sqlite3.Row) -> IntelligenceHistorySummary:
    return IntelligenceHistorySummary(
        lookup_id=row["id"],
        subject_type=row["subject_type"],
        subject_address=row["subject_address"],
        network=row["network"],
        provider_id=row["provider_id"] or "goplus",
        provider_name=row["provider_name"] or GOPLUS_NAME,
        status=row["status"],
        requested_at=row["requested_at"],
        completed_at=row["completed_at"],
        findings_count=row["findings_count"] or 0,
        provider_code=row["provider_code"],
        provider_message=row["provider_message"],
        error_code=row["error_code"],
    )


def _iso(value: datetime | None) -> str | None:
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
