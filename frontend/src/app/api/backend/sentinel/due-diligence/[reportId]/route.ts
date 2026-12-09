import { NextResponse } from "next/server";

import { getBackendDueDiligence } from "@/lib/api/sentinel";
import {
  NO_STORE_HEADERS,
  sentinelProxyError,
} from "@/lib/api/sentinel-proxy";

export async function GET(
  _request: Request,
  { params }: { params: Promise<{ reportId: string }> },
) {
  const { reportId } = await params;
  if (!/^[a-f0-9]{32}$/.test(reportId)) {
    return NextResponse.json(
      { error: "Invalid due-diligence report identifier." },
      { status: 422, headers: NO_STORE_HEADERS },
    );
  }
  try {
    const report = await getBackendDueDiligence(reportId);
    return NextResponse.json(report, {
      status: 200,
      headers: NO_STORE_HEADERS,
    });
  } catch (error) {
    return sentinelProxyError(error);
  }
}
