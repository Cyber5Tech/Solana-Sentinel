import type { SupportedSolanaNetwork } from "../solana-networks";

export type OwnerClassification =
  | "unknown"
  | "burn_address"
  | "liquidity_pool"
  | "program_owned";

export interface LargestTokenAccount {
  address: string;
  owner_address: string | null;
  owner_resolved: boolean;
  balance_raw: string;
  balance_ui: string | null;
  percentage_of_verified_supply: string | null;
  classification: OwnerClassification;
  classification_evidence: string | null;
}

export interface AggregatedOwner {
  owner_address: string | null;
  owner_resolved: boolean;
  token_account_count: number;
  token_account_addresses: string[];
  balance_raw: string;
  balance_ui: string | null;
  percentage_of_verified_supply: string | null;
  classification: OwnerClassification;
  classification_evidence: string | null;
}

export interface HolderCoverage {
  mode: "partial_largest_token_accounts";
  is_comprehensive: false;
  source_limit: 20;
  token_accounts_returned: number;
  token_accounts_resolved: number;
  token_accounts_unresolved: number;
  unique_owners_resolved: number;
  coverage_note: string;
  comprehensive_requirements: string;
}

export interface HolderAnalysisSource {
  name: "Solana JSON-RPC";
  methods: string[];
  commitment: "confirmed";
  network: SupportedSolanaNetwork;
  rpc_host: string;
}

export interface HolderSourceSlots {
  mint_account: number;
  largest_accounts: number;
  owner_resolution: number | null;
}

export interface HolderAnalysisResponse {
  mint_address: string;
  token_program: "spl-token" | "token-2022";
  supply_raw: string | null;
  supply_ui: string | null;
  supply_decimals: number | null;
  supply_status: "available" | "zero" | "native-mint" | "unavailable";
  supply_note: string;
  largest_accounts: LargestTokenAccount[];
  owners: AggregatedOwner[];
  coverage: HolderCoverage;
  warnings: string[];
  source: HolderAnalysisSource;
  source_slots: HolderSourceSlots;
  slot: number;
  observed_at: string;
  risk_analysis: "not_provided";
  risk_note: string;
}
