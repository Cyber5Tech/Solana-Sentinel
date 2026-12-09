import { NextResponse } from "next/server";

import { scanBackendWatchlistTarget } from "@/lib/api/watchlists";
import {
  NO_STORE_HEADERS,
  watchlistProxyError,
} from "@/lib/api/watchlists-proxy";

export async function POST(
  _request: Request,
  { params }: { params: Promise<{ targetId: string }> },
) {
  const { targetId } = await params;
  try {
    const payload = await scanBackendWatchlistTarget(targetId);
    return NextResponse.json(payload, {
      status: 200,
      headers: NO_STORE_HEADERS,
    });
  } catch (error) {
    return watchlistProxyError(error);
  }
}
