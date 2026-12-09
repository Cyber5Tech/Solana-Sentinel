export type SolanaNetwork = "devnet" | "mainnet-beta" | "testnet" | "custom";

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

export interface GoPlusCapabilities {
  enabled: boolean;
  credentials_configured: boolean;
  authentication_mode:
    | "access_token"
    | "app_credentials"
    | "unconfigured";
  host: string;
  timeout_seconds: number;
  max_attempts: number;
  supported_subject_types: Array<"mint" | "wallet">;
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
  external_threat_intelligence: boolean;
}

export interface SystemCapabilitiesResponse {
  application: ApplicationCapabilities;
  rpc: RpcCapabilities;
  ai: AICapabilities;
  coingecko: CoinGeckoCapabilities;
  goplus: GoPlusCapabilities;
  database: DatabaseCapabilities;
  capabilities: ServiceCapabilities;
}
