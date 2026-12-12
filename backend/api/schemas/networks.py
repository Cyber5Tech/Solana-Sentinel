from typing import Literal

SupportedSolanaNetwork = Literal["mainnet-beta"]
HistoricalSolanaNetwork = Literal[
    "mainnet-beta",
    "devnet",
    "testnet",
    "custom",
]

SUPPORTED_SOLANA_NETWORK: SupportedSolanaNetwork = "mainnet-beta"
HISTORICAL_SOLANA_NETWORKS: tuple[HistoricalSolanaNetwork, ...] = (
    "mainnet-beta",
    "devnet",
    "testnet",
    "custom",
)
