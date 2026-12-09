import { NextResponse } from "next/server";

import {
  listBackendDueDiligence,
  runBackendDueDiligence,
} from "@/lib/api/sentinel";
import {
  NO_STORE_HEADERS,
  sentinelProxyError,
} from "@/lib/api/sentinel-proxy";

const BASE58 = /^[1-9A-HJ-NP-Za-km-z]{32,44}$/;
const NETWORKS = new Set([
  "devnet",
  "mainnet-beta",
  "testnet",
  "custom",
]);

export async function GET(request: Request) {
  const search = new URL(request.url).searchParams;
  try {
    const payload = await listBackendDueDiligence({
      mint_address: search.get("mint_address") ?? undefined,
      network: search.get("network") ?? undefined,
      limit: Number(search.get("limit") ?? 20),
      offset: Number(search.get("offset") ?? 0),
    });
    return NextResponse.json(payload, {
      status: 200,
      headers: NO_STORE_HEADERS,
    });
  } catch (error) {
    return sentinelProxyError(error);
  }
}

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
  if (typeof body !== "object" || body === null) {
    return NextResponse.json(
      { error: "Request body must be a JSON object." },
      { status: 422, headers: NO_STORE_HEADERS },
    );
  }
  const mintAddress = (body as { mint_address?: unknown }).mint_address;
  const network = (body as { network?: unknown }).network;
  if (
    typeof mintAddress !== "string" ||
    !BASE58.test(mintAddress.trim()) ||
    typeof network !== "string" ||
    !NETWORKS.has(network)
  ) {
    return NextResponse.json(
      { error: "A valid Solana mint and supported network are required." },
      { status: 422, headers: NO_STORE_HEADERS },
    );
  }

  try {
    const report = await runBackendDueDiligence({
      mint_address: mintAddress.trim(),
      network: network as
        | "devnet"
        | "mainnet-beta"
        | "testnet"
        | "custom",
    });
    return NextResponse.json(report, {
      status: 201,
      headers: NO_STORE_HEADERS,
    });
  } catch (error) {
    return sentinelProxyError(error);
  }
}
