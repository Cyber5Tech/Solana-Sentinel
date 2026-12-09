import type { BackendHealthResponse } from "./types";

const HEALTH_PATH = "/api/v1/health";
const REQUEST_TIMEOUT_MS = 5_000;

export type BackendHealthErrorCode =
  | "configuration"
  | "network"
  | "timeout"
  | "upstream_status"
  | "malformed_response";

export class BackendHealthError extends Error {
  constructor(
    readonly code: BackendHealthErrorCode,
    message: string,
    readonly diagnostic?: {
      target?: string;
      upstreamStatus?: number;
      networkCode?: string;
    },
  ) {
    super(message);
    this.name = "BackendHealthError";
  }
}

function getBackendHealthTarget(): {
  url: URL;
  logUrl?: string;
} {
  const backendApiUrl = process.env.BACKEND_API_URL?.trim();

  if (!backendApiUrl) {
    throw new BackendHealthError(
      "configuration",
      "BACKEND_API_URL is not configured.",
    );
  }

  try {
    const parsedUrl = new URL(backendApiUrl);

    if (parsedUrl.protocol !== "http:" && parsedUrl.protocol !== "https:") {
      throw new Error("Unsupported protocol.");
    }

    const healthUrl = new URL(HEALTH_PATH, `${parsedUrl.origin}/`);

    return {
      url: healthUrl,
      logUrl: healthUrl.toString(),
    };
  } catch {
    throw new BackendHealthError(
      "configuration",
      "BACKEND_API_URL must be a valid HTTP or HTTPS URL.",
    );
  }
}

function isBackendHealthResponse(
  value: unknown,
): value is BackendHealthResponse {
  if (typeof value !== "object" || value === null) {
    return false;
  }

  const response = value as Record<string, unknown>;
  const timestamp =
    typeof response.timestamp === "string"
      ? Date.parse(response.timestamp)
      : Number.NaN;

  return (
    typeof response.service === "string" &&
    response.service.length > 0 &&
    typeof response.version === "string" &&
    response.version.length > 0 &&
    response.status === "ok" &&
    Number.isFinite(timestamp)
  );
}

function getNetworkErrorCode(error: unknown): string | undefined {
  if (typeof error !== "object" || error === null) {
    return undefined;
  }

  const directCode = (error as Record<string, unknown>).code;

  if (typeof directCode === "string") {
    return directCode;
  }

  const cause = (error as { cause?: unknown }).cause;

  if (typeof cause === "object" && cause !== null) {
    const causeCode = (cause as Record<string, unknown>).code;

    if (typeof causeCode === "string") {
      return causeCode;
    }
  }

  return undefined;
}

export async function fetchBackendHealth(): Promise<BackendHealthResponse> {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);
  let target: ReturnType<typeof getBackendHealthTarget> | undefined;

  try {
    target = getBackendHealthTarget();
    const response = await fetch(target.url, {
      method: "GET",
      headers: {
        Accept: "application/json",
      },
      cache: "no-store",
      signal: controller.signal,
    });

    if (!response.ok) {
      throw new BackendHealthError(
        "upstream_status",
        "Backend health request failed.",
        {
          target: target.logUrl,
          upstreamStatus: response.status,
        },
      );
    }

    let payload: unknown;

    try {
      payload = await response.json();
    } catch {
      if (controller.signal.aborted) {
        throw new BackendHealthError(
          "timeout",
          "Backend health request timed out.",
          {
            target: target.logUrl,
          },
        );
      }

      throw new BackendHealthError(
        "malformed_response",
        "Backend health response was not valid JSON.",
        {
          target: target.logUrl,
        },
      );
    }

    if (!isBackendHealthResponse(payload)) {
      throw new BackendHealthError(
        "malformed_response",
        "Backend health response did not match the expected schema.",
        {
          target: target.logUrl,
        },
      );
    }

    return payload;
  } catch (error) {
    if (error instanceof BackendHealthError) {
      throw error;
    }

    if (controller.signal.aborted) {
      throw new BackendHealthError(
        "timeout",
        "Backend health request timed out.",
        {
          target: target?.logUrl,
        },
      );
    }

    throw new BackendHealthError(
      "network",
      "Backend health service is unavailable.",
      {
        target: target?.logUrl,
        networkCode: getNetworkErrorCode(error),
      },
    );
  } finally {
    clearTimeout(timeout);
  }
}
