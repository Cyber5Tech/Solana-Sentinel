import { NextRequest, NextResponse } from "next/server";

import { getBackendBaseUrl, getBackendServiceHeaders } from "@/lib/api/backend-auth";
import {
  getAuthMode,
  isLocalFrontendBypass,
  parseCookie,
  SESSION_COOKIE_NAME,
  SESSION_HEADER_NAME,
  validateFrontendSecurityConfig,
  verifySessionCookie,
} from "@/lib/server/security-core.mjs";

export async function GET(request: NextRequest) {
  const mode = getAuthMode();
  if (isLocalFrontendBypass(process.env, request.nextUrl.hostname)) {
    return NextResponse.json(
      { authenticated: true, auth_mode: "local" },
      { headers: { "Cache-Control": "no-store" } },
    );
  }

  const config = validateFrontendSecurityConfig();
  const cookie = parseCookie(request.headers.get("cookie"), SESSION_COOKIE_NAME);
  const session = await verifySessionCookie(cookie, config.sessionSecret);
  if (!session && config.publicDemoMode) {
    return NextResponse.json(
      { authenticated: true, auth_mode: "public_demo" },
      { headers: { "Cache-Control": "no-store" } },
    );
  }
  if (!session) return unauthorized();

  const headers = getBackendServiceHeaders({
    Accept: "application/json",
  });
  headers.set(SESSION_HEADER_NAME, session.sessionId);
  let response: Response;
  try {
    response = await fetch(
      new URL("/api/v1/auth/session", getBackendBaseUrl()),
      {
        headers,
        cache: "no-store",
        signal: AbortSignal.timeout(8_000),
      },
    );
  } catch {
    return NextResponse.json(
      { authenticated: false, error: "Session service is unavailable." },
      { status: 503, headers: { "Cache-Control": "no-store" } },
    );
  }
  if (!response.ok) return unauthorized();
  return NextResponse.json(
    { authenticated: true, auth_mode: mode },
    { headers: { "Cache-Control": "no-store" } },
  );
}

function unauthorized() {
  return NextResponse.json(
    { authenticated: false },
    { status: 401, headers: { "Cache-Control": "no-store" } },
  );
}
