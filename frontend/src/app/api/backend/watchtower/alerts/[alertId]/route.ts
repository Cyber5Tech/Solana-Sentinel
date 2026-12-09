import { NextResponse } from "next/server";

import { getBackendAlert } from "@/lib/api/alerts";
import {
  alertProxyError,
  NO_STORE_HEADERS,
} from "@/lib/api/alerts-proxy";

export async function GET(
  _request: Request,
  { params }: { params: Promise<{ alertId: string }> },
) {
  const { alertId } = await params;
  try {
    const payload = await getBackendAlert(alertId);
    return NextResponse.json(payload, {
      status: 200,
      headers: NO_STORE_HEADERS,
    });
  } catch (error) {
    return alertProxyError(error);
  }
}
