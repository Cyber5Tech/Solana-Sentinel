"use client";

import { useState, type FormEvent } from "react";

import {
  ActivityIcon,
  CaseIcon,
  InvestigationIcon,
  ShieldAlertIcon,
  TokenIcon,
} from "@/components/dashboard/icons";
import { EmptyState, Panel } from "@/components/dashboard/panel";
import type {
  ApiErrorResponse,
  TokenScanResponse,
  TopPoolSummary,
} from "@/lib/api/watchtower-types";

const BASE58_MINT = /^[1-9A-HJ-NP-Za-km-z]{32,44}$/;

const compactUsd = new Intl.NumberFormat("en-US", {
  style: "currency",
  currency: "USD",
  notation: "compact",
  maximumFractionDigits: 2,
});

const decimalNumber = new Intl.NumberFormat("en-US", {
  maximumFractionDigits: 4,
});

const dateTime = new Intl.DateTimeFormat("en-US", {
  dateStyle: "medium",
  timeStyle: "short",
});

function formatUsd(value: string | null): string {
  if (value === null) {
    return "Unavailable";
  }

  const number = Number(value);

  if (!Number.isFinite(number)) {
    return value;
  }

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
  if (value === null) {
    return "Unavailable";
  }

  const number = Number(value);
  return Number.isFinite(number) ? decimalNumber.format(number) : value;
}

function formatPercent(value: string | null): string {
  if (value === null) {
    return "Unavailable";
  }

  const number = Number(value);

  if (!Number.isFinite(number)) {
    return value;
  }

  return `${number > 0 ? "+" : ""}${number.toFixed(2)}%`;
}

function formatDate(value: string | null): string {
  if (value === null) {
    return "Unavailable";
  }

  const parsed = new Date(value);
  return Number.isNaN(parsed.getTime()) ? value : dateTime.format(parsed);
}

function formatTurnoverRatio(
  volume: string | null,
  liquidity: string | null,
): string {
  if (volume === null || liquidity === null) return "Unavailable";
  const volumeNumber = Number(volume);
  const liquidityNumber = Number(liquidity);
  if (
    !Number.isFinite(volumeNumber) ||
    !Number.isFinite(liquidityNumber) ||
    liquidityNumber <= 0
  ) {
    return "Unavailable";
  }
  return `${(volumeNumber / liquidityNumber).toFixed(2)}x`;
}

function Observation({
  label,
  value,
  detail,
}: {
  label: string;
  value: string;
  detail?: string;
}) {
  return (
    <div className="rounded-lg border border-white/[0.06] bg-[#080d16]/75 p-3.5">
      <dt className="text-[9px] font-semibold uppercase tracking-[0.16em] text-slate-600">
        {label}
      </dt>
      <dd className="mt-2 font-mono text-sm font-semibold text-slate-200">
        {value}
      </dd>
      {detail ? <p className="mt-1 text-[10px] text-slate-600">{detail}</p> : null}
    </div>
  );
}

function PoolCard({ pool }: { pool: TopPoolSummary }) {
  const transactions = pool.transactions_24h;

  return (
    <article className="rounded-xl border border-white/[0.07] bg-[#080d16]/70 p-4">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <h4 className="text-sm font-semibold text-slate-200">
              {pool.name ?? "Unnamed pool"}
            </h4>
            {pool.dex_id ? (
              <span className="rounded border border-cyan-400/15 bg-cyan-400/[0.05] px-1.5 py-0.5 text-[9px] font-medium text-cyan-300">
                {pool.dex_id}
              </span>
            ) : null}
          </div>
          <p className="mt-1 break-all font-mono text-[10px] text-slate-600">
            {pool.address}
          </p>
        </div>
        <span className="shrink-0 text-[9px] font-semibold uppercase tracking-wider text-slate-600">
          {pool.requested_token_side
            ? `Token is ${pool.requested_token_side}`
            : "Token side unavailable"}
        </span>
      </div>

      <dl className="mt-4 grid grid-cols-2 gap-2 lg:grid-cols-4">
        <Observation label="Reserve" value={formatUsd(pool.reserve_in_usd)} />
        <Observation label="24h volume" value={formatUsd(pool.volume_24h_usd)} />
        <Observation
          label="24h price change"
          value={formatPercent(pool.price_change_24h_percentage)}
        />
        <Observation
          label="24h trades"
          value={
            transactions?.unique_traders === null ||
            transactions?.unique_traders === undefined
              ? "Unavailable"
              : formatNumber(String(transactions.unique_traders))
          }
          detail="Unique wallets in this pool"
        />
      </dl>

      <div className="mt-3 flex flex-wrap gap-x-5 gap-y-1 text-[10px] text-slate-600">
        <span>Created {formatDate(pool.created_at)}</span>
        <span>Last trade {formatDate(pool.last_trade_at)}</span>
        <span>
          Base liquidity {formatUsd(pool.base_token_liquidity_usd)}
        </span>
        <span>
          Quote liquidity {formatUsd(pool.quote_token_liquidity_usd)}
        </span>
      </div>
    </article>
  );
}

