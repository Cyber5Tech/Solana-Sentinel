import { NextResponse } from "next/server";

import { runBackendInvestigation } from "@/lib/api/sentinel";
import {
  NO_STORE_HEADERS,
  sentinelProxyError,
} from "@/lib/api/sentinel-proxy";

const SOURCE_ID = /^[a-f0-9]{32}$/;

export async function POST(request: Request) {
  let body: unknown;
  try {
    body = await request.json();
  } catch {
    return NextResponse.json(
      { error: "Request body must be valid JSON." },
      { status: 400, headers: NO_STORE_HEADERS },
    );
  }

  const alertId =
    typeof body === "object" && body !== null
      ? (body as { alert_id?: unknown }).alert_id
      : undefined;
  const evaluationId =
    typeof body === "object" && body !== null
      ? (body as { evaluation_id?: unknown }).evaluation_id
      : undefined;

  const validAlert = typeof alertId === "string" && SOURCE_ID.test(alertId);
  const validEvaluation =
    typeof evaluationId === "string" && SOURCE_ID.test(evaluationId);
  if (validAlert === validEvaluation) {
    return NextResponse.json(
      { error: "Provide exactly one valid alert or evaluation identifier." },
      { status: 422, headers: NO_STORE_HEADERS },
    );
  }

  try {
    const report = await runBackendInvestigation(
      validAlert
        ? { alert_id: alertId as string }
        : { evaluation_id: evaluationId as string },
    );
    return NextResponse.json(report, {
      status: 201,
      headers: NO_STORE_HEADERS,
    });
  } catch (error) {
    return sentinelProxyError(error);
  }
}
