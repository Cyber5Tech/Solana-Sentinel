import type {
  InvestigationListResponse,
  InvestigationReport,
} from "./sentinel-types";
import type {
  DueDiligenceListResponse,
  DueDiligenceRequestNetwork,
  TokenDueDiligenceReport,
} from "./due-diligence-types";
import { getProtectedBackendHeaders } from "./backend-auth";

const SENTINEL_TIMEOUT_MS = 135_000;
const DUE_DILIGENCE_TIMEOUT_MS = 250_000;
const INVESTIGATE_PATH = "/api/v1/sentinel/investigate";
const INVESTIGATIONS_PATH = "/api/v1/sentinel/investigations";
const DUE_DILIGENCE_PATH = "/api/v1/sentinel/due-diligence";

export class BackendSentinelError extends Error {
  constructor(
    message: string,
    readonly status?: number,
    readonly code?: string,
    readonly retryAfter?: string | null,
  ) {
    super(message);
    this.name = "BackendSentinelError";
  }
}

function getApiBaseUrl(): URL {
  const backendApiUrl = process.env.BACKEND_API_URL?.trim();
  if (!backendApiUrl) {
    throw new BackendSentinelError("Backend API URL is not configured.");
  }

  try {
    const url = new URL(backendApiUrl);
    if (url.protocol !== "http:" && url.protocol !== "https:") {
      throw new Error("Unsupported protocol.");
    }
    return new URL(`${url.origin}/`);
  } catch {
    throw new BackendSentinelError("Backend API URL is invalid.");
  }
}

async function sentinelRequest<T>(
  path: string,
  init: RequestInit = {},
  parameters?: Record<string, string | number | undefined>,
  timeoutMs = SENTINEL_TIMEOUT_MS,
): Promise<T> {
  const url = new URL(path, getApiBaseUrl());
  if (parameters) {
    for (const [key, value] of Object.entries(parameters)) {
      if (value !== undefined && value !== "") {
        url.searchParams.set(key, String(value));
      }
    }
  }

  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const headers = await getProtectedBackendHeaders(init.headers);
    headers.set("Accept", "application/json");
    const response = await fetch(url, {
      ...init,
      headers,
      cache: "no-store",
      signal: controller.signal,
    });
    let payload: unknown;
    try {
      payload = await response.json();
    } catch {
      throw new BackendSentinelError(
        "Backend returned a malformed response.",
        response.status,
      );
    }

    if (!response.ok) {
      const errorPayload = payload as {
        detail?: unknown;
        error?: unknown;
        code?: unknown;
      };
      const message =
        typeof errorPayload.detail === "string"
          ? errorPayload.detail
          : typeof errorPayload.error === "string"
            ? errorPayload.error
            : "Sentinel investigation failed.";
      throw new BackendSentinelError(
        message,
        response.status,
        typeof errorPayload.code === "string"
          ? errorPayload.code
          : undefined,
        response.headers.get("retry-after"),
      );
    }
    if (typeof payload !== "object" || payload === null) {
      throw new BackendSentinelError("Backend returned an invalid response.");
    }
    return payload as T;
  } catch (error) {
    if (error instanceof BackendSentinelError) throw error;
    if (controller.signal.aborted) {
      throw new BackendSentinelError("Sentinel investigation timed out.");
    }
    throw new BackendSentinelError("Sentinel service is unavailable.");
  } finally {
    clearTimeout(timeout);
  }
}

export function runBackendInvestigation(source: {
  alert_id?: string;
  evaluation_id?: string;
}): Promise<InvestigationReport> {
  return sentinelRequest<InvestigationReport>(INVESTIGATE_PATH, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(source),
  });
}

export function listBackendInvestigations(parameters?: {
  source_type?: string;
  source_id?: string;
  mint_address?: string;
  network?: string;
  limit?: number;
  offset?: number;
}): Promise<InvestigationListResponse> {
  return sentinelRequest<InvestigationListResponse>(
    INVESTIGATIONS_PATH,
    {},
    parameters,
  );
}

export function getBackendInvestigation(
  investigationId: string,
): Promise<InvestigationReport> {
  return sentinelRequest<InvestigationReport>(
    `${INVESTIGATIONS_PATH}/${encodeURIComponent(investigationId)}`,
  );
}

export function runBackendDueDiligence(input: {
  mint_address: string;
  network: DueDiligenceRequestNetwork;
}): Promise<TokenDueDiligenceReport> {
  return sentinelRequest<TokenDueDiligenceReport>(
    DUE_DILIGENCE_PATH,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(input),
    },
    undefined,
    DUE_DILIGENCE_TIMEOUT_MS,
  );
}

export function listBackendDueDiligence(parameters?: {
  mint_address?: string;
  network?: string;
  limit?: number;
  offset?: number;
}): Promise<DueDiligenceListResponse> {
  return sentinelRequest<DueDiligenceListResponse>(
    DUE_DILIGENCE_PATH,
    {},
    parameters,
  );
}

export function getBackendDueDiligence(
  reportId: string,
): Promise<TokenDueDiligenceReport> {
  return sentinelRequest<TokenDueDiligenceReport>(
    `${DUE_DILIGENCE_PATH}/${encodeURIComponent(reportId)}`,
  );
}
