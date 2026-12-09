export interface TokenIdentity {
  address: string;
  name: string;
  symbol: string;
  decimals: number;
  image_url: string | null;
  coingecko_coin_id: string | null;
}

export interface TokenMarketData {
  price_usd: string | null;
  fdv_usd: string | null;
  market_cap_usd: string | null;
  total_supply: string | null;
  normalized_total_supply: string | null;
}

export interface TokenLiquidity {
  total_reserve_usd: string | null;
}

export interface TradingVolumeBaseline {
  source: "CoinGecko Onchain pool OHLCV";
  methodology: "median_completed_daily_volume";
  pool_address: string;
  window_days: number;
  requested_days: number;
  observation_count: number;
  baseline_volume_24h_usd: string | null;
  latest_observation_at: string | null;
  fetched_at: string;
}

export interface TokenTradingActivity {
  volume_24h_usd: string | null;
  last_trade_at: string | null;
  volume_baseline: TradingVolumeBaseline | null;
}

export interface PoolTransactionCounts {
  buys: number | null;
  sells: number | null;
  buyers: number | null;
  sellers: number | null;
  unique_traders: number | null;
}

export interface TopPoolSummary {
  address: string;
  name: string | null;
  dex_id: string | null;
  requested_token_side: "base" | "quote" | null;
  base_token_id: string | null;
  quote_token_id: string | null;
  base_token_price_usd: string | null;
  quote_token_price_usd: string | null;
  base_token_balance: string | null;
  quote_token_balance: string | null;
  base_token_liquidity_usd: string | null;
  quote_token_liquidity_usd: string | null;
  reserve_in_usd: string | null;
  volume_24h_usd: string | null;
  price_change_24h_percentage: string | null;
  transactions_24h: PoolTransactionCounts | null;
  created_at: string | null;
  last_trade_at: string | null;
}

export interface UnavailableField {
  field: string;
  reason: string;
}

export interface TokenScanSource {
  name: "CoinGecko Onchain DEX API";
  network: "solana";
  endpoint: string;
}

export interface TokenScanResponse {
  mint_address: string;
  token: TokenIdentity;
  market: TokenMarketData;
  liquidity: TokenLiquidity;
  trading_activity: TokenTradingActivity;
  top_pools: TopPoolSummary[];
  unavailable_fields: UnavailableField[];
  availability_note: string;
  source: TokenScanSource;
  fetched_at: string;
  risk_analysis: "not_provided";
  risk_note: string;
}

export interface ApiErrorResponse {
  detail?: string;
  error?: string;
}
