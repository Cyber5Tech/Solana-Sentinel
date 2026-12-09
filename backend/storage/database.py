import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

SCHEMA_VERSION = 7

MIGRATION_1 = """
CREATE TABLE detection_evaluations (
    id TEXT PRIMARY KEY,
    mint_address TEXT NOT NULL,
    network TEXT NOT NULL,
    rpc_host TEXT NOT NULL,
    observed_at TEXT NOT NULL,
    overall_status TEXT NOT NULL,
    verdict TEXT NOT NULL,
    response_json TEXT NOT NULL,
    alert_count INTEGER NOT NULL,
    insufficient_rule_count INTEGER NOT NULL,
    created_at TEXT NOT NULL
);

CREATE INDEX idx_detection_evaluations_observed
ON detection_evaluations(observed_at DESC);

CREATE INDEX idx_detection_evaluations_mint
ON detection_evaluations(mint_address, observed_at DESC);

CREATE TABLE alerts (
    id TEXT PRIMARY KEY,
    evidence_fingerprint TEXT NOT NULL,
    rule_id TEXT NOT NULL,
    rule_version TEXT NOT NULL,
    mint_address TEXT NOT NULL,
    network TEXT NOT NULL,
    severity TEXT NOT NULL,
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    evidence_source TEXT NOT NULL,
    evidence_completeness TEXT NOT NULL,
    observed_facts_json TEXT NOT NULL,
    contextual_indicators_json TEXT NOT NULL,
    unverified_hypotheses_json TEXT NOT NULL,
    current_status TEXT NOT NULL CHECK (
        current_status IN ('NEW', 'ACKNOWLEDGED', 'INVESTIGATING', 'RESOLVED')
    ),
    first_seen_at TEXT NOT NULL,
    last_seen_at TEXT NOT NULL,
    latest_evaluation_id TEXT NOT NULL,
    evidence_updated_at TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (latest_evaluation_id)
        REFERENCES detection_evaluations(id),
    UNIQUE (rule_id, rule_version, mint_address, network)
);

CREATE INDEX idx_alerts_last_seen ON alerts(last_seen_at DESC);
CREATE INDEX idx_alerts_status ON alerts(current_status, last_seen_at DESC);
CREATE INDEX idx_alerts_network ON alerts(network, last_seen_at DESC);
CREATE INDEX idx_alerts_rule ON alerts(rule_id, last_seen_at DESC);

CREATE TABLE alert_observations (
    id TEXT PRIMARY KEY,
    alert_id TEXT NOT NULL,
    evaluation_id TEXT NOT NULL,
    evidence_fingerprint TEXT NOT NULL,
    observed_at TEXT NOT NULL,
    observed_facts_json TEXT NOT NULL,
    contextual_indicators_json TEXT NOT NULL,
    unverified_hypotheses_json TEXT NOT NULL,
    evidence_source TEXT NOT NULL,
    evidence_completeness TEXT NOT NULL,
    FOREIGN KEY (alert_id) REFERENCES alerts(id),
    FOREIGN KEY (evaluation_id) REFERENCES detection_evaluations(id),
    UNIQUE (alert_id, evaluation_id)
);

CREATE INDEX idx_alert_observations_alert
ON alert_observations(alert_id, observed_at DESC);

CREATE TABLE alert_status_history (
    id TEXT PRIMARY KEY,
    alert_id TEXT NOT NULL,
    from_status TEXT,
    to_status TEXT NOT NULL CHECK (
        to_status IN ('NEW', 'ACKNOWLEDGED', 'INVESTIGATING', 'RESOLVED')
    ),
    changed_at TEXT NOT NULL,
    note TEXT,
    FOREIGN KEY (alert_id) REFERENCES alerts(id)
);

CREATE INDEX idx_alert_status_history_alert
ON alert_status_history(alert_id, changed_at ASC);
"""

MIGRATIONS = {
    1: MIGRATION_1,
}

