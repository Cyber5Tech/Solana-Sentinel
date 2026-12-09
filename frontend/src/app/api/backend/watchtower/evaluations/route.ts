import { NextResponse } from "next/server";

import { listBackendEvaluations } from "@/lib/api/alerts";
import {
  alertProxyError,
  NO_STORE_HEADERS,
} from "@/lib/api/alerts-proxy";

export async function GET(request: Request) {
  const search = new URL(request.url).searchParams;
  try {
    const payload = await listBackendEvaluations({
      mint_address: search.get("mint_address") ?? undefined,
      network: search.get("network") ?? undefined,
      overall_status: search.get("overall_status") ?? undefined,
      limit: Number(search.get("limit") ?? 50),
      offset: Number(search.get("offset") ?? 0),
    });
    return NextResponse.json(payload, {
      status: 200,
      headers: NO_STORE_HEADERS,
    });
  } catch (error) {
    return alertProxyError(error);
  }
}
