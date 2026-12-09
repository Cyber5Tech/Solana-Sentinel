import { NextResponse } from "next/server";

import type { AlertStatus } from "@/lib/api/alerts-types";
import { updateBackendAlertStatus } from "@/lib/api/alerts";
import {
  alertProxyError,
  NO_STORE_HEADERS,
} from "@/lib/api/alerts-proxy";

const STATUSES: AlertStatus[] = [
  "NEW",
  "ACKNOWLEDGED",
  "INVESTIGATING",
  "RESOLVED",
];

export async function PATCH(
  request: Request,
  { params }: { params: Promise<{ alertId: string }> },
) {
  const { alertId } = await params;
  let body: unknown;
  try {
    body = await request.json();
  } catch {
    return NextResponse.json(
      { error: "Request body must be valid JSON." },
      { status: 400, headers: NO_STORE_HEADERS },
    );
  }

  const status =
    typeof body === "object" && body !== null
      ? (body as { status?: unknown }).status
      : undefined;
  const note =
    typeof body === "object" && body !== null
      ? (body as { note?: unknown }).note
      : undefined;

  if (
    typeof status !== "string" ||
    !STATUSES.includes(status as AlertStatus)
  ) {
    return NextResponse.json(
      { error: "Choose a valid alert status." },
      { status: 422, headers: NO_STORE_HEADERS },
    );
  }
  if (
    note !== undefined &&
    (typeof note !== "string" || note.length > 500)
  ) {
    return NextResponse.json(
      { error: "Status note must be 500 characters or fewer." },
      { status: 422, headers: NO_STORE_HEADERS },
    );
  }

  try {
    const payload = await updateBackendAlertStatus(
      alertId,
      status as AlertStatus,
      note,
    );
    return NextResponse.json(payload, {
      status: 200,
      headers: NO_STORE_HEADERS,
    });
  } catch (error) {
    return alertProxyError(error);
  }
}
