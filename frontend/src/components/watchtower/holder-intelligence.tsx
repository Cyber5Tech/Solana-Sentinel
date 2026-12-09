"use client";

import { useState, type FormEvent } from "react";

import {
  InvestigationIcon,
  ShieldAlertIcon,
  TokenIcon,
  WatchlistIcon,
} from "@/components/dashboard/icons";
import { EmptyState, Panel } from "@/components/dashboard/panel";
import type {
  HolderAnalysisResponse,
  OwnerClassification,
} from "@/lib/api/holder-analysis-types";
import type { ApiErrorResponse } from "@/lib/api/watchtower-types";

const BASE58_MINT = /^[1-9A-HJ-NP-Za-km-z]{32,44}$/;
const dateTime = new Intl.DateTimeFormat("en-US", {
  dateStyle: "medium",
  timeStyle: "short",
});

const networkLabels = {
  devnet: "Devnet",
  "mainnet-beta": "Mainnet Beta",
  testnet: "Testnet",
  custom: "Custom",
} as const;

const networkStyles = {
  devnet: "border-amber-400/20 bg-amber-400/[0.06] text-amber-200",
  "mainnet-beta": "border-rose-400/20 bg-rose-400/[0.06] text-rose-200",
  testnet: "border-cyan-400/20 bg-cyan-400/[0.06] text-cyan-200",
  custom: "border-violet-400/20 bg-violet-400/[0.06] text-violet-200",
} as const;

function formatPercent(value: string | null): string {
  if (value === null) {
    return "Unavailable";
  }
  const number = Number(value);
  return Number.isFinite(number) ? `${number.toFixed(4)}%` : value;
}

function formatInteger(value: string | number | null): string {
  if (value === null) {
    return "Unavailable";
  }
  try {
    return BigInt(value).toLocaleString("en-US");
  } catch {
    return String(value);
  }
}

function formatDate(value: string): string {
  const parsed = new Date(value);
  return Number.isNaN(parsed.getTime()) ? value : dateTime.format(parsed);
}

function classificationLabel(classification: OwnerClassification): string {
  if (classification === "liquidity_pool") return "Liquidity pool";
  if (classification === "burn_address") return "Burn address";
  if (classification === "program_owned") return "Program owned";
  return "Unknown";
}