MIGRATION_2 = """
CREATE TABLE investigations (
    id TEXT PRIMARY KEY,
    source_type TEXT NOT NULL CHECK (
        source_type IN ('alert', 'evaluation')
    ),
    source_id TEXT NOT NULL,
    alert_id TEXT,
    evaluation_id TEXT,
    mint_address TEXT NOT NULL,
    network TEXT NOT NULL,
    provider TEXT NOT NULL,
    model TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('completed')),
    evidence_packet_json TEXT NOT NULL,
    report_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (alert_id) REFERENCES alerts(id),
    FOREIGN KEY (evaluation_id) REFERENCES detection_evaluations(id),
    CHECK (
        (
            source_type = 'alert'
            AND alert_id IS NOT NULL
            AND evaluation_id IS NULL
            AND source_id = alert_id
        )
        OR (
            source_type = 'evaluation'
            AND evaluation_id IS NOT NULL
            AND alert_id IS NULL
            AND source_id = evaluation_id
        )
    )
);

CREATE INDEX idx_investigations_source
ON investigations(source_type, source_id, created_at DESC);

CREATE INDEX idx_investigations_mint
ON investigations(mint_address, created_at DESC);

CREATE INDEX idx_investigations_network
ON investigations(network, created_at DESC);
"""

MIGRATIONS[2] = MIGRATION_2

MIGRATION_3 = """
CREATE TABLE watchlists (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    description TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    deleted_at TEXT
);

CREATE UNIQUE INDEX idx_watchlists_active_name
ON watchlists(name COLLATE NOCASE)
WHERE deleted_at IS NULL;

CREATE TABLE watchlist_targets (
    id TEXT PRIMARY KEY,
    watchlist_id TEXT NOT NULL,
    address TEXT NOT NULL,
    target_type TEXT NOT NULL CHECK (
        target_type IN ('wallet', 'mint', 'program')
    ),
    network TEXT NOT NULL CHECK (
        network IN ('devnet', 'mainnet-beta', 'testnet', 'custom')
    ),
    label TEXT,
    description TEXT,
    active INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0, 1)),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    deleted_at TEXT,
    FOREIGN KEY (watchlist_id) REFERENCES watchlists(id)
);

CREATE UNIQUE INDEX idx_watchlist_targets_active_unique
ON watchlist_targets(watchlist_id, address, target_type, network)
WHERE deleted_at IS NULL;

CREATE INDEX idx_watchlist_targets_watchlist
ON watchlist_targets(watchlist_id, deleted_at, target_type, network);

CREATE TABLE watch_target_snapshots (
    id TEXT PRIMARY KEY,
    target_id TEXT NOT NULL,
    scanned_at TEXT NOT NULL,
    observed_state_json TEXT NOT NULL,
    snapshot_hash TEXT NOT NULL,
    evidence_provenance_json TEXT NOT NULL,
    scan_status TEXT NOT NULL CHECK (
        scan_status IN ('complete', 'partial', 'failed')
    ),
    evidence_completeness TEXT NOT NULL CHECK (
        evidence_completeness IN ('complete', 'partial', 'unavailable')
    ),
    warnings_json TEXT NOT NULL,
    FOREIGN KEY (target_id) REFERENCES watchlist_targets(id)
);

CREATE INDEX idx_watch_target_snapshots_target
ON watch_target_snapshots(target_id, scanned_at DESC);

CREATE TABLE watch_events (
    id TEXT PRIMARY KEY,
    target_id TEXT NOT NULL,
    snapshot_id TEXT NOT NULL,
    event_type TEXT NOT NULL CHECK (
        event_type IN ('initial_observation', 'state_changed')
    ),
    previous_state_json TEXT NOT NULL,
    current_state_json TEXT NOT NULL,
    observed_at TEXT NOT NULL,
    evidence_provenance_json TEXT NOT NULL,
    FOREIGN KEY (target_id) REFERENCES watchlist_targets(id),
    FOREIGN KEY (snapshot_id) REFERENCES watch_target_snapshots(id)
);

CREATE INDEX idx_watch_events_target
ON watch_events(target_id, observed_at DESC);
"""

MIGRATIONS[3] = MIGRATION_3

MIGRATION_4 = """
ALTER TABLE watch_target_snapshots
ADD COLUMN detection_evaluation_id TEXT
REFERENCES detection_evaluations(id);

UPDATE watch_target_snapshots
SET detection_evaluation_id = json_extract(
    evidence_provenance_json,
    '$.detection_evaluation_id'
)
WHERE json_valid(evidence_provenance_json)
  AND json_extract(
      evidence_provenance_json,
      '$.detection_evaluation_id'
  ) IS NOT NULL;

CREATE INDEX idx_watch_target_snapshots_evaluation
ON watch_target_snapshots(detection_evaluation_id)
WHERE detection_evaluation_id IS NOT NULL;

CREATE INDEX idx_alert_observations_evaluation
ON alert_observations(evaluation_id, alert_id);
"""

