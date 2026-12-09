import type { DemoSummaryResponse } from "./demo-types";
import { getProtectedBackendHeaders } from "./backend-auth";

const DEMO_SUMMARY_PATH = "/api/v1/demo/summary";
const REQUEST_TIMEOUT_MS = 10_000;

export class BackendDemoError extends Error {
  constructor(message: string, readonly status?: number) {
    super(message);
    this.name = "BackendDemoError";
  }
}

function getApiBase(): URL {
  const backendApiUrl = process.env.BACKEND_API_URL?.trim();
  if (!backendApiUrl) {
    throw new BackendDemoError("Backend API URL is not configured.");
  }
  try {
    const url = new URL(backendApiUrl);
    if (url.protocol !== "http:" && url.protocol !== "https:") {
      throw new Error("Unsupported protocol.");
    }
    return new URL(`${url.origin}/`);
  } catch {
    throw new BackendDemoError("Backend API URL is invalid.");
  }
}

export async function fetchDemoSummary(): Promise<DemoSummaryResponse> {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);
  try {
    const headers = await getProtectedBackendHeaders({
      Accept: "application/json",
    });
    const response = await fetch(new URL(DEMO_SUMMARY_PATH, getApiBase()), {
      headers,
      cache: "no-store",
      signal: controller.signal,
    });
    let payload: unknown;
    try {
      payload = await response.json();
    } catch {
      throw new BackendDemoError(
        "Backend returned malformed demo data.",
        response.status,
      );
    }
    if (!response.ok) {
      const errorPayload = payload as { detail?: unknown; error?: unknown };
      throw new BackendDemoError(
        typeof errorPayload.detail === "string"
          ? errorPayload.detail
          : "Demo data is unavailable.",
        response.status,
      );
    }
    return payload as DemoSummaryResponse;
  } catch (error) {
    if (error instanceof BackendDemoError) throw error;
    if (controller.signal.aborted) {
      throw new BackendDemoError("Demo data request timed out.");
    }
    throw new BackendDemoError("Demo data service is unavailable.");
  } finally {
    clearTimeout(timeout);
  }
}
