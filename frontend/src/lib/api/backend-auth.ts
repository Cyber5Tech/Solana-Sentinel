import { headers } from "next/headers";

import {
  buildServerBackendHeaders,
  getAuthMode,
  SESSION_HEADER_NAME,
  validateFrontendSecurityConfig,
} from "@/lib/server/security-core.mjs";

export function getBackendBaseUrl(): URL {
  const value = process.env.BACKEND_API_URL?.trim();
  if (!value) throw new Error("BACKEND_API_URL is not configured.");
  const url = new URL(value);
  if (url.protocol !== "http:" && url.protocol !== "https:") {
    throw new Error("BACKEND_API_URL must use HTTP or HTTPS.");
  }
  return new URL(`${url.origin}/`);
}

export function getBackendServiceHeaders(
  existing?: HeadersInit,
): Headers {
  const config = validateFrontendSecurityConfig();
  return buildServerBackendHeaders({
    existing,
    mode: config.mode,
    backendApiToken:
      config.mode === "required" ? config.backendApiToken : undefined,
    sessionId: undefined,
    requireSession: false,
  });
}
export async function getProtectedBackendHeaders(
  existing?: HeadersInit,
): Promise<Headers> {
  const mode = getAuthMode();
  const config = validateFrontendSecurityConfig();
  return buildServerBackendHeaders({
    existing,
    mode,
    backendApiToken:
      mode === "required" ? config.backendApiToken : undefined,
    sessionId:
      mode === "required"
        ? (await headers()).get(SESSION_HEADER_NAME)?.trim()
        : undefined,
  });
}
