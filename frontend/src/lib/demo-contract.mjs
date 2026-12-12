const BASE58_MINT = /^[1-9A-HJ-NP-Za-km-z]{32,44}$/;

export function createProviderActionLock() {
  let activeAction = null;

  return {
    tryAcquire(action) {
      if (activeAction !== null) return false;
      activeAction = action;
      return true;
    },
    release(action) {
      if (activeAction === action) activeAction = null;
    },
    clear() {
      activeAction = null;
    },
    get activeAction() {
      return activeAction;
    },
  };
}

export function buildDemoActionPayload(mintAddress) {
  const normalized = typeof mintAddress === "string" ? mintAddress.trim() : "";
  if (!BASE58_MINT.test(normalized)) {
    throw new Error("The configured demo mint is invalid.");
  }
  return { mintAddress: normalized };
}

export function describeApiFailure({
  status,
  detail,
  retryAfter,
  fallback,
}) {
  const message =
    typeof detail === "string" && detail.trim()
      ? detail.trim()
      : fallback || "The request failed.";
  if (status !== 429) return message;

  const providerLimited =
    /coingecko|solana rpc|ai provider|deepseek|provider rate limit/i.test(
      message,
    );
  const scope = providerLimited
    ? "The upstream data or AI provider"
    : "The public demo";
  const retry = retryAfter
    ? ` Retry after approximately ${retryAfter} second${
        retryAfter === "1" ? "" : "s"
      }.`
    : " Wait briefly before retrying.";
  return `${scope} rate limit was reached.${retry} ${
    providerLimited
      ? "The external provider did not accept another request."
      : "This protects shared demo capacity and provider quotas."
  }`;
}
