import type { HolderAnalysisResponse } from "./holder-analysis-types";
import type { ApiErrorResponse } from "./watchtower-types";
import { getProtectedBackendHeaders } from "./backend-auth";

const HOLDER_PATH = "/api/v1/watchtower/holders";
const DEFAULT_HOLDER_TIMEOUT_MS = 110_000;

function getHolderTimeoutMs(): number {
  const configured = Number(process.env.HOLDER_ANALYSIS_PROXY_TIMEOUT_MS);
  return Number.isFinite(configured) && configured > 0
    ? Math.max(configured, DEFAULT_HOLDER_TIMEOUT_MS)
    : DEFAULT_HOLDER_TIMEOUT_MS;
}

export class BackendHolderAnalysisError extends Error {
  constructor(
    readonly code: "configuration" | "network" | "timeout" | "upstream",
    message: string,
    readonly status?: number,
    readonly retryAfter?: string | null,
  ) {
    super(message);
    this.name = "BackendHolderAnalysisError";
  }
}

function getHolderUrl(): URL {
  const backendApiUrl = process.env.BACKEND_API_URL?.trim();

  if (!backendApiUrl) {
    throw new BackendHolderAnalysisError(
      "configuration",
      "Backend API URL is not configured.",
    );
  }

  try {
    const parsed = new URL(backendApiUrl);

    if (parsed.protocol !== "http:" && parsed.protocol !== "https:") {
      throw new Error("Unsupported protocol.");
    }

    return new URL(HOLDER_PATH, `${parsed.origin}/`);
  } catch {
    throw new BackendHolderAnalysisError(
      "configuration",
      "Backend API URL is invalid.",
    );
  }
}

function isHolderResponse(value: unknown): value is HolderAnalysisResponse {
  if (typeof value !== "object" || value === null) {
    return false;
  }

  const payload = value as Record<string, unknown>;
  const coverage = payload.coverage as Record<string, unknown> | undefined;

  return (
    typeof payload.mint_address === "string" &&
    Array.isArray(payload.largest_accounts) &&
    Array.isArray(payload.owners) &&
    typeof coverage === "object" &&
    coverage !== null &&
    coverage.is_comprehensive === false &&
    payload.risk_analysis === "not_provided"
  );
}

export async function analyzeBackendHolders(
  mintAddress: string,
  requestSignal?: AbortSignal,
): Promise<HolderAnalysisResponse> {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), getHolderTimeoutMs());
  const abortRequest = () => controller.abort();
  requestSignal?.addEventListener("abort", abortRequest, { once: true });

  try {
    const headers = await getProtectedBackendHeaders({
      Accept: "application/json",
      "Content-Type": "application/json",
    });
    const response = await fetch(getHolderUrl(), {
      method: "POST",
      headers,
      body: JSON.stringify({ mint_address: mintAddress }),
      cache: "no-store",
      signal: controller.signal,
    });
    const payload = (await response.json()) as unknown;

    if (!response.ok) {
      const errorPayload = payload as ApiErrorResponse;
      throw new BackendHolderAnalysisError(
        "upstream",
        errorPayload.error ??
          errorPayload.detail ??
          "Holder analysis failed.",
        response.status,
        response.headers.get("retry-after"),
      );
    }

    if (!isHolderResponse(payload)) {
      throw new BackendHolderAnalysisError(
        "upstream",
        "Backend returned an invalid holder analysis response.",
        response.status,
      );
    }

    return payload;
  } catch (error) {
    if (error instanceof BackendHolderAnalysisError) {
      throw error;
    }
    if (controller.signal.aborted) {
      throw new BackendHolderAnalysisError(
        "timeout",
        "Holder analysis timed out. Try again.",
      );
    }
    throw new BackendHolderAnalysisError(
      "network",
      "Could not reach the Solana Sentinel backend.",
    );
  } finally {
    clearTimeout(timeout);
    requestSignal?.removeEventListener("abort", abortRequest);
  }
}
