import type { HistoricalSolanaNetwork } from "../solana-networks";

export type RuleStatus =
  | "alert"
  | "clear"
  | "insufficient_data"
  | "not_evaluated"
  | "stale";

export interface RuleResult {
  rule_id: string;
  version: string;
  title: string;
  status: RuleStatus;
  summary: string;
  evidence_completeness: "complete" | "partial" | "unavailable";
}

export interface DetectionAlert {
  alert_id: string;
  rule_id: string;
  rule_version: string;
  severity: "critical" | "high" | "medium" | "low" | "info";
  title: string;
  description: string;
  observed_facts: Record<string, unknown>;
  contextual_indicators: string[];
  unverified_hypotheses: string[];
  evidence_source: string;
  evidence_completeness: "complete" | "partial" | "unavailable";
  mint_address: string;
  network: HistoricalSolanaNetwork;
  observed_at: string;
  verdict: "no_automatic_verdict";
}

export interface DetectionEvidenceSnapshot {
  mint_available: boolean;
  holder_analysis_available: boolean;
  market_data_available: boolean;
  holder_coverage: "partial" | "unavailable";
  market_network_matches: boolean;
  data_warnings: string[];
}

export interface DetectionResponse {
  mint_address: string;
  network: HistoricalSolanaNetwork;
  rpc_host: string;
  observed_at: string;
  overall_status: "alerts_present" | "no_alerts" | "insufficient_data";
  alerts: DetectionAlert[];
  rule_results: RuleResult[];
  evidence: DetectionEvidenceSnapshot;
  deduplicated_alert_count: number;
  verdict: "no_automatic_verdict";
}
