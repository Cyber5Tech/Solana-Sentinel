import { NextResponse } from "next/server";

import type { AlertFilters } from "@/lib/api/alerts-types";
import { listBackendAlerts } from "@/lib/api/alerts";
import {
  alertProxyError,
  NO_STORE_HEADERS,
} from "@/lib/api/alerts-proxy";

export async function GET(request: Request) {
  const search = new URL(request.url).searchParams;
  const filters: AlertFilters = {
    status:
      (search.get("status") as AlertFilters["status"] | null) ?? undefined,
    network:
      (search.get("network") as AlertFilters["network"] | null) ?? undefined,
    rule_id: search.get("rule_id") ?? undefined,
    limit: Number(search.get("limit") ?? 50),
    offset: Number(search.get("offset") ?? 0),
  };

  try {
    const payload = await listBackendAlerts(filters);
    return NextResponse.json(payload, {
      status: 200,
      headers: NO_STORE_HEADERS,
    });
  } catch (error) {
    return alertProxyError(error);
  }
}
