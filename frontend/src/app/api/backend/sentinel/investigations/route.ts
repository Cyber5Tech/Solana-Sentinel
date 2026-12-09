import { NextResponse } from "next/server";

import { listBackendInvestigations } from "@/lib/api/sentinel";
import {
  NO_STORE_HEADERS,
  sentinelProxyError,
} from "@/lib/api/sentinel-proxy";

export async function GET(request: Request) {
  const search = new URL(request.url).searchParams;
  try {
    const payload = await listBackendInvestigations({
      source_type: search.get("source_type") ?? undefined,
      source_id: search.get("source_id") ?? undefined,
      mint_address: search.get("mint_address") ?? undefined,
      network: search.get("network") ?? undefined,
      limit: Number(search.get("limit") ?? 50),
      offset: Number(search.get("offset") ?? 0),
    });
    return NextResponse.json(payload, {
      status: 200,
      headers: NO_STORE_HEADERS,
    });
  } catch (error) {
    return sentinelProxyError(error);
  }
}
