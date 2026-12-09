import sqlite3

from api.schemas.watchlists import AssociatedAlertSummary


def linked_alerts_by_evaluation(
    connection: sqlite3.Connection,
    evaluation_ids: list[str],
) -> dict[str, list[AssociatedAlertSummary]]:
    """Return alerts explicitly observed by each supplied evaluation."""

    unique_ids = list(dict.fromkeys(evaluation_ids))
    if not unique_ids:
        return {}
    placeholders = ",".join("?" for _ in unique_ids)
    rows = connection.execute(
        f"""
        SELECT DISTINCT
            ao.evaluation_id,
            a.id AS alert_id,
            a.rule_id,
            a.rule_version,
            a.severity,
            a.current_status,
            a.first_seen_at,
            a.last_seen_at
        FROM alert_observations ao
        JOIN detection_evaluations de ON de.id = ao.evaluation_id
        JOIN alerts a ON a.id = ao.alert_id
        WHERE ao.evaluation_id IN ({placeholders})
          AND a.mint_address = de.mint_address
          AND a.network = de.network
        ORDER BY a.last_seen_at DESC, a.id
        """,
        unique_ids,
    ).fetchall()

    result: dict[str, list[AssociatedAlertSummary]] = {}
    for row in rows:
        result.setdefault(row["evaluation_id"], []).append(
            AssociatedAlertSummary(
                alert_id=row["alert_id"],
                rule_id=row["rule_id"],
                rule_version=row["rule_version"],
                severity=row["severity"],
                current_status=row["current_status"],
                first_seen_at=row["first_seen_at"],
                last_seen_at=row["last_seen_at"],
            )
        )
    return result
