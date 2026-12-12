export interface DemoSummaryResponse {
  generated_at: string;
  token: {
    mint_address: string;
    network: "mainnet-beta";
    label: string;
  };
  counts: {
    alerts: number;
    evaluations: number;
    investigations: number;
    watchlist_targets: number;
  };
  latest_alert: {
    alert_id: string;
    rule_id: string;
    rule_version: string;
    severity: "critical" | "high" | "medium" | "low" | "info";
    title: string;
    description: string;
    current_status: "NEW" | "ACKNOWLEDGED" | "INVESTIGATING" | "RESOLVED";
    evidence_completeness: "complete" | "partial" | "unavailable";
    observed_facts: Record<string, unknown>;
    first_seen_at: string;
    last_seen_at: string;
    latest_evaluation_id: string;
  } | null;
  latest_evaluation: {
    evaluation_id: string;
    overall_status: "alerts_present" | "no_alerts" | "insufficient_data";
    alert_count: number;
    insufficient_rule_count: number;
    observed_at: string;
  } | null;
  latest_investigation: {
    investigation_id: string;
    source_type: "alert" | "evaluation";
    source_id: string;
    provider: string;
    model: string;
    confidence_level: "low" | "medium" | "high";
    investigation_summary: string;
    created_at: string;
  } | null;
  watchlist_target: {
    watchlist_id: string;
    watchlist_name: string;
    target_id: string;
    active: boolean;
    latest_scan_at: string | null;
  } | null;
  safety_notice: string;
}
