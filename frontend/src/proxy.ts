import { NextRequest, NextResponse } from "next/server";

import {
  evaluateProxyAccess,
  SESSION_HEADER_NAME,
} from "@/lib/server/security-core.mjs";

export async function proxy(request: NextRequest) {
  const headers = new Headers(request.headers);
  const access = await evaluateProxyAccess({
    env: process.env,
    method: request.method,
    pathname: request.nextUrl.pathname,
    cookieHeader: request.headers.get("cookie"),
    origin: request.headers.get("origin"),
    incomingHeaders: headers,
    hostname: request.nextUrl.hostname,
  });

  if (!access.allowed) {
    return NextResponse.json(
      { error: access.error },
      {
        status: access.status ?? 401,
        headers: {
          "Cache-Control": "no-store",
          "X-Content-Type-Options": "nosniff",
        },
      },
    );
  }

  if (!access.headers) {
    return NextResponse.json(
      { error: "Proxy authorization failed." },
      { status: 401, headers: { "Cache-Control": "no-store" } },
    );
  }
  if (access.sessionId) {
    access.headers.set(SESSION_HEADER_NAME, access.sessionId);
  }
  return NextResponse.next({ request: { headers: access.headers } });
}

export const config = {
  matcher: ["/api/backend/:path*"],
};
