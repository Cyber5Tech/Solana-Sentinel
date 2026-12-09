import { NextResponse } from "next/server";

import type { WatchlistTargetUpdateInput } from "@/lib/api/watchlists-types";
import {
  deleteBackendWatchlistTarget,
  updateBackendWatchlistTarget,
} from "@/lib/api/watchlists";
import {
  NO_STORE_HEADERS,
  watchlistProxyError,
} from "@/lib/api/watchlists-proxy";

export async function PATCH(
  request: Request,
  {
    params,
  }: { params: Promise<{ watchlistId: string; targetId: string }> },
) {
  const { watchlistId, targetId } = await params;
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
    const payload = await updateBackendWatchlistTarget(
      watchlistId,
      targetId,
      body as WatchlistTargetUpdateInput,
    );
    return NextResponse.json(payload, {
      status: 200,
      headers: NO_STORE_HEADERS,
    });
  } catch (error) {
    return watchlistProxyError(error);
  }
}

export async function DELETE(
  _request: Request,
  {
    params,
  }: { params: Promise<{ watchlistId: string; targetId: string }> },
) {
  const { watchlistId, targetId } = await params;
  try {
    await deleteBackendWatchlistTarget(watchlistId, targetId);
    return new Response(null, {
      status: 204,
      headers: NO_STORE_HEADERS,
    });
  } catch (error) {
    return watchlistProxyError(error);
  }
}
