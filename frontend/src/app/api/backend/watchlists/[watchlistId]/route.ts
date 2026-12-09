import { NextResponse } from "next/server";

import type {
  WatchlistTargetFilters,
  WatchlistUpdateInput,
} from "@/lib/api/watchlists-types";
import {
  deleteBackendWatchlist,
  getBackendWatchlist,
  updateBackendWatchlist,
} from "@/lib/api/watchlists";
import {
  NO_STORE_HEADERS,
  watchlistProxyError,
} from "@/lib/api/watchlists-proxy";

export async function GET(
  request: Request,
  { params }: { params: Promise<{ watchlistId: string }> },
) {
  const { watchlistId } = await params;
  const search = new URL(request.url).searchParams;
  const activeValue = search.get("active");
  const filters: WatchlistTargetFilters = {
    target_type:
      (search.get("target_type") as WatchlistTargetFilters["target_type"]) ??
      undefined,
    network:
      (search.get("network") as WatchlistTargetFilters["network"]) ??
      undefined,
    active:
      activeValue === null ? undefined : activeValue === "true",
  };
  try {
    const payload = await getBackendWatchlist(watchlistId, filters);
    return NextResponse.json(payload, {
      status: 200,
      headers: NO_STORE_HEADERS,
    });
  } catch (error) {
    return watchlistProxyError(error);
  }
}

export async function PATCH(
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
    const payload = await updateBackendWatchlist(
      watchlistId,
      body as WatchlistUpdateInput,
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
  { params }: { params: Promise<{ watchlistId: string }> },
) {
  const { watchlistId } = await params;
  try {
    await deleteBackendWatchlist(watchlistId);
    return new Response(null, {
      status: 204,
      headers: NO_STORE_HEADERS,
    });
  } catch (error) {
    return watchlistProxyError(error);
  }
}