function ScanResult({ result }: { result: TokenScanResponse }) {
  return (
    <div className="border-t border-white/[0.07] p-4 sm:p-5">
      <div className="flex flex-col gap-4 rounded-xl border border-emerald-400/10 bg-emerald-400/[0.025] p-4 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex min-w-0 items-center gap-3">
          <span className="grid h-12 w-12 shrink-0 place-items-center rounded-xl border border-cyan-400/15 bg-cyan-400/[0.06] text-lg font-semibold text-cyan-200">
            {result.token.symbol.slice(0, 3)}
          </span>
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <h3 className="text-lg font-semibold text-white">
                {result.token.name}
              </h3>
              <span className="font-mono text-xs text-slate-500">
                {result.token.symbol}
              </span>
            </div>
            <p className="mt-1 break-all font-mono text-[10px] text-slate-600">
              {result.token.address}
            </p>
          </div>
        </div>
        <div className="flex shrink-0 flex-wrap gap-2">
          <span className="rounded-full border border-white/[0.07] bg-white/[0.025] px-2.5 py-1 text-[9px] font-semibold uppercase tracking-wider text-slate-500">
            {result.token.decimals} decimals
          </span>
          <span className="rounded-full border border-cyan-400/15 bg-cyan-400/[0.05] px-2.5 py-1 text-[9px] font-semibold uppercase tracking-wider text-cyan-300">
            Observed facts
          </span>
        </div>
      </div>

      <div className="mt-4 grid gap-4 xl:grid-cols-3">
        <section className="rounded-xl border border-white/[0.06] bg-white/[0.012] p-4">
          <div className="flex items-center gap-2">
            <TokenIcon className="h-4 w-4 text-cyan-300" />
            <h4 className="text-xs font-semibold uppercase tracking-[0.14em] text-slate-400">
              Market
            </h4>
          </div>
          <dl className="mt-3 grid grid-cols-2 gap-2">
            <Observation label="Price" value={formatUsd(result.market.price_usd)} />
            <Observation
              label="Market cap"
              value={formatUsd(result.market.market_cap_usd)}
            />
            <Observation label="FDV" value={formatUsd(result.market.fdv_usd)} />
            <Observation
              label="Supply"
              value={formatNumber(result.market.normalized_total_supply)}
            />
          </dl>
        </section>

        <section className="rounded-xl border border-white/[0.06] bg-white/[0.012] p-4">
          <div className="flex items-center gap-2">
            <CaseIcon className="h-4 w-4 text-emerald-300" />
            <h4 className="text-xs font-semibold uppercase tracking-[0.14em] text-slate-400">
              Liquidity
            </h4>
          </div>
          <dl className="mt-3 grid gap-2">
            <Observation
              label="Aggregate token reserve"
              value={formatUsd(result.liquidity.total_reserve_usd)}
              detail="Requested token reserve across pools"
            />
            <Observation
              label="Top pool combined reserve (base + quote)"
              value={formatUsd(result.top_pools[0]?.reserve_in_usd ?? null)}
            />
          </dl>
        </section>

        <section className="rounded-xl border border-white/[0.06] bg-white/[0.012] p-4">
          <div className="flex items-center gap-2">
            <ActivityIcon className="h-4 w-4 text-amber-300" />
            <h4 className="text-xs font-semibold uppercase tracking-[0.14em] text-slate-400">
              Trading activity
            </h4>
          </div>
          <dl className="mt-3 grid gap-2">
            <Observation
              label="24h volume"
              value={formatUsd(result.trading_activity.volume_24h_usd)}
            />
            <Observation
              label="Last observed trade"
              value={formatDate(result.trading_activity.last_trade_at)}
            />
            <Observation
              label="Volume / liquidity"
              value={formatTurnoverRatio(
                result.trading_activity.volume_24h_usd,
                result.liquidity.total_reserve_usd,
              )}
              detail="24h volume divided by aggregate positive reserve; contextual only"
            />
            <Observation
              label="Historical daily median"
              value={formatUsd(
                result.trading_activity.volume_baseline
                  ?.baseline_volume_24h_usd ?? null,
              )}
              detail={
                result.trading_activity.volume_baseline
                  ? `${result.trading_activity.volume_baseline.observation_count} completed daily observations from top pool ${result.trading_activity.volume_baseline.pool_address.slice(0, 8)}…`
                  : "Historical baseline unavailable"
              }
            />
          </dl>
        </section>
      </div>

      <section className="mt-4">
        <div className="flex items-center justify-between gap-3">
          <h4 className="text-xs font-semibold uppercase tracking-[0.14em] text-slate-400">
            Top pools
          </h4>
          <span className="text-[9px] uppercase tracking-wider text-slate-600">
            Ranked by CoinGecko
          </span>
        </div>
        {result.top_pools.length > 0 ? (
          <div className="mt-3 grid gap-3">
            {result.top_pools.map((pool) => (
              <PoolCard key={pool.address} pool={pool} />
            ))}
          </div>
        ) : (
          <p className="mt-3 rounded-lg border border-white/[0.06] p-4 text-xs text-slate-600">
            CoinGecko did not return top-pool information for this token.
          </p>
        )}
      </section>

      {result.unavailable_fields.length > 0 ? (
        <details className="mt-4 rounded-xl border border-amber-400/10 bg-amber-400/[0.025] p-4">
          <summary className="cursor-pointer text-xs font-medium text-amber-200">
            {result.unavailable_fields.length} unavailable data{" "}
            {result.unavailable_fields.length === 1 ? "field" : "fields"}
          </summary>
          <ul className="mt-3 space-y-2">
            {result.unavailable_fields.map((field) => (
              <li
                key={field.field}
                className="text-[10px] leading-5 text-slate-500"
              >
                <span className="font-mono text-slate-400">{field.field}</span>{" "}
                — {field.reason}
              </li>
            ))}
          </ul>
        </details>
      ) : null}

      <div className="mt-4 rounded-xl border border-rose-400/10 bg-rose-400/[0.025] px-4 py-3">
        <div className="flex items-start gap-2.5">
          <ShieldAlertIcon className="mt-0.5 h-4 w-4 shrink-0 text-rose-300" />
          <p className="text-[10px] leading-5 text-slate-500">
            {result.risk_note}
          </p>
        </div>
      </div>

      <footer className="mt-4 flex flex-col gap-1 border-t border-white/[0.06] pt-3 text-[9px] uppercase tracking-wider text-slate-600 sm:flex-row sm:justify-between">
        <span>
          Source: {result.source.name} · {result.source.network}
        </span>
        <span>Fetched {formatDate(result.fetched_at)}</span>
      </footer>

      <p className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-[9px] text-slate-600">
        <span>
          Market data provided by{" "}
          <a
            href="https://www.coingecko.com"
            target="_blank"
            rel="noopener noreferrer"
            className="text-cyan-300/70 underline decoration-white/10 underline-offset-2 hover:text-cyan-200"
          >
            CoinGecko
          </a>
          .
        </span>
        <span>
          On-chain market data provided by{" "}
          <a
            href="https://www.geckoterminal.com"
            target="_blank"
            rel="noopener noreferrer"
            className="text-cyan-300/70 underline decoration-white/10 underline-offset-2 hover:text-cyan-200"
          >
            GeckoTerminal
          </a>
          .
        </span>
      </p>
    </div>
  );
}

