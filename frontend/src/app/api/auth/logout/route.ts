import { NextRequest, NextResponse } from "next/server";

import { getBackendBaseUrl, getBackendServiceHeaders } from "@/lib/api/backend-auth";
import {
  isLocalFrontendBypass,
  parseCookie,
  SESSION_COOKIE_NAME,
  SESSION_HEADER_NAME,
  validateFrontendSecurityConfig,
  verifySessionCookie,
} from "@/lib/server/security-core.mjs";

export async function POST(request: NextRequest) {
  const result = new NextResponse(null, {
    status: 204,
    headers: { "Cache-Control": "no-store" },
  });
  if (isLocalFrontendBypass(process.env, request.nextUrl.hostname)) {
    return result;
  }

  const config = validateFrontendSecurityConfig();
  if (request.headers.get("origin") !== config.appOrigin) {
    return NextResponse.json(
      { error: "Cross-origin logout request rejected." },
      { status: 403, headers: { "Cache-Control": "no-store" } },
    );
  }
  const cookie = parseCookie(request.headers.get("cookie"), SESSION_COOKIE_NAME);
  const session = await verifySessionCookie(cookie, config.sessionSecret);
  if (!session) {
    result.cookies.delete(SESSION_COOKIE_NAME);
    return result;
  }

  const headers = getBackendServiceHeaders({
    Accept: "application/json",
  });
  headers.set(SESSION_HEADER_NAME, session.sessionId);
  let response: Response;
  try {
    response = await fetch(
      new URL("/api/v1/auth/logout", getBackendBaseUrl()),
      {
        method: "POST",
        headers,
        cache: "no-store",
        signal: AbortSignal.timeout(8_000),
      },
    );
  } catch {
    return NextResponse.json(
      { error: "Session revocation failed." },
      { status: 502, headers: { "Cache-Control": "no-store" } },
    );
  }
  if (!response.ok) {
    return NextResponse.json(
      { error: "Session revocation failed." },
      { status: 502, headers: { "Cache-Control": "no-store" } },
    );
  }
  result.cookies.delete(SESSION_COOKIE_NAME);
  return result;
}
