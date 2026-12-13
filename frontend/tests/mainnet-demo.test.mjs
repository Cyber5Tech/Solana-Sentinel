import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

import {
  buildDemoActionPayload,
  createProviderActionLock,
  describeApiFailure,
} from "../src/lib/demo-contract.mjs";
import {
  getSolanaNetworkLabel,
  getSolanaNetworkRole,
} from "../src/lib/solana-network-core.mjs";

const MAINNET_USDC = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v";

test("Mainnet Beta is the only supported network label", () => {
  assert.equal(getSolanaNetworkLabel("mainnet-beta"), "Mainnet Beta");
  assert.equal(
    getSolanaNetworkRole("mainnet-beta"),
    "Supported production network",
  );
  assert.equal(
    getSolanaNetworkLabel("devnet"),
    "Devnet (historical)",
  );
  assert.equal(
    getSolanaNetworkRole("devnet"),
    "Unsupported historical network",
  );
});

test("guided demo actions use the frontend proxy mintAddress contract", () => {
  assert.deepEqual(buildDemoActionPayload(` ${MAINNET_USDC} `), {
    mintAddress: MAINNET_USDC,
  });
  assert.throws(
    () => buildDemoActionPayload("not-a-mainnet-mint"),
    /configured demo mint is invalid/,
  );
});

test("all guided provider actions share one exclusive lock", () => {
  const lock = createProviderActionLock();
  assert.equal(lock.tryAcquire("inspect-mint"), true);
  assert.equal(lock.activeAction, "inspect-mint");
  assert.equal(lock.tryAcquire("analyze-holders"), false);
  assert.equal(lock.tryAcquire("run-detection"), false);
  lock.release("analyze-holders");
  assert.equal(lock.activeAction, "inspect-mint");
  lock.release("inspect-mint");
  assert.equal(lock.activeAction, null);
  assert.equal(lock.tryAcquire("run-detection"), true);
  lock.clear();
  assert.equal(lock.activeAction, null);
});

test("application and provider rate limits produce distinct guidance", () => {
  const application = describeApiFailure({
    status: 429,
    detail: "Application rate limit exceeded.",
    retryAfter: "12",
    fallback: "Request failed.",
  });
  assert.match(application, /public demo rate limit/i);
  assert.match(application, /12 seconds/);

  const provider = describeApiFailure({
    status: 429,
    detail: "CoinGecko rate limit exceeded. Try again later.",
    retryAfter: "30",
    fallback: "Request failed.",
  });
  assert.match(provider, /upstream data or AI provider rate limit/i);
  assert.match(provider, /30 seconds/);
});

test("guided demo stays within the three provider-action budget", () => {
  const source = readFileSync(
    new URL(
      "../src/components/demo/demo-mode-workspace.tsx",
      import.meta.url,
    ),
    "utf8",
  );
  assert.doesNotMatch(source, /Devnet/i);
  const providerProxies = [
    "/api/backend/watchtower/inspect-mint",
    "/api/backend/watchtower/holders",
    "/api/backend/watchtower/detect",
  ];
  for (const proxy of providerProxies) {
    assert.match(source, new RegExp(proxy.replaceAll("/", "\\/")));
    assert.equal(
      source.split(proxy).length - 1,
      1,
      `${proxy} should have one provider action call site`,
    );
  }
  assert.doesNotMatch(source, /\/api\/backend\/watchtower\/scan/);
  assert.equal(providerProxies.length, 3);
  assert.match(source, /buildDemoActionPayload\(mintAddress\)/);
  assert.match(source, /providerLock\.tryAcquire\(/);
  for (const action of [
    "inspect-mint",
    "analyze-holders",
    "run-detection",
  ]) {
    assert.match(
      source,
      new RegExp(`providerLock\\.release\\("${action}"\\)`),
    );
  }
  assert.match(source, /providerLock\.clear\(\)/);
  assert.match(
    source,
    /mintLoading \|\| holdersLoading \|\| detectionLoading/,
  );
  assert.match(source, /disabled=\{!demoMint \|\| providerBusy\}/);
});

test("public demo disables standalone market scanning in the UI", () => {
  const source = readFileSync(
    new URL(
      "../src/components/watchtower/token-scanner.tsx",
      import.meta.url,
    ),
    "utf8",
  );
  assert.match(source, /useOperatorAuth/);
  assert.match(source, /authMode === "public_demo"/);
  assert.match(source, /disabled=\{publicDemo\}/);
  assert.match(source, /disabled=\{isLoading \|\| publicDemo\}/);
  assert.match(source, /Detection performs market/);
});

test("market reserve labels distinguish aggregate and combined pool reserves", () => {
  const source = readFileSync(
    new URL(
      "../src/components/watchtower/token-scanner.tsx",
      import.meta.url,
    ),
    "utf8",
  );

  assert.match(source, /Aggregate requested-token reserve/);
  assert.match(source, /Top pool total reserve \(base \+ quote\)/);
  assert.doesNotMatch(source, />Pool reserve</);
  assert.doesNotMatch(source, /"Top-pool reserve"/);
});

test("token-scan proxy timeout covers two maximum backend calls", () => {
  const source = readFileSync(
    new URL("../src/lib/api/watchtower.ts", import.meta.url),
    "utf8",
  );
  assert.match(
    source,
    /MAX_BACKEND_COINGECKO_TIMEOUT_SECONDS = 30/,
  );
  assert.match(source, /MAX_SEQUENTIAL_COINGECKO_CALLS = 2/);
  assert.match(source, /SCAN_TIMEOUT_OVERHEAD_MS = 5_000/);
  assert.match(
    source,
    /SCAN_TIMEOUT_MS =\s+MAX_BACKEND_COINGECKO_TIMEOUT_SECONDS \*\s+MAX_SEQUENTIAL_COINGECKO_CALLS \*\s+1_000 \+\s+SCAN_TIMEOUT_OVERHEAD_MS/,
  );
});

test("provider proxies preserve Retry-After and rate-limit guidance", () => {
  const sources = [
    "../src/lib/api/mint-inspection.ts",
    "../src/lib/api/holder-analysis.ts",
    "../src/lib/api/watchtower.ts",
    "../src/lib/api/detection.ts",
    "../src/app/api/backend/watchtower/inspect-mint/route.ts",
    "../src/app/api/backend/watchtower/holders/route.ts",
    "../src/app/api/backend/watchtower/scan/route.ts",
    "../src/app/api/backend/watchtower/detect/route.ts",
  ].map((path) => readFileSync(new URL(path, import.meta.url), "utf8"));

  for (const source of sources) {
    assert.match(source, /retry-after/i);
  }
  assert.match(sources[0], /response\.headers\.get\("retry-after"\)/);
  assert.match(sources[1], /response\.headers\.get\("retry-after"\)/);
  assert.match(sources[4], /headers\.set\("Retry-After"/);
  assert.match(sources[5], /headers\.set\("Retry-After"/);
  assert.match(sources[6], /headers\.set\("Retry-After"/);
  assert.match(sources[7], /headers\.set\("Retry-After"/);
});
