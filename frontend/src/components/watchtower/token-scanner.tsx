"use client";

import { useState, type FormEvent } from "react";

import {
  ContextPanel,
  EvidenceNotice,
  MetricCard,
  MetricGrid,
  SectionHeading,
} from "@/components/dashboard/panel";
import { useOperatorAuth } from "@/components/auth/operator-gate";
import { EvidenceAddress } from "@/components/ui/evidence-address";
import type { ApiErrorResponse, TokenScanResponse } from "@/lib/api/watchtower-types";
import { describeApiFailure } from "@/lib/demo-contract.mjs";
import { useSentinelMint } from "@/lib/use-sentinel-mint";

const BASE58_MINT = /^[1-9A-HJ-NP-Za-km-z]{32,44}$/;
const compactUsd = new Intl.NumberFormat("en-US", {
  style: "currency",
  currency: "USD",
  notation: "compact",
  maximumFractionDigits: 2,
});
const dateTime = new Intl.DateTimeFormat("en-US", {
  dateStyle: "medium",
  timeStyle: "short",
});

function formatUsd(value: string | null): string {
  if (value === null) return "Unavailable";
  const number = Number(value);
  if (!Number.isFinite(number)) return value;
  if (number !== 0 && Math.abs(number) < 1) {
    return new Intl.NumberFormat("en-US", {
      style: "currency",
      currency: "USD",
      maximumSignificantDigits: 6,
    }).format(number);
  }
  return compactUsd.format(number);
}

function formatNumber(value: string | null): string {
  if (value === null) return "Unavailable";
  const number = Number(value);
  return Number.isFinite(number)
    ? new Intl.NumberFormat("en-US", { maximumFractionDigits: 4 }).format(number)
    : value;
}

function formatTimestamp(value: string | null): string {
  if (!value) return "Not recorded";
  const parsed = new Date(value);
  return Number.isNaN(parsed.getTime()) ? value : dateTime.format(parsed);
}

function turnover(result: TokenScanResponse | null): string {
  if (!result) return "—";
  const volume = Number(result.trading_activity.volume_24h_usd);
  const liquidity = Number(result.liquidity.total_reserve_usd);
  return Number.isFinite(volume) &&
    Number.isFinite(liquidity) &&
    liquidity > 0
    ? `${(volume / liquidity).toFixed(2)}x`
    : "Unavailable";
}

