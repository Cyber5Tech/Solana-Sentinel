import { NextResponse } from "next/server";

import type { WatchlistTargetCreateInput } from "@/lib/api/watchlists-types";
import { createBackendWatchlistTarget } from "@/lib/api/watchlists";
import {
  NO_STORE_HEADERS,
  watchlistProxyError,
} from "@/lib/api/watchlists-proxy";

export async function POST(
  request: Request,
  { params }: { params: Promise<{ watchlistId: string }> },
) {
  const { watchlistId } = await params;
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
    const payload = await createBackendWatchlistTarget(
      watchlistId,
      body as WatchlistTargetCreateInput,
    );
    return NextResponse.json(payload, {
      status: 201,
      headers: NO_STORE_HEADERS,
    });
  } catch (error) {
    return watchlistProxyError(error);
  }
}
