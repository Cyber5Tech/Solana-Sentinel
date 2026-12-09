export type SolanaEnvironmentNetwork =
  | "devnet"
  | "mainnet-beta"
  | "testnet"
  | "custom";

const NETWORK_DETAILS: Record<
  SolanaEnvironmentNetwork,
  { label: string; role: string }
> = {
  "mainnet-beta": {
    label: "Mainnet Beta",
    role: "Primary environment",
  },
  devnet: {
    label: "Devnet",
    role: "Development/testing environment",
  },
  testnet: {
    label: "Testnet",
    role: "Protocol testing environment",
  },
  custom: {
    label: "Custom",
    role: "Custom RPC environment",
  },
};

export function solanaNetworkLabel(network: string) {
  return (
    NETWORK_DETAILS[network as SolanaEnvironmentNetwork]?.label ?? network
  );
}

export function solanaNetworkRole(network: string) {
  return (
    NETWORK_DETAILS[network as SolanaEnvironmentNetwork]?.role ??
    "Unrecognized environment"
  );
}

export function solanaNetworkOptionLabel(network: string) {
  return `${solanaNetworkLabel(network)} - ${solanaNetworkRole(network)}`;
}
