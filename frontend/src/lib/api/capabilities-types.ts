import type { SupportedSolanaNetwork } from "../solana-networks";

export type SolanaNetwork = SupportedSolanaNetwork;

export interface ApplicationCapabilities {
  service: string;
  version: string;
  environment: string;
}

export interface RpcCapabilities {
  network: SolanaNetwork;
  host: string;
  timeout_seconds: number;
  max_attempts: number;
  retry_base_seconds: number;
  retry_max_seconds: number;
}

export interface AICapabilities {
  provider: "deepseek";
  model: string;
  credentials_configured: boolean;
  timeout_seconds: number;
  max_output_tokens: number;
}

export interface CoinGeckoCapabilities {
  credentials_configured: boolean;
  timeout_seconds: number;
}

export interface DatabaseCapabilities {
  type: "sqlite";
  status: "available";
  schema_version: number;
}

export interface ServiceCapabilities {
  mint_inspection: boolean;
  holder_analysis: boolean;
  deterministic_detection: boolean;
  token_market_scanning: boolean;
  persistent_alerts: boolean;
  sentinel_investigation: boolean;
  token_due_diligence: boolean;
  investigation_history: boolean;
  watchlist_management: boolean;
  threat_intelligence_history: boolean;
}

export interface SystemCapabilitiesResponse {
  application: ApplicationCapabilities;
  rpc: RpcCapabilities;
  ai: AICapabilities;
  coingecko: CoinGeckoCapabilities;
  database: DatabaseCapabilities;
  capabilities: ServiceCapabilities;
}
