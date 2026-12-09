import { connection, NextResponse } from "next/server";

import {
  analyzeBackendHolders,
  BackendHolderAnalysisError,
} from "@/lib/api/holder-analysis";
import type { ApiErrorResponse } from "@/lib/api/watchtower-types";

const NO_STORE_HEADERS = {
  "Cache-Control": "no-store, no-cache, must-revalidate",
  Pragma: "no-cache",
  Expires: "0",
};
const BASE58_MINT = /^[1-9A-HJ-NP-Za-km-z]{32,44}$/;

function errorResponse(
  status: number,
  message: string,
  retryAfter?: string | null,
) {
  const body: ApiErrorResponse = { error: message };
  const headers = new Headers(NO_STORE_HEADERS);

  if (retryAfter) {
    headers.set("Retry-After", retryAfter);
  }

  return NextResponse.json(body, { status, headers });
}

export async function POST(request: Request) {
  await connection();

  let body: unknown;

  try {
    body = await request.json();
  } catch {
    return errorResponse(400, "Request body must be valid JSON.");
  }

  if (typeof body !== "object" || body === null) {
    return errorResponse(400, "A mint address is required.");
  }

  const mintAddress =
    typeof (body as { mintAddress?: unknown }).mintAddress === "string"
      ? (body as { mintAddress: string }).mintAddress.trim()
      : "";

  if (!BASE58_MINT.test(mintAddress)) {
    return errorResponse(
      422,
      "Enter a valid base58 Solana token mint address.",
    );
  }

  try {
    const result = await analyzeBackendHolders(mintAddress, request.signal);
    return NextResponse.json(result, {
      status: 200,
      headers: NO_STORE_HEADERS,
    });
  } catch (error) {
    if (error instanceof BackendHolderAnalysisError) {
      console.error("Holder analysis proxy failed", {
        code: error.code,
        status: error.status,
        retryAfter: error.retryAfter,
      });

      if (error.status === 429) {
        return errorResponse(429, error.message, error.retryAfter);
      }

      if (error.status && [404, 422, 503, 504].includes(error.status)) {
        return errorResponse(error.status, error.message);
      }

      if (error.code === "timeout") {
        return errorResponse(504, error.message);
      }

      return errorResponse(
        502,
        "Holder analysis is temporarily unavailable.",
      );
    }

    console.error("Holder analysis proxy failed unexpectedly");
    return errorResponse(502, "Holder analysis failed.");
  }
}
