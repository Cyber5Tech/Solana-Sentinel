import type {
  WatchEventListResponse,
  WatchlistCreateInput,
  WatchlistDetail,
  WatchlistListResponse,
  WatchlistTarget,
  WatchlistTargetCreateInput,
  WatchlistTargetFilters,
  WatchlistTargetUpdateInput,
  WatchlistUpdateInput,
  WatchTargetScanResponse,
  WatchTargetSnapshotListResponse,
  WatchlistMonitorResponse,
  WatchlistMonitorUpdateInput,
} from "./watchlists-types";
import { getProtectedBackendHeaders } from "./backend-auth";

const PATH = "/api/v1/watchlists";
const DEFAULT_TIMEOUT_MS = 15_000;
const SCAN_TIMEOUT_MS = 130_000;

export class BackendWatchlistError extends Error {
  constructor(message: string, readonly status?: number) {
    super(message);
    this.name = "BackendWatchlistError";
  }
}

function getApiBase(): URL {
  const backendApiUrl = process.env.BACKEND_API_URL?.trim();
  if (!backendApiUrl) {
    throw new BackendWatchlistError("Backend API URL is not configured.");
  }
  try {
    const url = new URL(backendApiUrl);
    if (url.protocol !== "http:" && url.protocol !== "https:") {
      throw new Error("Unsupported protocol.");
    }
    return new URL(`${url.origin}/`);
  } catch {
    throw new BackendWatchlistError("Backend API URL is invalid.");
  }
}

async function watchlistRequest<T>(
  path: string,
  init: RequestInit = {},
  query?: Record<string, string | number | boolean | undefined>,
  timeoutMs = DEFAULT_TIMEOUT_MS,
): Promise<T> {
  const url = new URL(path, getApiBase());
  if (query) {
    for (const [key, value] of Object.entries(query)) {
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
      throw new BackendWatchlistError(
        "Backend returned a malformed watchlist response.",
        response.status,
      );
    }
    if (!response.ok) {
      const errorPayload = payload as { detail?: unknown; error?: unknown };
      throw new BackendWatchlistError(
        typeof errorPayload.detail === "string"
          ? errorPayload.detail
          : typeof errorPayload.error === "string"
            ? errorPayload.error
            : "Watchlist request failed.",
        response.status,
      );
    }
    return payload as T;
  } catch (error) {
    if (error instanceof BackendWatchlistError) throw error;
    if (controller.signal.aborted) {
      throw new BackendWatchlistError("Watchlist request timed out.");
    }
    throw new BackendWatchlistError("Watchlist service is unavailable.");
  } finally {
    clearTimeout(timeout);
  }
}

async function watchlistDelete(path: string): Promise<void> {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), DEFAULT_TIMEOUT_MS);
  try {
    const headers = await getProtectedBackendHeaders({
      Accept: "application/json",
    });
    const response = await fetch(new URL(path, getApiBase()), {
      method: "DELETE",
      headers,
      cache: "no-store",
      signal: controller.signal,
    });
    if (!response.ok) {
      let message = "Watchlist delete failed.";
      try {
        const payload = (await response.json()) as {
          detail?: unknown;
          error?: unknown;
        };
        if (typeof payload.detail === "string") message = payload.detail;
        if (typeof payload.error === "string") message = payload.error;
      } catch {
        // Keep the safe generic message when no JSON error is available.
      }
      throw new BackendWatchlistError(message, response.status);
    }
  } catch (error) {
    if (error instanceof BackendWatchlistError) throw error;
    if (controller.signal.aborted) {
      throw new BackendWatchlistError("Watchlist request timed out.");
    }
    throw new BackendWatchlistError("Watchlist service is unavailable.");
  } finally {
    clearTimeout(timeout);
  }
}

export function listBackendWatchlists(): Promise<WatchlistListResponse> {
  return watchlistRequest<WatchlistListResponse>(PATH);
}

export function getBackendMonitor(): Promise<WatchlistMonitorResponse> {
  return watchlistRequest<WatchlistMonitorResponse>(`${PATH}/monitor`);
}

export function updateBackendMonitor(
  input: WatchlistMonitorUpdateInput,
): Promise<WatchlistMonitorResponse> {
  return watchlistRequest<WatchlistMonitorResponse>(`${PATH}/monitor`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(input),
  });
}

export function createBackendWatchlist(
  input: WatchlistCreateInput,
): Promise<WatchlistDetail> {
  return watchlistRequest<WatchlistDetail>(PATH, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(input),
  });
}

export function getBackendWatchlist(
  watchlistId: string,
  filters: WatchlistTargetFilters = {},
): Promise<WatchlistDetail> {
  return watchlistRequest<WatchlistDetail>(
    `${PATH}/${encodeURIComponent(watchlistId)}`,
    {},
    {
      target_type: filters.target_type,
      network: filters.network,
      active: filters.active,
    },
  );
}

export function updateBackendWatchlist(
  watchlistId: string,
  input: WatchlistUpdateInput,
): Promise<WatchlistDetail> {
  return watchlistRequest<WatchlistDetail>(
    `${PATH}/${encodeURIComponent(watchlistId)}`,
    {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(input),
    },
  );
}

export function deleteBackendWatchlist(watchlistId: string): Promise<void> {
  return watchlistDelete(`${PATH}/${encodeURIComponent(watchlistId)}`);
}

export function createBackendWatchlistTarget(
  watchlistId: string,
  input: WatchlistTargetCreateInput,
): Promise<WatchlistTarget> {
  return watchlistRequest<WatchlistTarget>(
    `${PATH}/${encodeURIComponent(watchlistId)}/targets`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(input),
    },
  );
}

export function updateBackendWatchlistTarget(
  watchlistId: string,
  targetId: string,
  input: WatchlistTargetUpdateInput,
): Promise<WatchlistTarget> {
  return watchlistRequest<WatchlistTarget>(
    `${PATH}/${encodeURIComponent(watchlistId)}/targets/${encodeURIComponent(targetId)}`,
    {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(input),
    },
  );
}

export function deleteBackendWatchlistTarget(
  watchlistId: string,
  targetId: string,
): Promise<void> {
  return watchlistDelete(
    `${PATH}/${encodeURIComponent(watchlistId)}/targets/${encodeURIComponent(targetId)}`,
  );
}

export function scanBackendWatchlistTarget(
  targetId: string,
): Promise<WatchTargetScanResponse> {
  return watchlistRequest<WatchTargetScanResponse>(
    `${PATH}/targets/${encodeURIComponent(targetId)}/scan`,
    { method: "POST" },
    undefined,
    SCAN_TIMEOUT_MS,
  );
}

export function listBackendTargetScans(
  targetId: string,
  limit = 50,
  offset = 0,
): Promise<WatchTargetSnapshotListResponse> {
  return watchlistRequest<WatchTargetSnapshotListResponse>(
    `${PATH}/targets/${encodeURIComponent(targetId)}/scans`,
    {},
    { limit, offset },
  );
}

export function listBackendTargetEvents(
  targetId: string,
  limit = 50,
  offset = 0,
): Promise<WatchEventListResponse> {
  return watchlistRequest<WatchEventListResponse>(
    `${PATH}/targets/${encodeURIComponent(targetId)}/events`,
    {},
    { limit, offset },
  );
}
