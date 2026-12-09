import { NextResponse } from "next/server";

import { BackendAlertsError } from "./alerts";

export const NO_STORE_HEADERS = {
  "Cache-Control": "no-store, no-cache, must-revalidate",
  Pragma: "no-cache",
  Expires: "0",
};

export function alertProxyError(error: unknown) {
  console.error("Alert proxy request failed", {
    status: error instanceof BackendAlertsError ? error.status : undefined,
  });

  if (error instanceof BackendAlertsError) {
    const status =
      error.status && [400, 404, 409, 422, 429, 503, 504].includes(error.status)
        ? error.status
        : 502;
    return NextResponse.json(
      { error: error.message },
      { status, headers: NO_STORE_HEADERS },
    );
  }

  return NextResponse.json(
    { error: "Alert service is temporarily unavailable." },
    { status: 502, headers: NO_STORE_HEADERS },
  );
}
