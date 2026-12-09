export type IntelligenceSubjectType = "mint" | "wallet";
export type IntelligenceLookupStatus =
  | "complete"
  | "partial"
  | "unavailable";
export type IntelligenceSeverity =
  | "critical"
  | "high"
  | "medium"
  | "low"
  | "info";

export interface IntelligenceSubject {
  subject_type: IntelligenceSubjectType;
  address: string;
  network: "mainnet-beta";
}

export interface IntelligenceProviderAttribution {
  provider_id: string;
  provider_name: string;
  attribution_url: string;
  documentation_url: string;
}

export interface IntelligenceFinding {
  category: string;
  code: string;
  label: string;
  description: string;
  severity: IntelligenceSeverity | null;
  value: unknown;
  claim_type: "third_party_claim";
  confidence: "provider_asserted";
  source_pointer: string;
  observed_at: string | null;
}

export interface IntelligenceCoverage {
  checked_fields: string[];
  unavailable_fields: string[];
  limitations: string[];
}

export interface ProviderIntelligenceResult {
  provider: IntelligenceProviderAttribution;
  status: IntelligenceLookupStatus;
  retrieved_at: string;
  provider_observed_at: string | null;
  freshness: "fresh" | "stale" | "unknown";
  response_hash: string;
  source_record_id: string | null;
  provider_risk_score: number | null;
  risk_score_scale: string | null;
  provider_code: string;
  provider_message: string | null;
  findings: IntelligenceFinding[];
  coverage: IntelligenceCoverage;
  warnings: string[];
}

export interface ThreatIntelligenceLookupResponse {
  lookup_id: string;
  requested_at: string;
  completed_at: string;
  subject: IntelligenceSubject;
  status: IntelligenceLookupStatus;
  providers: ProviderIntelligenceResult[];
  verdict: "no_automatic_verdict";
}

export interface IntelligenceHistorySummary {
  lookup_id: string;
  subject_type: IntelligenceSubjectType;
  subject_address: string;
  network: "mainnet-beta";
  provider_id: string;
  provider_name: string;
  status: IntelligenceLookupStatus;
  requested_at: string;
  completed_at: string;
  findings_count: number;
  provider_code: string | null;
  provider_message: string | null;
  error_code: string | null;
}

export interface IntelligenceHistoryListResponse {
  items: IntelligenceHistorySummary[];
  total: number;
  limit: number;
  offset: number;
}

export interface IntelligenceLookupDetailResponse {
  summary: IntelligenceHistorySummary;
  result: ThreatIntelligenceLookupResponse | null;
  error: {
    code: string;
    status_code: number;
    provider_code: string | null;
    provider_message: string | null;
  } | null;
}

export interface IntelligenceProviderStatus {
  provider_id: string;
  provider_name: string;
  enabled: boolean;
  configured: boolean;
  authentication_mode:
    | "access_token"
    | "app_credentials"
    | "unconfigured";
  live_status:
    | "operational"
    | "degraded"
    | "configured_unverified"
    | "unconfigured";
  supported_subject_types: IntelligenceSubjectType[];
  last_success_at: string | null;
  last_failure_at: string | null;
  last_provider_code: string | null;
  last_provider_message: string | null;
  known_limitations: string[];
}

export interface IntelligenceProvidersResponse {
  items: IntelligenceProviderStatus[];
}

export interface IntelligenceLookupInput {
  subject_type: IntelligenceSubjectType;
  address: string;
  network: "mainnet-beta";
}
