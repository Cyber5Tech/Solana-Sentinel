import { NextResponse } from "next/server";

import { getBackendMonitor } from "@/lib/api/watchlists";
import {
  NO_STORE_HEADERS,
  watchlistProxyError,
} from "@/lib/api/watchlists-proxy";

export async function GET() {
  try {
    const payload = await getBackendMonitor();
    return NextResponse.json(payload.health, {
      status: 200,
      headers: NO_STORE_HEADERS,
    });
  } catch (error) {
    return watchlistProxyError(error);
  }
}