export function TokenScanner() {
  const { authMode } = useOperatorAuth();
  const publicDemo = authMode === "public_demo";
  const [mintAddress, setMintAddress] = useSentinelMint();
  const [fieldError, setFieldError] = useState<string | null>(null);
  const [requestError, setRequestError] = useState<string | null>(null);
  const [result, setResult] = useState<TokenScanResponse | null>(null);
  const [isLoading, setIsLoading] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (publicDemo) {
      setRequestError(
        "Standalone market scans are disabled in public demo mode. Use Detection to include market evidence.",
      );
      return;
    }
    const address = mintAddress.trim();
    if (!address) {
      setFieldError("Enter a Solana token mint address.");
      return;
    }
    if (!BASE58_MINT.test(address)) {
      setFieldError("Enter a valid base58 Solana public key.");
      return;
    }

    setFieldError(null);
    setRequestError(null);
    setResult(null);
    setIsLoading(true);
    try {
      const response = await fetch("/api/backend/watchtower/scan", {
        method: "POST",
        headers: {
          Accept: "application/json",
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ mintAddress: address }),
        cache: "no-store",
      });
      const payload = (await response.json()) as
        | TokenScanResponse
        | ApiErrorResponse;
      if (!response.ok) {
        const errorPayload = payload as ApiErrorResponse;
        throw new Error(
          describeApiFailure({
            status: response.status,
            detail: errorPayload.error ?? errorPayload.detail,
            retryAfter: response.headers.get("retry-after"),
            fallback: "Token scan failed.",
          }),
        );
      }
      setResult(payload as TokenScanResponse);
    } catch (error) {
      setRequestError(
        error instanceof Error ? error.message : "Token scan failed.",
      );
    } finally {
      setIsLoading(false);
    }
  }

  const topPool = result?.top_pools[0] ?? null;
  const rows = result
    ? [
        {
          status: result.liquidity.total_reserve_usd ? "confirmed" : "unavailable",
          label: "Measured liquidity",
          value: formatUsd(result.liquidity.total_reserve_usd),
          detail: "Aggregate requested-token reserve",
        },
        {
          status: result.trading_activity.volume_24h_usd ? "confirmed" : "unavailable",
          label: "Trading turnover",
          value: formatUsd(result.trading_activity.volume_24h_usd),
          detail: `Volume/liquidity ${turnover(result)}`,
        },
        {
          status: topPool ? "active" : "unavailable",
          label: "Pool context",
          value: topPool?.name ?? "No pool returned",
          detail: topPool?.dex_id ?? "CoinGecko Onchain",
        },
      ]
    : [];

  return (
    <div className="space-y-6">
      <MetricGrid label="Market evidence">
        <MetricCard
          label="Price"
          value={result ? formatUsd(result.market.price_usd) : "—"}
          detail={result ? `${result.token.symbol} · USD` : "No scan run"}
        />
        <MetricCard
          label="Liquidity"
          value={result ? formatUsd(result.liquidity.total_reserve_usd) : "—"}
          detail="Aggregate reserve"
        />
        <MetricCard
          label="24h volume"
          value={
            result ? formatUsd(result.trading_activity.volume_24h_usd) : "—"
          }
          detail="CoinGecko Onchain"
        />
        <MetricCard
          label="Top pool"
          value={topPool?.name ?? "—"}
          detail={topPool?.dex_id ?? "No pool returned"}
        />
      </MetricGrid>

      {publicDemo ? (
        <EvidenceNotice title="Public demo scope">
          Standalone market scanning is disabled. Detection performs market
          collection as part of the guided provider workflow.
        </EvidenceNotice>
      ) : null}

      <section className="space-y-3">
        <SectionHeading
          title="Mint target"
          description="Read market observations without connecting a wallet or submitting a transaction."
        />
        <form onSubmit={handleSubmit} className="space-y-2">
          <label
            htmlFor="watchtower-mint-address"
            className="text-[10px] font-medium uppercase tracking-[0.08em] text-[var(--sentinel-text-muted)]"
          >
            Solana mint address
          </label>
          <div className="flex flex-col gap-2 sm:flex-row">
            <input
              id="watchtower-mint-address"
              type="text"
              value={mintAddress}
              autoComplete="off"
              spellCheck={false}
              disabled={publicDemo}
              placeholder="Enter a Mainnet Beta mint address"
              aria-invalid={fieldError ? true : undefined}
              className="ops-input min-w-0 flex-1 font-mono"
              onChange={(event) => {
                setMintAddress(event.target.value);
                if (fieldError) setFieldError(null);
              }}
            />
            <button
              type="submit"
              disabled={isLoading || publicDemo}
              className="ops-button ops-button-primary shrink-0"
            >
              {publicDemo
                ? "Included in Detection"
                : isLoading
                  ? "Running scan…"
                  : "Run scan"}
            </button>
          </div>
          {fieldError ? (
            <p role="alert" className="text-[10px] text-[var(--sentinel-danger)]">
              {fieldError}
            </p>
          ) : null}
        </form>
      </section>

      {requestError ? (
        <div role="alert" className="ops-notice border-[var(--sentinel-danger)] bg-[var(--sentinel-danger-bg)]">
          <div>
            <p className="font-medium text-[var(--sentinel-text)]">Scan failed</p>
            <p className="mt-1">{requestError}</p>
          </div>
        </div>
      ) : null}

      <section className="space-y-3">
        <SectionHeading
          title="Market observations"
          description="Provider values are observations, not proof of safety or manipulation."
          action={
            result ? (
              <span className="text-[11px] text-[var(--sentinel-text-secondary)]">
                {result.token.name} · {result.token.symbol}
              </span>
            ) : null
          }
        />
        <div className="ops-evidence-layout">
          <div className="ops-data-surface overflow-x-auto">
            <table className="ops-table min-w-[640px]">
              <caption className="sr-only">CoinGecko market observations</caption>
              <thead>
                <tr>
                  <th scope="col">Level</th>
                  <th scope="col">Observation</th>
                  <th scope="col">Token</th>
                  <th scope="col">Status</th>
                  <th scope="col" className="text-right">Observed</th>
                </tr>
              </thead>
              <tbody>
                {isLoading ? (
                  <tr>
                    <td colSpan={5} className="py-10 text-center text-xs text-[var(--sentinel-accent)]">
                      Fetching observed market data…
                    </td>
                  </tr>
                ) : rows.length ? (
                  rows.map((row) => (
                    <tr key={row.label}>
                      <td className={`text-[11px] font-semibold uppercase ${
                        row.status === "unavailable"
                          ? "text-[var(--sentinel-warning)]"
                          : "text-[var(--sentinel-info)]"
                      }`}>
                        {row.status === "unavailable" ? "Partial" : "Info"}
                      </td>
                      <td>
                        <p className="font-medium text-[var(--sentinel-text)]">{row.label}</p>
                        <p className="mt-1 text-[11px] text-[var(--sentinel-text-muted)]">{row.value} · {row.detail}</p>
                      </td>
                      <td>
                        <EvidenceAddress
                          address={result?.token.address ?? null}
                          compact
                          label="Copy token mint address"
                        />
                      </td>
                      <td className="text-[11px] text-[var(--sentinel-text-secondary)]">
                        {row.status}
                      </td>
                      <td className="whitespace-nowrap text-right font-mono text-[11px]">
                        {formatTimestamp(result?.fetched_at ?? null)}
                      </td>
                    </tr>
                  ))
                ) : (
                  <tr>
                    <td colSpan={5} className="py-10 text-center text-xs text-[var(--sentinel-text-muted)]">
                      No token has been scanned.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>

          <ContextPanel>
            <p className="text-[10px] font-medium uppercase tracking-[0.08em] text-[var(--sentinel-text-muted)]">
              Context
            </p>
            <dl className="mt-4 space-y-4">
              <div>
                <dt className="text-xs text-[var(--sentinel-text-secondary)]">Top pool</dt>
                <dd className="mt-1 text-[13px]">{topPool?.name ?? "Not available"}</dd>
              </div>
              <div>
                <dt className="text-xs text-[var(--sentinel-text-secondary)]">Top pool total reserve (base + quote)</dt>
                <dd className="mt-1 text-[13px]">{formatUsd(topPool?.reserve_in_usd ?? null)}</dd>
              </div>
              <div>
                <dt className="text-xs text-[var(--sentinel-text-secondary)]">Freshness</dt>
                <dd className="mt-1 text-[13px]">
                  {result ? formatTimestamp(result.fetched_at) : "No scan run"}
                </dd>
              </div>
            </dl>
          </ContextPanel>
        </div>
      </section>

      {result ? (
        <section className="ops-data-surface p-4">
          <SectionHeading
            title="Detailed market record"
            description="Unavailable fields remain null and are never substituted with synthetic values."
          />
          <dl className="mt-4 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            {[
              ["Market cap", formatUsd(result.market.market_cap_usd)],
              ["FDV", formatUsd(result.market.fdv_usd)],
              ["Normalized supply", formatNumber(result.market.normalized_total_supply)],
              ["Volume/liquidity", turnover(result)],
              ["Top pool total reserve (base + quote)", formatUsd(topPool?.reserve_in_usd ?? null)],
              ["Last trade", formatTimestamp(result.trading_activity.last_trade_at)],
              ["Pools returned", String(result.top_pools.length)],
              ["Unavailable fields", String(result.unavailable_fields.length)],
            ].map(([label, value]) => (
              <div key={label}>
                <dt className="text-[10px] uppercase tracking-[0.06em] text-[var(--sentinel-text-muted)]">{label}</dt>
                <dd className="mt-1 break-words font-mono text-xs text-[var(--sentinel-text)]">{value}</dd>
              </div>
            ))}
          </dl>
          {result.unavailable_fields.length ? (
            <details className="mt-4 border-t border-[var(--sentinel-border-subtle)] pt-3">
              <summary className="cursor-pointer text-xs text-[var(--sentinel-warning)]">
                View unavailable fields
              </summary>
              <ul className="mt-2 space-y-1 text-[11px] leading-5 text-[var(--sentinel-text-secondary)]">
                {result.unavailable_fields.map((field) => (
                  <li key={field.field}>
                    <span className="font-mono text-[var(--sentinel-text-tertiary)]">{field.field}</span>
                    {" — "}
                    {field.reason}
                  </li>
                ))}
              </ul>
            </details>
          ) : null}
          <p className="mt-4 border-t border-[var(--sentinel-border-subtle)] pt-3 text-[10px] leading-5 text-[var(--sentinel-text-muted)]">
            Market data by CoinGecko and GeckoTerminal. {result.risk_note}
          </p>
        </section>
      ) : null}

      <EvidenceNotice title="Coverage may be partial">
        Missing market evidence is explicit and never converted into a
        synthetic risk metric.
      </EvidenceNotice>
    </div>
  );
}
