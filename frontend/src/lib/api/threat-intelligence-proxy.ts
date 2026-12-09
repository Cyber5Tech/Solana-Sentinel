import { NextResponse } from "next/server";

import { BackendThreatIntelligenceError } from "./threat-intelligence";

export const NO_STORE_HEADERS = {
  "Cache-Control": "no-store, no-cache, must-revalidate",
  Pragma: "no-cache",
  Expires: "0",
};

export function intelligenceProxyError(error: unknown) {
  console.error("Threat intelligence proxy failed", {
    status:
      error instanceof BackendThreatIntelligenceError
        ? error.status
        : undefined,
  });
  if (error instanceof BackendThreatIntelligenceError) {
    const status =
      error.status && [404, 422, 429, 500, 502, 503, 504].includes(error.status)
        ? error.status
        : 502;
    return NextResponse.json(
      { error: error.message },
      { status, headers: NO_STORE_HEADERS },
    );
  }
  return NextResponse.json(
    { error: "Threat intelligence service is temporarily unavailable." },
    { status: 502, headers: NO_STORE_HEADERS },
  );
}
