import type { SystemCapabilitiesResponse } from "./capabilities-types";
import { getProtectedBackendHeaders } from "./backend-auth";

const CAPABILITIES_PATH = "/api/v1/system/capabilities";
const REQUEST_TIMEOUT_MS = 10_000;

export class BackendCapabilitiesError extends Error {
  constructor(message: string, readonly status?: number) {
    super(message);
    this.name = "BackendCapabilitiesError";
  }
}

function getCapabilitiesUrl(): URL {
  const backendApiUrl = process.env.BACKEND_API_URL?.trim();
  if (!backendApiUrl) {
    throw new BackendCapabilitiesError(
      "Backend API URL is not configured.",
    );
  }

  try {
    const parsed = new URL(backendApiUrl);
    if (parsed.protocol !== "http:" && parsed.protocol !== "https:") {
      throw new Error("Unsupported protocol.");
    }
    return new URL(CAPABILITIES_PATH, `${parsed.origin}/`);
  } catch {
    throw new BackendCapabilitiesError("Backend API URL is invalid.");
  }
}

function isCapabilitiesResponse(
  value: unknown,
): value is SystemCapabilitiesResponse {
  if (typeof value !== "object" || value === null) return false;
  const payload = value as Record<string, unknown>;
  const application = payload.application as Record<string, unknown> | undefined;
  const rpc = payload.rpc as Record<string, unknown> | undefined;
  const ai = payload.ai as Record<string, unknown> | undefined;
  const coingecko = payload.coingecko as Record<string, unknown> | undefined;
  const goplus = payload.goplus as Record<string, unknown> | undefined;
  const database = payload.database as Record<string, unknown> | undefined;
  const capabilities = payload.capabilities as
    | Record<string, unknown>
    | undefined;

  return (
    typeof application?.service === "string" &&
    typeof application.version === "string" &&
    typeof application.environment === "string" &&
    typeof rpc?.network === "string" &&
    typeof rpc.host === "string" &&
    typeof rpc.timeout_seconds === "number" &&
    typeof rpc.max_attempts === "number" &&
    typeof ai?.provider === "string" &&
    typeof ai.model === "string" &&
    typeof ai.credentials_configured === "boolean" &&
    typeof coingecko?.credentials_configured === "boolean" &&
    typeof goplus?.enabled === "boolean" &&
    typeof goplus.credentials_configured === "boolean" &&
    typeof goplus.authentication_mode === "string" &&
    typeof goplus.host === "string" &&
    typeof goplus.timeout_seconds === "number" &&
    typeof goplus.max_attempts === "number" &&
    Array.isArray(goplus.supported_subject_types) &&
    typeof database?.type === "string" &&
    typeof database.status === "string" &&
    typeof database.schema_version === "number" &&
    typeof capabilities?.mint_inspection === "boolean" &&
    typeof capabilities.holder_analysis === "boolean" &&
    typeof capabilities.deterministic_detection === "boolean" &&
    typeof capabilities.token_market_scanning === "boolean" &&
    typeof capabilities.persistent_alerts === "boolean" &&
    typeof capabilities.sentinel_investigation === "boolean" &&
    typeof capabilities.token_due_diligence === "boolean" &&
    typeof capabilities.investigation_history === "boolean" &&
    typeof capabilities.watchlist_management === "boolean" &&
    typeof capabilities.external_threat_intelligence === "boolean"
  );
}

export async function fetchBackendCapabilities(): Promise<SystemCapabilitiesResponse> {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);

  try {
    const headers = await getProtectedBackendHeaders({
      Accept: "application/json",
    });
    const response = await fetch(getCapabilitiesUrl(), {
      method: "GET",
      headers,
      cache: "no-store",
      signal: controller.signal,
    });

    if (!response.ok) {
      throw new BackendCapabilitiesError(
        "Backend capabilities are unavailable.",
        response.status,
      );
    }

    let payload: unknown;
    try {
      payload = await response.json();
    } catch {
      throw new BackendCapabilitiesError(
        "Backend returned malformed capability data.",
        response.status,
      );
    }

    if (!isCapabilitiesResponse(payload)) {
      throw new BackendCapabilitiesError(
        "Backend capability data did not match the expected schema.",
      );
    }
    return payload;
  } catch (error) {
    if (error instanceof BackendCapabilitiesError) throw error;
    if (controller.signal.aborted) {
      throw new BackendCapabilitiesError(
        "Backend capability request timed out.",
      );
    }
    throw new BackendCapabilitiesError(
      "Backend capability service is unavailable.",
    );
  } finally {
    clearTimeout(timeout);
  }
}
