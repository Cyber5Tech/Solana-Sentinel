import type {
  DetectionEvidenceSnapshot,
  DetectionResponse,
  RuleResult,
} from "./detection-types";
import type { HistoricalSolanaNetwork } from "../solana-networks";

export type AlertStatus =
  | "NEW"
  | "ACKNOWLEDGED"
  | "INVESTIGATING"
  | "RESOLVED";

export type AlertSeverity = "critical" | "high" | "medium" | "low" | "info";
export type SolanaNetwork = HistoricalSolanaNetwork;
export type EvidenceCompleteness = "complete" | "partial" | "unavailable";

export interface AlertRecord {
  id: string;
  evidence_fingerprint: string;
  rule_id: string;
  rule_version: string;
  severity: AlertSeverity;
  title: string;
  description: string;
  observed_facts: Record<string, unknown>;
  contextual_indicators: string[];
  unverified_hypotheses: string[];
  evidence_source: string;
  evidence_completeness: EvidenceCompleteness;
  mint_address: string;
  network: SolanaNetwork;
  first_seen_at: string;
  last_seen_at: string;
  current_status: AlertStatus;
  latest_evaluation_id: string;
  evidence_updated_at: string;
  created_at: string;
  updated_at: string;
}

export interface AlertObservation {
  id: string;
  evaluation_id: string;
  evidence_fingerprint: string;
  observed_at: string;
  observed_facts: Record<string, unknown>;
  contextual_indicators: string[];
  unverified_hypotheses: string[];
  evidence_source: string;
  evidence_completeness: EvidenceCompleteness;
}

export interface AlertStatusChange {
  id: string;
  from_status: AlertStatus | null;
  to_status: AlertStatus;
  changed_at: string;
  note: string | null;
}

export interface AlertDetailResponse {
  alert: AlertRecord;
  observations: AlertObservation[];
  status_history: AlertStatusChange[];
}

export interface AlertListResponse {
  items: AlertRecord[];
  total: number;
  limit: number;
  offset: number;
}

export interface EvaluationAlertCorrelation {
  evaluation_id: string;
  alert_count: number;
  items: Array<{
    alert_id: string;
    rule_id: string;
    rule_version: string;
    severity: AlertSeverity;
    current_status: AlertStatus;
    first_seen_at: string;
    last_seen_at: string;
  }>;
}

export interface DetectionEvaluationSummary {
  evaluation_id: string;
  mint_address: string;
  network: SolanaNetwork;
  rpc_host: string;
  observed_at: string;
  overall_status: "alerts_present" | "no_alerts" | "insufficient_data";
  alert_count: number;
  insufficient_rule_count: number;
  rule_results: RuleResult[];
  evidence: DetectionEvidenceSnapshot;
}

export interface DetectionEvaluationListResponse {
  items: DetectionEvaluationSummary[];
  total: number;
  limit: number;
  offset: number;
}

export interface DetectionEvaluationRecord extends DetectionResponse {
  evaluation_id: string;
}

export interface AlertFilters {
  status?: AlertStatus;
  network?: SolanaNetwork;
  rule_id?: string;
  limit?: number;
  offset?: number;
}
