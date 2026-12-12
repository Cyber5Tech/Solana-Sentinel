import type { HistoricalSolanaNetwork } from "../solana-networks";

export type InvestigationSourceType = "alert" | "evaluation";
export type ConfidenceLevel = "low" | "medium" | "high";
export type SolanaNetwork = HistoricalSolanaNetwork;

export interface EvidenceClaim {
  claim: string;
  evidence_ids: string[];
}

export interface EvidenceGap {
  description: string;
  evidence_ids: string[];
}

export interface RecommendedStep {
  action: string;
  rationale: string;
  evidence_ids: string[];
}

export interface ConfidenceAssessment {
  level: ConfidenceLevel;
  rationale: string;
  evidence_ids: string[];
}

export interface InvestigationReport {
  investigation_id: string;
  source_type: InvestigationSourceType;
  source_id: string;
  mint_address: string;
  network: SolanaNetwork;
  provider: string;
  model: string;
  status: "completed";
  created_at: string;
  investigation_summary: string;
  summary_evidence_ids: string[];
  verified_observations: EvidenceClaim[];
  analysis: EvidenceClaim[];
  evidence_gaps: EvidenceGap[];
  recommended_steps: RecommendedStep[];
  confidence_assessment: ConfidenceAssessment;
  referenced_evidence_ids: string[];
  limitations: string[];
}

export interface InvestigationSummary {
  investigation_id: string;
  source_type: InvestigationSourceType;
  source_id: string;
  mint_address: string;
  network: SolanaNetwork;
  provider: string;
  model: string;
  status: "completed";
  created_at: string;
  investigation_summary: string;
  confidence_level: ConfidenceLevel;
}

export interface InvestigationListResponse {
  items: InvestigationSummary[];
  total: number;
  limit: number;
  offset: number;
}