export function TokenScanner() {
  const [mintAddress, setMintAddress] = useState("");
  const [fieldError, setFieldError] = useState<string | null>(null);
  const [requestError, setRequestError] = useState<string | null>(null);
  const [result, setResult] = useState<TokenScanResponse | null>(null);
  const [isLoading, setIsLoading] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const normalizedAddress = mintAddress.trim();

    if (!normalizedAddress) {
      setFieldError("Enter a Solana token mint address.");
      return;
    }

    if (!BASE58_MINT.test(normalizedAddress)) {
      setFieldError(
        "Mint addresses use 32–44 base58 characters and cannot contain spaces.",
      );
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
        body: JSON.stringify({ mintAddress: normalizedAddress }),
        cache: "no-store",
      });
      const payload = (await response.json()) as
        | TokenScanResponse
        | ApiErrorResponse;

      if (!response.ok) {
        const errorPayload = payload as ApiErrorResponse;
        throw new Error(
          errorPayload.error ?? errorPayload.detail ?? "Token scan failed.",
        );
      }

      setResult(payload as TokenScanResponse);
    } catch (error) {
      setRequestError(
        error instanceof Error
          ? error.message
          : "Token scan failed unexpectedly.",
      );
    } finally {
      setIsLoading(false);
    }
  }

  return (
    <Panel
      id="market-scanner"
      title="Token scanner"
      description="Observe CoinGecko Onchain market and liquidity data for a Solana mint."
      badge={
        <span className="rounded-full border border-cyan-400/15 bg-cyan-400/[0.05] px-2 py-1 text-[9px] font-semibold uppercase tracking-[0.14em] text-cyan-300">
          Observed data
        </span>
      }
      action={
        <span className="text-[9px] font-semibold uppercase tracking-[0.14em] text-slate-600">
          CoinGecko Onchain
        </span>
      }
    >
      <form
        className="border-b border-white/[0.07] px-4 py-4 sm:px-5"
        onSubmit={handleSubmit}
      >
        <label
          htmlFor="watchtower-mint-address"
          className="text-[10px] font-semibold uppercase tracking-[0.16em] text-slate-500"
        >
          Solana token mint
        </label>
        <div className="mt-2 flex flex-col gap-2 sm:flex-row">
          <input
            id="watchtower-mint-address"
            type="text"
            value={mintAddress}
            autoComplete="off"
            spellCheck={false}
            placeholder="Enter a base58 mint address"
            aria-invalid={fieldError ? true : undefined}
            aria-describedby={
              fieldError ? "watchtower-mint-error" : "watchtower-mint-help"
            }
            className="min-w-0 flex-1 rounded-lg border border-white/[0.09] bg-[#060a11] px-3.5 py-2.5 font-mono text-xs text-slate-200 placeholder:text-slate-700 focus:border-cyan-400/40 focus:outline-none"
            onChange={(event) => {
              setMintAddress(event.target.value);
              if (fieldError) {
                setFieldError(null);
              }
            }}
          />
          <button
            type="submit"
            disabled={isLoading}
            className="inline-flex min-h-10 items-center justify-center gap-2 rounded-lg border border-cyan-300/25 bg-cyan-300 px-4 py-2.5 text-xs font-semibold text-slate-950 transition hover:bg-cyan-200 disabled:cursor-wait disabled:opacity-60"
          >
            <InvestigationIcon className="h-4 w-4" />
            {isLoading ? "Scanning…" : "Scan token"}
          </button>
        </div>
        <p
          id="watchtower-mint-help"
          className="mt-2 text-[10px] leading-4 text-slate-600"
        >
          CoinGecko credentials stay on the backend. This scanner does not
          connect a wallet, sign transactions, or execute trades.
        </p>
        {fieldError ? (
          <p
            id="watchtower-mint-error"
            role="alert"
            className="mt-2 text-[10px] text-rose-300"
          >
            {fieldError}
          </p>
        ) : null}
      </form>

      <div aria-live="polite" aria-busy={isLoading}>
        {isLoading ? (
          <div className="flex min-h-48 items-center justify-center px-6 py-10">
            <div className="w-full max-w-md">
              <div className="flex items-center justify-center gap-3 text-xs font-medium text-cyan-300">
                <span className="h-4 w-4 animate-spin rounded-full border-2 border-cyan-300/20 border-t-cyan-300" />
                Fetching observed market data
              </div>
              <div className="mt-5 grid grid-cols-3 gap-2">
                {[0, 1, 2].map((item) => (
                  <div
                    key={item}
                    className="h-16 animate-pulse rounded-lg border border-white/[0.05] bg-white/[0.025]"
                  />
                ))}
              </div>
            </div>
          </div>
        ) : requestError ? (
          <div
            role="alert"
            className="flex min-h-48 flex-col items-center justify-center px-6 py-10 text-center"
          >
            <span className="grid h-11 w-11 place-items-center rounded-xl border border-rose-400/15 bg-rose-400/[0.05] text-rose-300">
              <ShieldAlertIcon className="h-5 w-5" />
            </span>
            <p className="mt-4 text-sm font-medium text-rose-200">
              Scan failed
            </p>
            <p className="mt-1.5 max-w-md text-xs leading-5 text-slate-500">
              {requestError}
            </p>
          </div>
        ) : result ? (
          <ScanResult result={result} />
        ) : (
          <EmptyState
            icon={<InvestigationIcon className="h-5 w-5" />}
            title="No token scanned"
            description="Enter a Solana mint address to retrieve observed market, liquidity, trading, and top-pool data from CoinGecko Onchain."
          />
        )}
      </div>
    </Panel>
  );
}
