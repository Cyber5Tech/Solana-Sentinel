import { NextResponse } from "next/server";

import {
  listBackendIntelligenceProviders,
} from "@/lib/api/threat-intelligence";
import {
  intelligenceProxyError,
  NO_STORE_HEADERS,
} from "@/lib/api/threat-intelligence-proxy";

export async function GET() {
  try {
    const payload = await listBackendIntelligenceProviders();
    return NextResponse.json(payload, {
      status: 200,
      headers: NO_STORE_HEADERS,
    });
  } catch (error) {
    return intelligenceProxyError(error);
  }
}
