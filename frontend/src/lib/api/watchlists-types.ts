import type {
  HistoricalSolanaNetwork,
  SupportedSolanaNetwork,
} from "../solana-networks";

export type WatchTargetType = "wallet" | "mint" | "program";
export type WatchlistNetwork = HistoricalSolanaNetwork;
export type WatchScanStatus = "complete" | "partial" | "failed";
export type WatchEvidenceCompleteness =
  | "complete"
  | "partial"
  | "unavailable";

export interface WatchlistSummary {
  id: string;
  name: string;
  description: string | null;
  created_at: string;
  updated_at: string;
  target_count: number;
  active_target_count: number;
  last_scan_at: string | null;
}

export interface WatchlistTarget {
  id: string;
  watchlist_id: string;
  address: string;
  target_type: WatchTargetType;
  network: WatchlistNetwork;
  label: string | null;
  description: string | null;
  active: boolean;
  created_at: string;
  updated_at: string;
  latest_scan_at: string | null;
  latest_scan_status: WatchScanStatus | null;
  latest_evidence_completeness: WatchEvidenceCompleteness | null;
  last_successful_scan_at: string | null;
  last_failure_at: string | null;
  last_failure_code: string | null;
  next_scheduled_scan_at: string | null;
  monitoring_state:
    | "active"
    | "paused"
    | "never_scanned"
    | "stale"
    | "scan_in_progress"
    | "network_mismatch"
    | "monitoring_disabled";
}

export interface WatchlistDetail extends WatchlistSummary {
  targets: WatchlistTarget[];
}

export interface WatchlistListResponse {
  items: WatchlistSummary[];
  total: number;
}

export interface AssociatedAlertSummary {
  alert_id: string;
  rule_id: string;
  rule_version: string;
  severity: "critical" | "high" | "medium" | "low" | "info";
  current_status: "NEW" | "ACKNOWLEDGED" | "INVESTIGATING" | "RESOLVED";
  first_seen_at: string;
  last_seen_at: string;
}

export interface WatchTargetSnapshot {
  id: string;
  target_id: string;
  network: WatchlistNetwork | null;
  detection_evaluation_id: string | null;
  scanned_at: string;
  observed_state: Record<string, unknown>;
  snapshot_hash: string;
  evidence_provenance: Record<string, unknown>;
  scan_status: WatchScanStatus;
  evidence_completeness: WatchEvidenceCompleteness;
  warnings: string[];
  associated_alerts: AssociatedAlertSummary[];
}

export interface WatchEvent {
  id: string;
  target_id: string;
  snapshot_id: string;
  event_type: "initial_observation" | "state_changed";
  previous_state: Record<string, unknown>;
  current_state: Record<string, unknown>;
  observed_at: string;
  evidence_provenance: Record<string, unknown>;
}

export interface WatchTargetScanResponse {
  target: WatchlistTarget;
  snapshot: WatchTargetSnapshot;
  events: WatchEvent[];
}

export interface WatchTargetSnapshotListResponse {
  items: WatchTargetSnapshot[];
  total: number;
  limit: number;
  offset: number;
}

export interface WatchEventListResponse {
  items: WatchEvent[];
  total: number;
  limit: number;
  offset: number;
}

export interface WatchlistCreateInput {
  name: string;
  description?: string;
}

export interface WatchlistUpdateInput {
  name?: string;
  description?: string | null;
}

export interface WatchlistTargetCreateInput {
  address: string;
  target_type: WatchTargetType;
  network: SupportedSolanaNetwork;
  label?: string;
  description?: string;
}

export interface WatchlistTargetUpdateInput {
  label?: string | null;
  description?: string | null;
  active?: boolean;
}

export interface WatchlistTargetFilters {
  target_type?: WatchTargetType;
  network?: WatchlistNetwork;
  active?: boolean;
}

export interface WatchlistMonitorConfig {
  enabled: boolean;
  poll_interval_seconds: number;
  min_poll_interval_seconds: number;
  max_poll_interval_seconds: number;
  updated_at: string;
}

export interface WatchlistMonitorHealth {
  scheduler_started: boolean;
  cycle_running: boolean;
  active_scan_count: number;
  active_target_count: number;
  due_target_count: number;
  last_cycle_started_at: string | null;
  last_cycle_completed_at: string | null;
  last_error: string | null;
  next_run_at: string | null;
}

export interface WatchlistMonitorResponse {
  config: WatchlistMonitorConfig;
  health: WatchlistMonitorHealth;
}

export interface WatchlistMonitorUpdateInput {
  enabled?: boolean;
  poll_interval_seconds?: number;
}
