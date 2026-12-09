import { NextResponse } from "next/server";

import { listBackendTargetEvents } from "@/lib/api/watchlists";
import {
  NO_STORE_HEADERS,
  watchlistProxyError,
} from "@/lib/api/watchlists-proxy";

export async function GET(
  request: Request,
  { params }: { params: Promise<{ targetId: string }> },
) {
  const { targetId } = await params;
  const search = new URL(request.url).searchParams;
  try {
    const payload = await listBackendTargetEvents(
      targetId,
      Number(search.get("limit") ?? 50),
      Number(search.get("offset") ?? 0),
    );
    return NextResponse.json(payload, {
      status: 200,
      headers: NO_STORE_HEADERS,
    });
  } catch (error) {
    return watchlistProxyError(error);
  }
}
