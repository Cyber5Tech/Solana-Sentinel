import type { AssociatedAlertSummary } from "./watchlists-types";
import type {
  HistoricalSolanaNetwork,
  SupportedSolanaNetwork,
} from "../solana-networks";

export type SolanaNetwork = HistoricalSolanaNetwork;
export type DueDiligenceRequestNetwork = SupportedSolanaNetwork;
export type ConfidenceLevel = "low" | "medium" | "high";
export type CollectionStatus = "complete" | "partial" | "unavailable";
export type DueDiligenceSourceStatus =
  | "available"
  | "partial"
  | "unavailable"
  | "not_evaluated";

export interface DueDiligenceEvidenceItem {
  evidence_id: string;
  category:
    | "token_identity"
    | "coingecko_token"
    | "coingecko_liquidity"
    | "coingecko_trading"
    | "coingecko_pool"
    | "solana_mint"
    | "holder_coverage"
    | "holder_owner"
    | "watchtower_rule"
    | "watchtower_alert"
    | "persistent_alert"
    | "third_party_intelligence";
  source: string;
  retrieved_at: string;
  network: SolanaNetwork;
  rpc_host: string | null;
  slot: number | null;
  pool_context: Record<string, unknown> | null;
  data: Record<string, unknown>;
}

export interface DueDiligenceSource {
  source:
    | "coingecko_onchain"
    | "solana_rpc"
    | "holder_analysis"
    | "watchtower_detection"
    | "persistent_alerts"
    | "third_party_intelligence";
  status: DueDiligenceSourceStatus;
  observed_at: string | null;
  network: SolanaNetwork | null;
  warnings: string[];
}

export interface DueDiligenceCollection {
  status: CollectionStatus;
  is_comprehensive: false;
  market_freshness_seconds: number | null;
  sources: DueDiligenceSource[];
  warnings: string[];
}

export interface DueDiligenceClaim {
  claim: string;
  evidence_ids: string[];
}

export interface DueDiligenceEvidenceGap {
  description: string;
  evidence_ids: string[];
}

export interface DueDiligenceRecommendedStep {
  action: string;
  rationale: string;
  evidence_ids: string[];
}

export interface DueDiligenceConfidence {
  level: ConfidenceLevel;
  rationale: string;
  evidence_ids: string[];
}

export interface TokenDueDiligenceReport {
  due_diligence_id: string;
  report_version: "1.0";
  mint_address: string;
  network: SolanaNetwork;
  provider: string;
  model: string;
  status: "completed";
  created_at: string;
  identity: {
    mint_address: string;
    network: SolanaNetwork;
    name: string | null;
    symbol: string | null;
    decimals: number | null;
    coingecko_coin_id: string | null;
    token_program: "spl-token" | "token-2022" | null;
  };
  evaluation_id: string;
  correlated_alerts: AssociatedAlertSummary[];
  collection: DueDiligenceCollection;
  evidence_items: DueDiligenceEvidenceItem[];
  investigation_summary: string;
  summary_evidence_ids: string[];
  market_overview: DueDiligenceClaim[];
  liquidity_and_trading: DueDiligenceClaim[];
  onchain_observations: DueDiligenceClaim[];
  holder_concentration: DueDiligenceClaim[];
  watchtower_findings: DueDiligenceClaim[];
  third_party_observations: DueDiligenceClaim[];
  cross_source_analysis: DueDiligenceClaim[];
  risk_considerations: DueDiligenceClaim[];
  evidence_gaps: DueDiligenceEvidenceGap[];
  recommended_follow_up: DueDiligenceRecommendedStep[];
  confidence_assessment: DueDiligenceConfidence;
  referenced_evidence_ids: string[];
  limitations: string[];
  verdict: "no_automatic_verdict";
}

export interface DueDiligenceSummary {
  due_diligence_id: string;
  mint_address: string;
  network: SolanaNetwork;
  provider: string;
  model: string;
  created_at: string;
  collection_status: CollectionStatus;
  confidence_level: ConfidenceLevel;
  investigation_summary: string;
}

export interface DueDiligenceListResponse {
  items: DueDiligenceSummary[];
  total: number;
  limit: number;
  offset: number;
}