MIGRATIONS[4] = MIGRATION_4

MIGRATION_5 = """
CREATE TABLE watchlist_monitor_config (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    enabled INTEGER NOT NULL CHECK (enabled IN (0, 1)),
    poll_interval_seconds INTEGER NOT NULL,
    updated_at TEXT NOT NULL
);
"""

MIGRATIONS[5] = MIGRATION_5

MIGRATION_6 = """
CREATE TABLE intelligence_lookups (
    id TEXT PRIMARY KEY,
    subject_type TEXT NOT NULL CHECK (
        subject_type IN ('mint', 'wallet')
    ),
    subject_address TEXT NOT NULL,
    network TEXT NOT NULL CHECK (network = 'mainnet-beta'),
    status TEXT NOT NULL CHECK (
        status IN ('complete', 'partial', 'unavailable')
    ),
    requested_at TEXT NOT NULL,
    completed_at TEXT NOT NULL,
    error_code TEXT,
    error_status_code INTEGER,
    created_at TEXT NOT NULL
);

CREATE INDEX idx_intelligence_lookups_subject
ON intelligence_lookups(
    subject_type, subject_address, network, requested_at DESC
);

CREATE INDEX idx_intelligence_lookups_created
ON intelligence_lookups(requested_at DESC);

CREATE INDEX idx_intelligence_lookups_status
ON intelligence_lookups(status, requested_at DESC);

CREATE TABLE intelligence_provider_observations (
    lookup_id TEXT PRIMARY KEY,
    provider_id TEXT NOT NULL,
    provider_name TEXT NOT NULL,
    provider_status TEXT NOT NULL CHECK (
        provider_status IN ('complete', 'partial', 'unavailable')
    ),
    retrieved_at TEXT,
    provider_observed_at TEXT,
    freshness TEXT CHECK (
        freshness IN ('fresh', 'stale', 'unknown')
    ),
    response_hash TEXT,
    provider_code TEXT,
    provider_message TEXT,
    findings_count INTEGER NOT NULL DEFAULT 0,
    response_json TEXT,
    FOREIGN KEY (lookup_id)
        REFERENCES intelligence_lookups(id)
);

CREATE INDEX idx_intelligence_observations_provider
ON intelligence_provider_observations(
    provider_id, retrieved_at DESC
);

CREATE INDEX idx_intelligence_observations_hash
ON intelligence_provider_observations(response_hash)
WHERE response_hash IS NOT NULL;
"""

MIGRATIONS[6] = MIGRATION_6

MIGRATION_7 = """
CREATE TABLE token_due_diligence_reports (
    id TEXT PRIMARY KEY,
    mint_address TEXT NOT NULL,
    network TEXT NOT NULL CHECK (
        network IN ('devnet', 'mainnet-beta', 'testnet', 'custom')
    ),
    provider TEXT NOT NULL,
    model TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status = 'completed'),
    collection_status TEXT NOT NULL CHECK (
        collection_status IN ('complete', 'partial', 'unavailable')
    ),
    evidence_packet_json TEXT NOT NULL,
    report_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE INDEX idx_token_due_diligence_mint
ON token_due_diligence_reports(
    mint_address, network, created_at DESC
);

CREATE INDEX idx_token_due_diligence_created
ON token_due_diligence_reports(created_at DESC);
"""

MIGRATIONS[7] = MIGRATION_7


class SQLiteDatabase:
    """Own schema initialization and short-lived SQLite connections."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)

    def initialize(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)

        with self.connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    version INTEGER PRIMARY KEY,
                    applied_at TEXT NOT NULL
                )
                """
            )
            applied = {
                row["version"]
                for row in connection.execute(
                    "SELECT version FROM schema_migrations"
                )
            }
            for version, migration in MIGRATIONS.items():
                if version in applied:
                    continue
                connection.executescript(migration)
                connection.execute(
                    """
                    INSERT INTO schema_migrations (version, applied_at)
                    VALUES (?, datetime('now'))
                    """,
                    (version,),
                )
                connection.commit()

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(
            self.path,
            timeout=5.0,
            isolation_level=None,
        )
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA journal_mode = WAL")
        connection.execute("PRAGMA busy_timeout = 5000")
        try:
            yield connection
        finally:
            connection.close()

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        with self.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            try:
                yield connection
            except Exception:
                connection.rollback()
                raise
            else:
                connection.commit()
