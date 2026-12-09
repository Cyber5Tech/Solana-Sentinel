import { NextResponse } from "next/server";

import { BackendWatchlistError } from "./watchlists";

export const NO_STORE_HEADERS = {
  "Cache-Control": "no-store, no-cache, must-revalidate",
  Pragma: "no-cache",
  Expires: "0",
};

export function watchlistProxyError(error: unknown) {
  console.error("Watchlist proxy failed", {
    status: error instanceof BackendWatchlistError ? error.status : undefined,
  });
  if (error instanceof BackendWatchlistError) {
    const status =
      error.status && [400, 404, 409, 422, 429, 500, 503, 504].includes(error.status)
        ? error.status
        : 502;
    return NextResponse.json(
      { error: error.message },
      { status, headers: NO_STORE_HEADERS },
    );
  }
  return NextResponse.json(
    { error: "Watchlist service is temporarily unavailable." },
    { status: 502, headers: NO_STORE_HEADERS },
  );
}
