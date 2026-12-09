import { NextResponse } from "next/server";

import { getBackendInvestigation } from "@/lib/api/sentinel";
import {
  NO_STORE_HEADERS,
  sentinelProxyError,
} from "@/lib/api/sentinel-proxy";

export async function GET(
  _request: Request,
  { params }: { params: Promise<{ investigationId: string }> },
) {
  const { investigationId } = await params;
  try {
    const report = await getBackendInvestigation(investigationId);
    return NextResponse.json(report, {
      status: 200,
      headers: NO_STORE_HEADERS,
    });
  } catch (error) {
    return sentinelProxyError(error);
  }
}
