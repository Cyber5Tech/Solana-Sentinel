import type {
  IntelligenceHistoryListResponse,
  IntelligenceLookupDetailResponse,
  IntelligenceLookupInput,
  IntelligenceProvidersResponse,
  ThreatIntelligenceLookupResponse,
} from "./threat-intelligence-types";
import { getProtectedBackendHeaders } from "./backend-auth";

const PATH = "/api/v1/threat-intelligence";
const LOOKUP_TIMEOUT_MS = 30_000;
const DEFAULT_TIMEOUT_MS = 12_000;

export class BackendThreatIntelligenceError extends Error {
  constructor(message: string, readonly status?: number) {
    super(message);
    this.name = "BackendThreatIntelligenceError";
  }
}

function getApiBase(): URL {
  const backendApiUrl = process.env.BACKEND_API_URL?.trim();
  if (!backendApiUrl) {
    throw new BackendThreatIntelligenceError(
      "Backend API URL is not configured.",
    );
  }
  try {
    const url = new URL(backendApiUrl);
    if (url.protocol !== "http:" && url.protocol !== "https:") {
      throw new Error("Unsupported protocol.");
    }
    return new URL(`${url.origin}/`);
  } catch {
    throw new BackendThreatIntelligenceError("Backend API URL is invalid.");
  }
}

async function request<T>(
  path: string,
  init: RequestInit = {},
  timeoutMs = DEFAULT_TIMEOUT_MS,
): Promise<T> {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const headers = await getProtectedBackendHeaders(init.headers);
    headers.set("Accept", "application/json");
    const response = await fetch(new URL(path, getApiBase()), {
      ...init,
      headers,
      cache: "no-store",
      signal: controller.signal,
    });
    let payload: unknown;
    try {
      payload = await response.json();
    } catch {
      throw new BackendThreatIntelligenceError(
        "Backend returned malformed intelligence data.",
        response.status,
      );
    }
    if (!response.ok) {
      const errorPayload = payload as { detail?: unknown; error?: unknown };
      throw new BackendThreatIntelligenceError(
        typeof errorPayload.detail === "string"
          ? errorPayload.detail
          : typeof errorPayload.error === "string"
            ? errorPayload.error
            : "Threat intelligence request failed.",
        response.status,
      );
    }
    return payload as T;
  } catch (error) {
    if (error instanceof BackendThreatIntelligenceError) throw error;
    if (controller.signal.aborted) {
      throw new BackendThreatIntelligenceError(
        "Threat intelligence request timed out.",
      );
    }
    throw new BackendThreatIntelligenceError(
      "Threat intelligence service is unavailable.",
    );
  } finally {
    clearTimeout(timeout);
  }
}

export function listBackendIntelligenceProviders(): Promise<IntelligenceProvidersResponse> {
  return request<IntelligenceProvidersResponse>(`${PATH}/providers`);
}

export function listBackendIntelligenceHistory(parameters?: {
  subject_type?: string;
  address?: string;
  status?: string;
  limit?: number;
  offset?: number;
}): Promise<IntelligenceHistoryListResponse> {
  const query = new URLSearchParams();
  for (const [key, value] of Object.entries(parameters ?? {})) {
    if (value !== undefined && value !== "") {
      query.set(key, String(value));
    }
  }
  const suffix = query.size > 0 ? `?${query.toString()}` : "";
  return request<IntelligenceHistoryListResponse>(
    `${PATH}/history${suffix}`,
  );
}

export function getBackendIntelligenceLookup(
  lookupId: string,
): Promise<IntelligenceLookupDetailResponse> {
  return request<IntelligenceLookupDetailResponse>(
    `${PATH}/history/${encodeURIComponent(lookupId)}`,
  );
}

export function runBackendIntelligenceLookup(
  input: IntelligenceLookupInput,
): Promise<ThreatIntelligenceLookupResponse> {
  return request<ThreatIntelligenceLookupResponse>(
    `${PATH}/lookup`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(input),
    },
    LOOKUP_TIMEOUT_MS,
  );
}
