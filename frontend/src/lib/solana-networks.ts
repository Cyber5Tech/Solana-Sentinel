import {
  getSolanaNetworkLabel,
  getSolanaNetworkRole,
} from "./solana-network-core.mjs";

export type SupportedSolanaNetwork = "mainnet-beta";

export type HistoricalSolanaNetwork =
  | "devnet"
  | "mainnet-beta"
  | "testnet"
  | "custom";

export function solanaNetworkLabel(network: string) {
  return getSolanaNetworkLabel(network);
}

export function solanaNetworkRole(network: string) {
  return getSolanaNetworkRole(network);
}
