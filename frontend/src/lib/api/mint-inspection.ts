import type { MintInspectionResponse } from "./mint-inspection-types";
import type { ApiErrorResponse as SharedApiError } from "./watchtower-types";
import { getProtectedBackendHeaders } from "./backend-auth";

const INSPECT_PATH = "/api/v1/watchtower/inspect-mint";
const INSPECT_TIMEOUT_MS = 15_000;

export class BackendMintInspectionError extends Error {
  constructor(
    readonly code: "configuration" | "network" | "timeout" | "upstream",
    message: string,
    readonly status?: number,
    readonly retryAfter?: string | null,
  ) {
    super(message);
    this.name = "BackendMintInspectionError";
  }
}

function getInspectUrl(): URL {
  const backendApiUrl = process.env.BACKEND_API_URL?.trim();

  if (!backendApiUrl) {
    throw new BackendMintInspectionError(
      "configuration",
      "Backend API URL is not configured.",
    );
  }

  try {
    const parsed = new URL(backendApiUrl);

    if (parsed.protocol !== "http:" && parsed.protocol !== "https:") {
      throw new Error("Unsupported protocol.");
    }

    return new URL(INSPECT_PATH, `${parsed.origin}/`);
  } catch {
    throw new BackendMintInspectionError(
      "configuration",
      "Backend API URL is invalid.",
    );
  }
}

function isMintInspectionResponse(
  value: unknown,
): value is MintInspectionResponse {
  if (typeof value !== "object" || value === null) {
    return false;
  }

  const payload = value as Record<string, unknown>;
  const account = payload.account as Record<string, unknown> | undefined;

  return (
    typeof account === "object" &&
    account !== null &&
    typeof account.address === "string" &&
    (account.token_program === "spl-token" ||
      account.token_program === "token-2022") &&
    Array.isArray(payload.extensions) &&
    payload.risk_analysis === "not_provided"
  );
}

export async function inspectBackendMint(
  mintAddress: string,
  requestSignal?: AbortSignal,
): Promise<MintInspectionResponse> {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), INSPECT_TIMEOUT_MS);
  const abortRequest = () => controller.abort();
  requestSignal?.addEventListener("abort", abortRequest, { once: true });

  try {
    const headers = await getProtectedBackendHeaders({
      Accept: "application/json",
      "Content-Type": "application/json",
    });
    const response = await fetch(getInspectUrl(), {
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
      throw new BackendMintInspectionError(
        "upstream",
        "Backend returned malformed JSON.",
        response.status,
      );
    }

    if (!response.ok) {
      const errorPayload = payload as SharedApiError;
      throw new BackendMintInspectionError(
        "upstream",
        errorPayload.error ??
          errorPayload.detail ??
          "Mint inspection failed.",
        response.status,
        response.headers.get("retry-after"),
      );
    }

    if (!isMintInspectionResponse(payload)) {
      throw new BackendMintInspectionError(
        "upstream",
        "Backend returned an invalid mint inspection response.",
        response.status,
      );
    }

    return payload;
  } catch (error) {
    if (error instanceof BackendMintInspectionError) {
      throw error;
    }

    if (controller.signal.aborted) {
      throw new BackendMintInspectionError(
        "timeout",
        "Mint inspection timed out. Try again.",
      );
    }

    throw new BackendMintInspectionError(
      "network",
      "Could not reach the Solana Sentinel backend.",
    );
  } finally {
    clearTimeout(timeout);
    requestSignal?.removeEventListener("abort", abortRequest);
  }
}
