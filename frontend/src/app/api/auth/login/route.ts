import { NextRequest, NextResponse } from "next/server";

import { getBackendBaseUrl, getBackendServiceHeaders } from "@/lib/api/backend-auth";
import {
  createSessionCookie,
  getAuthMode,
  isLocalFrontendBypass,
  MAX_REQUEST_BODY_BYTES,
  sessionCookieOptions,
  SESSION_COOKIE_NAME,
  validateFrontendSecurityConfig,
} from "@/lib/server/security-core.mjs";

export async function POST(request: NextRequest) {
  const mode = getAuthMode();
  if (isLocalFrontendBypass(process.env, request.nextUrl.hostname)) {
    return NextResponse.json(
      { authenticated: true, auth_mode: "local" },
      { headers: { "Cache-Control": "no-store" } },
    );
  }

  const config = validateFrontendSecurityConfig();
  const origin = request.headers.get("origin");
  if (origin !== config.appOrigin) {
    return NextResponse.json(
      { error: "Cross-origin login request rejected." },
      { status: 403, headers: { "Cache-Control": "no-store" } },
    );
  }
  if (!isJsonRequestWithinLimit(request)) {
    return NextResponse.json(
      { error: "Request body is missing, invalid, or too large." },
      { status: 413, headers: { "Cache-Control": "no-store" } },
    );
  }

  let body: unknown;
  try {
    body = await request.json();
  } catch {
    return NextResponse.json(
      { error: "Request body must be valid JSON." },
      { status: 400, headers: { "Cache-Control": "no-store" } },
    );
  }
  const accessKey =
    typeof body === "object" &&
    body !== null &&
    typeof (body as { access_key?: unknown }).access_key === "string"
      ? (body as { access_key: string }).access_key
      : "";
  if (!accessKey || accessKey.length > 512) {
    return NextResponse.json(
      { error: "Access key is required." },
      { status: 400, headers: { "Cache-Control": "no-store" } },
    );
  }

  let response: Response;
  try {
    response = await fetch(
      new URL("/api/v1/auth/login", getBackendBaseUrl()),
      {
        method: "POST",
        headers: getBackendServiceHeaders({
          Accept: "application/json",
          "Content-Type": "application/json",
        }),
        body: JSON.stringify({ access_key: accessKey }),
        cache: "no-store",
        signal: AbortSignal.timeout(10_000),
      },
    );
  } catch {
    return NextResponse.json(
      { error: "Authentication service is unavailable." },
      { status: 503, headers: { "Cache-Control": "no-store" } },
    );
  }
  if (!response.ok) {
    return NextResponse.json(
      { error: response.status === 429 ? "Too many login attempts." : "Access denied." },
      {
        status: response.status,
        headers: {
          "Cache-Control": "no-store",
          ...(response.headers.get("retry-after")
            ? { "Retry-After": response.headers.get("retry-after")! }
            : {}),
        },
      },
    );
  }

  const payload = (await response.json()) as {
    session_id?: unknown;
    expires_at?: unknown;
  };
  if (
    typeof payload.session_id !== "string" ||
    typeof payload.expires_at !== "string"
  ) {
    return NextResponse.json(
      { error: "Authentication service returned an invalid response." },
      { status: 502, headers: { "Cache-Control": "no-store" } },
    );
  }

  const expiresAt = new Date(payload.expires_at);
  const maxAgeSeconds = Math.max(
    1,
    Math.floor((expiresAt.getTime() - Date.now()) / 1_000),
  );
  const cookie = await createSessionCookie(
    payload.session_id,
    expiresAt,
    config.sessionSecret,
  );
  const result = NextResponse.json(
    { authenticated: true, auth_mode: mode },
    { headers: { "Cache-Control": "no-store" } },
  );
  const cookieOptions = sessionCookieOptions({
    secure: config.secureCookie,
    maxAgeSeconds,
  });
  result.cookies.set(SESSION_COOKIE_NAME, cookie, {
    httpOnly: Boolean(cookieOptions.httpOnly),
    secure: Boolean(cookieOptions.secure),
    sameSite: "strict",
    path: String(cookieOptions.path),
    maxAge: Number(cookieOptions.maxAge),
  });
  return result;
}

function isJsonRequestWithinLimit(request: NextRequest): boolean {
  const contentType = request.headers.get("content-type")?.toLowerCase() ?? "";
  const length = Number(request.headers.get("content-length"));
  return (
    contentType.includes("application/json") &&
    Number.isFinite(length) &&
    length > 0 &&
    length <= Math.min(MAX_REQUEST_BODY_BYTES, 2_048)
  );
}
