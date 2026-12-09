import { NextResponse } from "next/server";

import {
  BackendCapabilitiesError,
  fetchBackendCapabilities,
} from "@/lib/api/capabilities";

const NO_STORE_HEADERS = {
  "Cache-Control": "no-store, no-cache, must-revalidate",
  Pragma: "no-cache",
  Expires: "0",
};

export async function GET() {
  try {
    const payload = await fetchBackendCapabilities();
    return NextResponse.json(payload, {
      status: 200,
      headers: NO_STORE_HEADERS,
    });
  } catch (error) {
    console.error("Capabilities proxy failed", {
      status: error instanceof BackendCapabilitiesError ? error.status : undefined,
    });
    const status =
      error instanceof BackendCapabilitiesError && error.status
        ? error.status
        : 502;
    return NextResponse.json(
      { error: "System capabilities are temporarily unavailable." },
      { status, headers: NO_STORE_HEADERS },
    );
  }
}
