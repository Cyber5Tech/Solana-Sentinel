import { NextResponse } from "next/server";

import {
  getBackendIntelligenceLookup,
} from "@/lib/api/threat-intelligence";
import {
  intelligenceProxyError,
  NO_STORE_HEADERS,
} from "@/lib/api/threat-intelligence-proxy";

export async function GET(
  _request: Request,
  { params }: { params: Promise<{ lookupId: string }> },
) {
  const { lookupId } = await params;
  try {
    const payload = await getBackendIntelligenceLookup(lookupId);
    return NextResponse.json(payload, {
      status: 200,
      headers: NO_STORE_HEADERS,
    });
  } catch (error) {
    return intelligenceProxyError(error);
  }
}
