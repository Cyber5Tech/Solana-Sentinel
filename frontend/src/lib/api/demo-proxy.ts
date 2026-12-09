import { NextResponse } from "next/server";

import { BackendDemoError } from "./demo";

const NO_STORE_HEADERS = {
  "Cache-Control": "no-store, no-cache, must-revalidate",
  Pragma: "no-cache",
  Expires: "0",
};

export function demoProxyError(error: unknown) {
  console.error("Demo summary proxy failed", {
    status: error instanceof BackendDemoError ? error.status : undefined,
  });
  return NextResponse.json(
    { error: "Demo summary is temporarily unavailable." },
    { status: 502, headers: NO_STORE_HEADERS },
  );
}

export { NO_STORE_HEADERS };
