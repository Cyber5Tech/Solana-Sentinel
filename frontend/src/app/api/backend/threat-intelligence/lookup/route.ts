import { NextResponse } from "next/server";

import {
  runBackendIntelligenceLookup,
} from "@/lib/api/threat-intelligence";
import {
  intelligenceProxyError,
  NO_STORE_HEADERS,
} from "@/lib/api/threat-intelligence-proxy";
import type { IntelligenceLookupInput } from "@/lib/api/threat-intelligence-types";

export async function POST(request: Request) {
  let body: IntelligenceLookupInput;
  try {
    body = (await request.json()) as IntelligenceLookupInput;
  } catch {
    return NextResponse.json(
      { error: "Request body must be valid JSON." },
      { status: 400, headers: NO_STORE_HEADERS },
    );
  }
  try {
    const payload = await runBackendIntelligenceLookup(body);
    return NextResponse.json(payload, {
      status: 200,
      headers: NO_STORE_HEADERS,
    });
  } catch (error) {
    return intelligenceProxyError(error);
  }
}
