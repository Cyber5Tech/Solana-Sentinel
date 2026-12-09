import { NextResponse } from "next/server";

import type { WatchlistMonitorUpdateInput } from "@/lib/api/watchlists-types";
import {
  getBackendMonitor,
  updateBackendMonitor,
} from "@/lib/api/watchlists";
import {
  NO_STORE_HEADERS,
  watchlistProxyError,
} from "@/lib/api/watchlists-proxy";

export async function GET() {
  try {
    const payload = await getBackendMonitor();
    return NextResponse.json(payload, {
      status: 200,
      headers: NO_STORE_HEADERS,
    });
  } catch (error) {
    return watchlistProxyError(error);
  }
}

export async function PATCH(request: Request) {
  let body: unknown;
  try {
    body = await request.json();
  } catch {
    return NextResponse.json(
      { error: "Request body must be valid JSON." },
      { status: 400, headers: NO_STORE_HEADERS },
    );
  }
  try {
    const payload = await updateBackendMonitor(
      body as WatchlistMonitorUpdateInput,
    );
    return NextResponse.json(payload, {
      status: 200,
      headers: NO_STORE_HEADERS,
    });
  } catch (error) {
    return watchlistProxyError(error);
  }
}
