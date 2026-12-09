import { connection, NextResponse } from "next/server";

import {
  BackendHealthError,
  fetchBackendHealth,
} from "@/lib/api/client";
import type { BackendHealthErrorResponse } from "@/lib/api/types";

const NO_STORE_HEADERS = {
  "Cache-Control": "no-store, no-cache, must-revalidate",
  Pragma: "no-cache",
  Expires: "0",
};

export async function GET() {
  await connection();

  try {
    const health = await fetchBackendHealth();

    return NextResponse.json(health, {
      status: 200,
      headers: NO_STORE_HEADERS,
    });
  } catch (error) {
    if (error instanceof BackendHealthError) {
      console.error("Backend health proxy failed", {
        code: error.code,
        message: error.message,
        target: error.diagnostic?.target,
        upstreamStatus: error.diagnostic?.upstreamStatus,
        networkCode: error.diagnostic?.networkCode,
      });
    } else {
      console.error("Backend health proxy failed unexpectedly", error);
    }

    const body: BackendHealthErrorResponse = {
      error: "Backend service unavailable.",
    };

    return NextResponse.json(body, {
      status: 502,
      headers: NO_STORE_HEADERS,
    });
  }
}
