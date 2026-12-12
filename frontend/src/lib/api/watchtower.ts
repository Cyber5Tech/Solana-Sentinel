import type {
  ApiErrorResponse,
  TokenScanResponse,
} from "./watchtower-types";
import { getProtectedBackendHeaders } from "./backend-auth";

const SCAN_PATH = "/api/v1/watchtower/scan";
// Backend token scans may make two sequential CoinGecko calls. The backend
// caps each call at 30 seconds, so the proxy needs 60 seconds plus overhead.
const MAX_BACKEND_COINGECKO_TIMEOUT_SECONDS = 30;
const MAX_SEQUENTIAL_COINGECKO_CALLS = 2;
const SCAN_TIMEOUT_OVERHEAD_MS = 5_000;
const SCAN_TIMEOUT_MS =
  MAX_BACKEND_COINGECKO_TIMEOUT_SECONDS *
    MAX_SEQUENTIAL_COINGECKO_CALLS *
    1_000 +
  SCAN_TIMEOUT_OVERHEAD_MS;

export type BackendWatchtowerErrorCode =
  | "configuration"
  | "network"
  | "timeout"
  | "upstream";

export class BackendWatchtowerError extends Error {
  constructor(
    readonly code: BackendWatchtowerErrorCode,
    message: string,
    readonly status?: number,
    readonly retryAfter?: string | null,
  ) {
    super(message);
    this.name = "BackendWatchtowerError";
  }
}

function getScanUrl(): URL {
  const backendApiUrl = process.env.BACKEND_API_URL?.trim();

  if (!backendApiUrl) {
    throw new BackendWatchtowerError(
      "configuration",
      "Backend API URL is not configured.",
    );
  }

  try {
    const parsed = new URL(backendApiUrl);

    if (parsed.protocol !== "http:" && parsed.protocol !== "https:") {
      throw new Error("Unsupported protocol.");
    }

    return new URL(SCAN_PATH, `${parsed.origin}/`);
  } catch {
    throw new BackendWatchtowerError(
      "configuration",
      "Backend API URL is invalid.",
    );
  }
}

function isTokenScanResponse(value: unknown): value is TokenScanResponse {
  if (typeof value !== "object" || value === null) {
    return false;
  }

  const payload = value as Record<string, unknown>;
  const token = payload.token as Record<string, unknown> | undefined;

  return (
    typeof payload.mint_address === "string" &&
    typeof token === "object" &&
    token !== null &&
    typeof token.address === "string" &&
    typeof token.name === "string" &&
    typeof token.symbol === "string" &&
    Array.isArray(payload.top_pools) &&
    payload.risk_analysis === "not_provided"
  );
}

export async function scanBackendToken(
  mintAddress: string,
  requestSignal?: AbortSignal,
): Promise<TokenScanResponse> {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), SCAN_TIMEOUT_MS);
  const abortRequest = () => controller.abort();
  requestSignal?.addEventListener("abort", abortRequest, { once: true });

  try {
    const headers = await getProtectedBackendHeaders({
      Accept: "application/json",
      "Content-Type": "application/json",
    });
    const response = await fetch(getScanUrl(), {
      method: "POST",
      headers,
      body: JSON.stringify({ mint_address: mintAddress }),
      cache: "no-store",
      signal: controller.signal,
    });

    let payload: unknown;

    try {
      payload = await response.json();
    } catch {
      throw new BackendWatchtowerError(
        "upstream",
        "Backend returned malformed JSON.",
        response.status,
      );
    }

    if (!response.ok) {
      const errorPayload = payload as ApiErrorResponse;
      throw new BackendWatchtowerError(
        "upstream",
        errorPayload.error ?? errorPayload.detail ?? "Token scan failed.",
        response.status,
        response.headers.get("retry-after"),
      );
    }

    if (!isTokenScanResponse(payload)) {
      throw new BackendWatchtowerError(
        "upstream",
        "Backend returned an invalid token scan response.",
        response.status,
      );
    }

    return payload;
  } catch (error) {
    if (error instanceof BackendWatchtowerError) {
      throw error;
    }

    if (controller.signal.aborted) {
      throw new BackendWatchtowerError(
        "timeout",
        "Token scan timed out. Try again.",
      );
    }

    throw new BackendWatchtowerError(
      "network",
      "Could not reach the Solana Sentinel backend.",
    );
  } finally {
    clearTimeout(timeout);
    requestSignal?.removeEventListener("abort", abortRequest);
  }
}
