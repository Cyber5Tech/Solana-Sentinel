const NETWORK_DETAILS = {
  "mainnet-beta": {
    label: "Mainnet Beta",
    role: "Supported production network",
  },
  devnet: {
    label: "Devnet (historical)",
    role: "Unsupported historical network",
  },
  testnet: {
    label: "Testnet (historical)",
    role: "Unsupported historical network",
  },
  custom: {
    label: "Custom (historical)",
    role: "Unsupported historical network",
  },
};

export function getSolanaNetworkLabel(network) {
  return NETWORK_DETAILS[network]?.label ?? "Unknown network";
}

export function getSolanaNetworkRole(network) {
  return (
    NETWORK_DETAILS[network]?.role ?? "Unsupported historical network"
  );
}
