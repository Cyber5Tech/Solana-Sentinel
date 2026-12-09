import { NextResponse } from "next/server";

import { fetchDemoSummary } from "@/lib/api/demo";
import {
  demoProxyError,
  NO_STORE_HEADERS,
} from "@/lib/api/demo-proxy";

export async function GET() {
  try {
    const payload = await fetchDemoSummary();
    return NextResponse.json(payload, {
      status: 200,
      headers: NO_STORE_HEADERS,
    });
  } catch (error) {
    return demoProxyError(error);
  }
}
