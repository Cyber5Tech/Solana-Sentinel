import type { SupportedSolanaNetwork } from "../solana-networks";

export type AuthorityStatus = "present" | "revoked" | "unknown";

export interface AuthorityState {
  status: AuthorityStatus;
  address: string | null;
}

export interface MintExtensionInfo {
  type_id: number;
  name: string;
  data_length: number;
  decoded: boolean;
  details: Record<string, string | number | boolean | null>;
}

export interface InspectedAccount {
  address: string;
  owner_program_id: string;
  token_program: "spl-token" | "token-2022";
  lamports: number;
  space: number;
  executable: boolean;
  slot: number;
}

export interface MintInspectionSource {
  name: "Solana JSON-RPC";
  method: "getAccountInfo";
  commitment: "confirmed";
  network: SupportedSolanaNetwork;
  rpc_host: string;
}

export interface MintInspectionResponse {
  account: InspectedAccount;
  mint_authority: AuthorityState;
  freeze_authority: AuthorityState;
  decimals: number | null;
  is_initialized: boolean | null;
  supply_raw: string | null;
  supply_ui: string | null;
  is_native_mint: boolean;
  supply_semantics: "native-mint-zero-supply" | "standard-mint-supply";
  supply_note: string;
  extensions: MintExtensionInfo[];
  source: MintInspectionSource;
  inspected_at: string;
  risk_analysis: "not_provided";
  risk_note: string;
}