function HolderResult({ result }: { result: HolderAnalysisResponse }) {
  return (
    <div className="border-t border-white/[0.07] p-4 sm:p-5">
      <div className="rounded-xl border border-amber-400/20 bg-amber-400/[0.04] p-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <ShieldAlertIcon className="h-4 w-4 text-amber-300" />
            <h3 className="text-sm font-semibold text-amber-100">
              Partial holder dataset
            </h3>
            <span
              className={`rounded-full border px-2 py-1 text-[9px] font-semibold uppercase tracking-wider ${networkStyles[result.source.network]}`}
            >
              {networkLabels[result.source.network]}
            </span>
          </div>
          <span className="rounded-full border border-amber-400/20 px-2 py-1 text-[9px] font-semibold uppercase tracking-wider text-amber-200">
            Not comprehensive
          </span>
        </div>
        <p className="mt-2 text-[10px] leading-5 text-slate-400">
          {result.coverage.coverage_note}
        </p>
        <dl className="mt-3 grid grid-cols-2 gap-2 text-[10px] sm:grid-cols-4">
          {[
            ["Accounts returned", result.coverage.token_accounts_returned],
            ["Owners resolved", result.coverage.token_accounts_resolved],
            ["Owners unresolved", result.coverage.token_accounts_unresolved],
            ["Unique owners", result.coverage.unique_owners_resolved],
          ].map(([label, value]) => (
            <div
              key={String(label)}
              className="rounded-lg border border-white/[0.06] bg-[#080d16]/60 p-2.5"
            >
              <dt className="text-slate-600">{label}</dt>
              <dd className="mt-1 font-mono text-sm text-slate-200">{value}</dd>
            </div>
          ))}
        </dl>
      </div>

      <div className="mt-3 flex flex-col gap-3 rounded-xl border border-white/[0.06] bg-[#080d16]/65 p-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <p className="text-[9px] uppercase tracking-[0.16em] text-slate-600">
            Supply denominator
          </p>
          <p className="mt-1 text-xs text-slate-300">
            {formatInteger(result.supply_raw)} raw · {result.supply_ui ?? "Unavailable"} UI
          </p>
          <p className="mt-1 text-[10px] text-slate-600">{result.supply_note}</p>
        </div>
        <span className="rounded-full border border-white/[0.07] px-2.5 py-1 text-[9px] font-semibold uppercase tracking-wider text-slate-500">
          {result.supply_status}
        </span>
      </div>

      <section className="mt-4">
        <div className="flex items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <TokenIcon className="h-4 w-4 text-cyan-300" />
            <h4 className="text-xs font-semibold uppercase tracking-[0.14em] text-slate-400">
              Largest token accounts
            </h4>
          </div>
          <span className="text-[9px] uppercase tracking-wider text-slate-600">
            RPC-provided subset
          </span>
        </div>

        {result.largest_accounts.length > 0 ? (
          <div className="mt-3 overflow-x-auto rounded-xl border border-white/[0.07]">
            <table className="w-full min-w-[780px] text-left text-[10px]">
              <caption className="sr-only">
                Largest token accounts returned by Solana RPC
              </caption>
              <thead className="border-b border-white/[0.07] bg-white/[0.02] text-[9px] uppercase tracking-[0.12em] text-slate-600">
                <tr>
                  <th scope="col" className="px-3 py-3 font-semibold">Token account</th>
                  <th scope="col" className="px-3 py-3 font-semibold">Actual owner</th>
                  <th scope="col" className="px-3 py-3 text-right font-semibold">Balance</th>
                  <th scope="col" className="px-3 py-3 text-right font-semibold">% of supply</th>
                  <th scope="col" className="px-3 py-3 font-semibold">Class</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/[0.05]">
                {result.largest_accounts.map((account) => (
                  <tr key={account.address} className="text-slate-400">
                    <td className="max-w-[240px] break-all px-3 py-3 font-mono text-[9px] text-slate-500">
                      {account.address}
                    </td>
                    <td className="max-w-[240px] break-all px-3 py-3 font-mono text-[9px]">
                      {account.owner_address ?? "Owner unavailable"}
                    </td>
                    <td className="px-3 py-3 text-right font-mono">
                      {account.balance_ui ?? account.balance_raw}
                    </td>
                    <td className="px-3 py-3 text-right font-mono">
                      {formatPercent(account.percentage_of_verified_supply)}
                    </td>
                    <td className="px-3 py-3 text-slate-500">
                      {classificationLabel(account.classification)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="mt-3 rounded-lg border border-white/[0.06] p-4 text-xs text-slate-600">
            No largest token accounts were returned for this mint.
          </p>
        )}
      </section>

      <section className="mt-4">
        <div className="flex items-center gap-2">
          <WatchlistIcon className="h-4 w-4 text-emerald-300" />
          <h4 className="text-xs font-semibold uppercase tracking-[0.14em] text-slate-400">
            Aggregated known owners
          </h4>
        </div>
        {result.owners.length > 0 ? (
          <div className="mt-3 grid gap-2">
            {result.owners.map((owner, index) => (
              <article
                key={owner.owner_address ?? `unresolved-${index}`}
                className="rounded-lg border border-white/[0.06] bg-[#080d16]/70 p-3.5"
              >
                <div className="flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between">
                  <div className="min-w-0">
                    <p className="break-all font-mono text-[10px] text-slate-300">
                      {owner.owner_address ?? "Owner data unavailable"}
                    </p>
                    <p className="mt-1 text-[10px] text-slate-600">
                      {owner.token_account_count} token account
                      {owner.token_account_count === 1 ? "" : "s"} aggregated
                    </p>
                  </div>
                  <div className="flex shrink-0 gap-4 text-right">
                    <div>
                      <p className="text-[9px] uppercase tracking-wider text-slate-600">Balance</p>
                      <p className="mt-1 font-mono text-xs text-slate-300">
                        {owner.balance_ui ?? owner.balance_raw}
                      </p>
                    </div>
                    <div>
                      <p className="text-[9px] uppercase tracking-wider text-slate-600">Share</p>
                      <p className="mt-1 font-mono text-xs text-cyan-300">
                        {formatPercent(owner.percentage_of_verified_supply)}
                      </p>
                    </div>
                  </div>
                </div>
                <p className="mt-2 text-[9px] uppercase tracking-wider text-slate-600">
                  Classification: {classificationLabel(owner.classification)}
                </p>
              </article>
            ))}
          </div>
        ) : (
          <p className="mt-3 text-xs text-slate-600">No owner groups were resolved.</p>
        )}
      </section>

      {result.warnings.length > 0 ? (
        <div className="mt-4 rounded-xl border border-rose-400/10 bg-rose-400/[0.025] p-4">
          <p className="text-[10px] font-semibold uppercase tracking-[0.14em] text-rose-300">
            Partial data warnings
          </p>
          <ul className="mt-2 space-y-1 text-[10px] leading-5 text-slate-500">
            {result.warnings.map((warning) => (
              <li key={warning}>{warning}</li>
            ))}
          </ul>
        </div>
      ) : null}

      <footer className="mt-4 flex flex-col gap-2 border-t border-white/[0.06] pt-3 text-[9px] uppercase tracking-wider text-slate-600 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <p>
            {networkLabels[result.source.network]} · {result.source.rpc_host}
          </p>
          <p className="mt-1">
            Mint slot {formatInteger(result.source_slots.mint_account)} · Largest
            slot {formatInteger(result.source_slots.largest_accounts)} · Owners
            slot {formatInteger(result.source_slots.owner_resolution)}
          </p>
        </div>
        <span>Observed {formatDate(result.observed_at)}</span>
      </footer>
    </div>
  );
}

export function HolderIntelligence() {
  const [mintAddress, setMintAddress] = useState("");
  const [fieldError, setFieldError] = useState<string | null>(null);
  const [requestError, setRequestError] = useState<string | null>(null);
  const [result, setResult] = useState<HolderAnalysisResponse | null>(null);
  const [isLoading, setIsLoading] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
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
      const response = await fetch("/api/backend/watchtower/holders", {
        method: "POST",
        headers: {
          Accept: "application/json",
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ mintAddress: address }),
        cache: "no-store",
      });
      const payload = (await response.json()) as
        | HolderAnalysisResponse
        | ApiErrorResponse;

      if (!response.ok) {
        const errorPayload = payload as ApiErrorResponse;
        throw new Error(
          errorPayload.error ??
            errorPayload.detail ??
            "Holder analysis failed.",
        );
      }
      setResult(payload as HolderAnalysisResponse);
    } catch (error) {
      setRequestError(
        error instanceof Error ? error.message : "Holder analysis failed.",
      );
    } finally {
      setIsLoading(false);
    }
  }

  return (
    <Panel
      id="holder-intelligence"
      title="Holder intelligence"
      description="Analyze the RPC-provided largest token accounts with explicit partial coverage."
      badge={
        <span className="rounded-full border border-amber-400/15 bg-amber-400/[0.05] px-2 py-1 text-[9px] font-semibold uppercase tracking-[0.14em] text-amber-300">
          Partial by design
        </span>
      }
      action={
        <span className="text-[9px] font-semibold uppercase tracking-[0.14em] text-slate-600">
          Owner aggregation
        </span>
      }
    >
      <form className="border-b border-white/[0.07] px-4 py-4 sm:px-5" onSubmit={handleSubmit}>
        <label htmlFor="holder-mint-address" className="text-[10px] font-semibold uppercase tracking-[0.16em] text-slate-500">
          Solana token mint
        </label>
        <div className="mt-2 flex flex-col gap-2 sm:flex-row">
          <input
            id="holder-mint-address"
            type="text"
            value={mintAddress}
            autoComplete="off"
            spellCheck={false}
            placeholder="Enter a base58 mint address"
            aria-invalid={fieldError ? true : undefined}
            aria-describedby={fieldError ? "holder-mint-error" : "holder-mint-help"}
            className="min-w-0 flex-1 rounded-lg border border-white/[0.09] bg-[#060a11] px-3.5 py-2.5 font-mono text-xs text-slate-200 placeholder:text-slate-700 focus:border-cyan-400/40 focus:outline-none"
            onChange={(event) => {
              setMintAddress(event.target.value);
              if (fieldError) setFieldError(null);
            }}
          />
          <button
            type="submit"
            disabled={isLoading}
            className="inline-flex min-h-10 items-center justify-center gap-2 rounded-lg border border-cyan-300/25 bg-cyan-300 px-4 py-2.5 text-xs font-semibold text-slate-950 transition hover:bg-cyan-200 disabled:cursor-wait disabled:opacity-60"
          >
            <InvestigationIcon className="h-4 w-4" />
            {isLoading ? "Analyzing…" : "Analyze holders"}
          </button>
        </div>
        <p id="holder-mint-help" className="mt-2 text-[10px] leading-4 text-slate-600">
          Only the largest accounts returned by RPC are analyzed. This is not a complete
          holder census.
        </p>
        {fieldError ? (
          <p id="holder-mint-error" role="alert" className="mt-2 text-[10px] text-rose-300">
            {fieldError}
          </p>
        ) : null}
      </form>

      <div aria-live="polite" aria-busy={isLoading}>
        {isLoading ? (
          <div className="flex min-h-48 items-center justify-center gap-3 px-6 py-10 text-xs font-medium text-cyan-300">
            <span className="h-4 w-4 animate-spin rounded-full border-2 border-cyan-300/20 border-t-cyan-300" />
            Resolving largest-account owners
          </div>
        ) : requestError ? (
          <div role="alert" className="flex min-h-48 flex-col items-center justify-center px-6 py-10 text-center">
            <ShieldAlertIcon className="h-5 w-5 text-rose-300" />
            <p className="mt-4 text-sm font-medium text-rose-200">Holder analysis failed</p>
            <p className="mt-1.5 max-w-md text-xs leading-5 text-slate-500">{requestError}</p>
          </div>
        ) : result ? (
          <HolderResult result={result} />
        ) : (
          <EmptyState
            icon={<WatchlistIcon className="h-5 w-5" />}
            title="No holder analysis run"
            description="Analyze a mint to view the largest RPC-reported token accounts and aggregate known owners."
          />
        )}
      </div>
    </Panel>
  );
}
