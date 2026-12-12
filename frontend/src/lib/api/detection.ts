import type { DetectionResponse } from "./detection-types";
import type { ApiErrorResponse } from "./watchtower-types";
import { getProtectedBackendHeaders } from "./backend-auth";

const DETECT_PATH = "/api/v1/watchtower/detect";
const DETECT_TIMEOUT_MS = 120_000;

export class BackendDetectionError extends Error {
  constructor(
    message: string,
    readonly status?: number,
    readonly retryAfter?: string | null,
  ) {
    super(message);
    this.name = "BackendDetectionError";
  }
}

function getDetectUrl(): URL {
  const backendApiUrl = process.env.BACKEND_API_URL?.trim();
  if (!backendApiUrl) throw new BackendDetectionError("Backend API URL is not configured.");

  try {
    const parsed = new URL(backendApiUrl);
    if (parsed.protocol !== "http:" && parsed.protocol !== "https:") {
      throw new Error("Unsupported protocol.");
    }
    return new URL(DETECT_PATH, `${parsed.origin}/`);
  } catch {
    throw new BackendDetectionError("Backend API URL is invalid.");
  }
}

function isDetectionResponse(value: unknown): value is DetectionResponse {
  if (typeof value !== "object" || value === null) return false;
  const payload = value as Record<string, unknown>;
  return (
    typeof payload.mint_address === "string" &&
    Array.isArray(payload.alerts) &&
    Array.isArray(payload.rule_results) &&
    payload.verdict === "no_automatic_verdict"
  );
}

export async function runBackendDetection(
  mintAddress: string,
  requestSignal?: AbortSignal,
): Promise<DetectionResponse> {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), DETECT_TIMEOUT_MS);
  const abortRequest = () => controller.abort();
  requestSignal?.addEventListener("abort", abortRequest, { once: true });

  try {
    const headers = await getProtectedBackendHeaders({
      Accept: "application/json",
      "Content-Type": "application/json",
    });
    const response = await fetch(getDetectUrl(), {
      method: "POST",
      headers,
      body: JSON.stringify({ mint_address: mintAddress }),
      cache: "no-store",
      signal: controller.signal,
    });
    const payload = (await response.json()) as unknown;
    if (!response.ok) {
      const errorPayload = payload as ApiErrorResponse;
      throw new BackendDetectionError(
        errorPayload.error ?? errorPayload.detail ?? "Detection failed.",
        response.status,
        response.headers.get("retry-after"),
      );
    }
    if (!isDetectionResponse(payload)) {
      throw new BackendDetectionError("Backend returned an invalid detection response.");
    }
    return payload;
  } catch (error) {
    if (error instanceof BackendDetectionError) throw error;
    if (controller.signal.aborted) throw new BackendDetectionError("Detection timed out. Try again.");
    throw new BackendDetectionError("Could not reach the Solana Sentinel backend.");
  } finally {
    clearTimeout(timeout);
    requestSignal?.removeEventListener("abort", abortRequest);
  }
}
