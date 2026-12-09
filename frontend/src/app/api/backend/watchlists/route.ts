import { NextResponse } from "next/server";

import {
  createBackendWatchlist,
  listBackendWatchlists,
} from "@/lib/api/watchlists";
import {
  NO_STORE_HEADERS,
  watchlistProxyError,
} from "@/lib/api/watchlists-proxy";

export async function GET() {
  try {
    const payload = await listBackendWatchlists();
    return NextResponse.json(payload, {
      status: 200,
      headers: NO_STORE_HEADERS,
    });
  } catch (error) {
    return watchlistProxyError(error);
  }
}

export async function POST(request: Request) {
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
    const payload = await createBackendWatchlist(
      body as { name: string; description?: string },
    );
    return NextResponse.json(payload, {
      status: 201,
      headers: NO_STORE_HEADERS,
    });
  } catch (error) {
    return watchlistProxyError(error);
  }
}
