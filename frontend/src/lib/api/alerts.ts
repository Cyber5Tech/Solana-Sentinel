import type {
  AlertDetailResponse,
  AlertFilters,
  AlertListResponse,
  AlertStatus,
  DetectionEvaluationListResponse,
  DetectionEvaluationRecord,
  EvaluationAlertCorrelation,
} from "./alerts-types";
import { getProtectedBackendHeaders } from "./backend-auth";

const REQUEST_TIMEOUT_MS = 15_000;
const ALERTS_PATH = "/api/v1/watchtower/alerts";
const EVALUATIONS_PATH = "/api/v1/watchtower/evaluations";

export class BackendAlertsError extends Error {
  constructor(message: string, readonly status?: number) {
    super(message);
    this.name = "BackendAlertsError";
  }
}

function getApiBaseUrl(): URL {
  const backendApiUrl = process.env.BACKEND_API_URL?.trim();
  if (!backendApiUrl) {
    throw new BackendAlertsError("Backend API URL is not configured.");
  }

  try {
    const url = new URL(backendApiUrl);
    if (url.protocol !== "http:" && url.protocol !== "https:") {
      throw new Error("Unsupported protocol.");
    }
    return new URL(`${url.origin}/`);
  } catch {
    throw new BackendAlertsError("Backend API URL is invalid.");
  }
}

function buildUrl(
  path: string,
  parameters?: Record<string, string | number | undefined>,
): URL {
  const url = new URL(path, getApiBaseUrl());
  if (parameters) {
    for (const [key, value] of Object.entries(parameters)) {
      if (value !== undefined && value !== "") {
        url.searchParams.set(key, String(value));
      }
    }
  }
  return url;
}

async function backendRequest<T>(
  url: URL,
  init: RequestInit = {},
): Promise<T> {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);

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
      throw new BackendAlertsError(
        "Backend returned a malformed response.",
        response.status,
      );
    }

    if (!response.ok) {
      const errorPayload = payload as { detail?: unknown; error?: unknown };
      const message =
        typeof errorPayload.detail === "string"
          ? errorPayload.detail
          : typeof errorPayload.error === "string"
            ? errorPayload.error
            : "Alert request failed.";
      throw new BackendAlertsError(message, response.status);
    }

    if (typeof payload !== "object" || payload === null) {
      throw new BackendAlertsError("Backend returned an invalid response.");
    }
    return payload as T;
  } catch (error) {
    if (error instanceof BackendAlertsError) throw error;
    if (controller.signal.aborted) {
      throw new BackendAlertsError("Alert service timed out.");
    }
    throw new BackendAlertsError("Alert service is unavailable.");
  } finally {
    clearTimeout(timeout);
  }
}

export function listBackendAlerts(
  filters: AlertFilters = {},
): Promise<AlertListResponse> {
  return backendRequest<AlertListResponse>(
    buildUrl(ALERTS_PATH, {
      status: filters.status,
      network: filters.network,
      rule_id: filters.rule_id,
      limit: filters.limit,
      offset: filters.offset,
    }),
  );
}

export function getBackendAlert(alertId: string): Promise<AlertDetailResponse> {
  return backendRequest<AlertDetailResponse>(
    buildUrl(`${ALERTS_PATH}/${encodeURIComponent(alertId)}`),
  );
}

export function updateBackendAlertStatus(
  alertId: string,
  status: AlertStatus,
  note?: string,
): Promise<AlertDetailResponse> {
  return backendRequest<AlertDetailResponse>(
    buildUrl(
      `${ALERTS_PATH}/${encodeURIComponent(alertId)}/status`,
    ),
    {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ status, note: note || undefined }),
    },
  );
}

export function listBackendEvaluations(parameters?: {
  mint_address?: string;
  network?: string;
  overall_status?: string;
  limit?: number;
  offset?: number;
}): Promise<DetectionEvaluationListResponse> {
  return backendRequest<DetectionEvaluationListResponse>(
    buildUrl(EVALUATIONS_PATH, parameters),
  );
}

export function getBackendEvaluation(
  evaluationId: string,
): Promise<DetectionEvaluationRecord> {
  return backendRequest<DetectionEvaluationRecord>(
    buildUrl(`${EVALUATIONS_PATH}/${encodeURIComponent(evaluationId)}`),
  );
}

export function listBackendEvaluationAlerts(
  evaluationId: string,
): Promise<EvaluationAlertCorrelation> {
  return backendRequest<EvaluationAlertCorrelation>(
    buildUrl(
      `${EVALUATIONS_PATH}/${encodeURIComponent(evaluationId)}/alerts`,
    ),
  );
}
