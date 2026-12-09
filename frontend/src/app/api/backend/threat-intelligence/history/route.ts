import { NextResponse } from "next/server";

import {
  listBackendIntelligenceHistory,
} from "@/lib/api/threat-intelligence";
import {
  intelligenceProxyError,
  NO_STORE_HEADERS,
} from "@/lib/api/threat-intelligence-proxy";

export async function GET(request: Request) {
  const search = new URL(request.url).searchParams;
  try {
    const payload = await listBackendIntelligenceHistory({
      subject_type: search.get("subject_type") ?? undefined,
      address: search.get("address") ?? undefined,
      status: search.get("status") ?? undefined,
      limit: Number(search.get("limit") ?? 50),
      offset: Number(search.get("offset") ?? 0),
    });
    return NextResponse.json(payload, {
      status: 200,
      headers: NO_STORE_HEADERS,
    });
  } catch (error) {
    return intelligenceProxyError(error);
  }
}
