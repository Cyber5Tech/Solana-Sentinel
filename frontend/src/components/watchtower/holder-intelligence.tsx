"use client";

import { useState, type FormEvent } from "react";

import {
  ContextPanel,
  EvidenceNotice,
  MetricCard,
  MetricGrid,
  SectionHeading,
} from "@/components/dashboard/panel";
import { EvidenceAddress } from "@/components/ui/evidence-address";
import type {
  HolderAnalysisResponse,
  OwnerClassification,
} from "@/lib/api/holder-analysis-types";
import type { ApiErrorResponse } from "@/lib/api/watchtower-types";
import { describeApiFailure } from "@/lib/demo-contract.mjs";
import { solanaNetworkLabel } from "@/lib/solana-networks";
import { useSentinelMint } from "@/lib/use-sentinel-mint";

const BASE58_MINT = /^[1-9A-HJ-NP-Za-km-z]{32,44}$/;
const dateTime = new Intl.DateTimeFormat("en-US", {
  dateStyle: "medium",
  timeStyle: "short",
});

function formatPercent(value: string | null): string {
  if (value === null) return "Unavailable";
  const number = Number(value);
  return Number.isFinite(number) ? `${number.toFixed(4)}%` : value;
}

function formatTimestamp(value: string): string {
  const parsed = new Date(value);
  return Number.isNaN(parsed.getTime()) ? value : dateTime.format(parsed);
}

function classificationLabel(value: OwnerClassification): string {
  if (value === "liquidity_pool") return "Liquidity pool";
  if (value === "burn_address") return "Burn address";
  if (value === "program_owned") return "Program owned";
  return "Unknown";
}

export function HolderIntelligence() {
  const [mintAddress, setMintAddress] = useSentinelMint();
  const [fieldError, setFieldError] = useState<string | null>(null);
  const [requestError, setRequestError] = useState<string | null>(null);
  const [result, setResult] = useState<HolderAnalysisResponse | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [sortKey, setSortKey] = useState<"share" | "balance" | "class">(
    "share",
  );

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
          describeApiFailure({
            status: response.status,
            detail: errorPayload.error ?? errorPayload.detail,
            retryAfter: response.headers.get("retry-after"),
            fallback: "Holder analysis failed.",
          }),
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

  const largest = result?.owners[0] ?? null;
  const sortedAccounts = result
    ? [...result.largest_accounts].sort((left, right) => {
        if (sortKey === "class") {
          return classificationLabel(left.classification).localeCompare(
            classificationLabel(right.classification),
          );
        }
        if (sortKey === "balance") {
          try {
            const leftBalance = BigInt(left.balance_raw);
            const rightBalance = BigInt(right.balance_raw);
            return leftBalance === rightBalance
              ? 0
              : leftBalance > rightBalance
                ? -1
                : 1;
          } catch {
            return 0;
          }
        }
        return (
          Number(right.percentage_of_verified_supply ?? -1) -
          Number(left.percentage_of_verified_supply ?? -1)
        );
      })
    : [];

  function sortHeader(
    key: "share" | "balance" | "class",
    label: string,
  ) {
    return (
      <button
        type="button"
        className="inline-flex items-center gap-1 text-left uppercase hover:text-[var(--sentinel-text)]"
        onClick={() => setSortKey(key)}
        aria-pressed={sortKey === key}
      >
        {label}
        {sortKey === key ? <span aria-hidden="true">↓</span> : null}
      </button>
    );
  }

  return (
    <div className="space-y-6">
      <MetricGrid label="Partial sample">
        <MetricCard
          label="Largest owner"
          value={
            largest
              ? formatPercent(largest.percentage_of_verified_supply)
              : "—"
          }
          detail={largest ? classificationLabel(largest.classification) : "No analysis run"}
        />
        <MetricCard
          label="Owners resolved"
          value={result?.coverage.unique_owners_resolved ?? "—"}
          detail={result ? "Unique owners" : "No analysis run"}
        />
        <MetricCard
          label="Unresolved accounts"
          value={result?.coverage.token_accounts_unresolved ?? "—"}
          detail="Evidence gap"
        />
        <MetricCard
          label="Coverage"
          value={result?.coverage.token_accounts_returned ?? "—"}
          detail={result ? `of ${result.coverage.source_limit} account limit` : "Largest accounts only"}
        />
      </MetricGrid>

      <section className="space-y-3">
        <SectionHeading
          title="Mint target"
          description="Analyze the largest RPC-reported token accounts and aggregate known owners."
        />
        <form onSubmit={handleSubmit} className="space-y-2">
          <label
            htmlFor="holder-mint-address"
            className="text-[10px] font-medium uppercase tracking-[0.08em] text-[var(--sentinel-text-muted)]"
          >
            Solana mint address
          </label>
          <div className="flex flex-col gap-2 sm:flex-row">
            <input
              id="holder-mint-address"
              type="text"
              value={mintAddress}
              autoComplete="off"
              spellCheck={false}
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
              disabled={isLoading}
              className="ops-button ops-button-primary shrink-0"
            >
              {isLoading ? "Analyzing…" : "Analyze holders"}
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
            <p className="font-medium text-[var(--sentinel-text)]">Holder analysis failed</p>
            <p className="mt-1">{requestError}</p>
          </div>
        </div>
      ) : null}

      <section className="space-y-3">
        <SectionHeading
          title="Concentration evidence"
          description="Resolved-owner share is computed only from returned accounts."
          action={
            result ? (
              <span className="text-[11px] text-[var(--sentinel-text-secondary)]">
                {solanaNetworkLabel(result.source.network)} · {result.source.rpc_host}
              </span>
            ) : null
          }
        />
        <div className="ops-evidence-layout">
          <div className="ops-data-surface overflow-x-auto">
            <table className="ops-table min-w-[760px]">
              <caption className="sr-only">Largest token accounts returned by Solana RPC</caption>
              <thead>
                <tr>
                  <th scope="col">Level</th>
                  <th scope="col">Owner</th>
                  <th scope="col">Token account</th>
                  <th scope="col">{sortHeader("balance", "Balance")}</th>
                  <th scope="col">{sortHeader("share", "Share")}</th>
                  <th scope="col">{sortHeader("class", "Class")}</th>
                </tr>
              </thead>
              <tbody>
                {isLoading ? (
                  <tr>
                    <td colSpan={6} className="py-10 text-center text-xs text-[var(--sentinel-accent)]">
                      Resolving largest-account owners…
                    </td>
                  </tr>
                ) : sortedAccounts.length ? (
                  sortedAccounts.slice(0, 8).map((account) => (
                    <tr key={account.address}>
                      <td className={`text-[11px] font-semibold uppercase ${
                        account.classification === "unknown"
                          ? "text-[var(--sentinel-warning)]"
                          : "text-[var(--sentinel-info)]"
                      }`}>
                        {account.classification === "unknown" ? "Warning" : "Info"}
                      </td>
                      <td>
                        <EvidenceAddress
                          address={account.owner_address}
                          label="Copy owner address"
                          compact
                        />
                      </td>
                      <td>
                        <EvidenceAddress
                          address={account.address}
                          label="Copy token account"
                          compact
                        />
                      </td>
                      <td className="font-mono text-[11px]">
                        {account.balance_ui ?? account.balance_raw}
                      </td>
                      <td className="font-mono text-[11px]">
                        {formatPercent(account.percentage_of_verified_supply)}
                      </td>
                      <td className="text-[11px] text-[var(--sentinel-text-secondary)]">
                        {classificationLabel(account.classification)}
                      </td>
                    </tr>
                  ))
                ) : (
                  <tr>
                    <td colSpan={6} className="py-10 text-center text-xs text-[var(--sentinel-text-muted)]">
                      No holder analysis has been run.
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
                <dt className="text-xs text-[var(--sentinel-text-secondary)]">Coverage mode</dt>
                <dd className="mt-1 text-[13px]">Largest token accounts only</dd>
              </div>
              <div>
                <dt className="text-xs text-[var(--sentinel-text-secondary)]">Resolved accounts</dt>
                <dd className="mt-1 text-[13px]">
                  {result
                    ? `${result.coverage.token_accounts_resolved} of ${result.coverage.token_accounts_returned}`
                    : "Not evaluated"}
                </dd>
              </div>
              <div>
                <dt className="text-xs text-[var(--sentinel-text-secondary)]">Observed</dt>
                <dd className="mt-1 text-[13px]">
                  {result ? formatTimestamp(result.observed_at) : "No analysis run"}
                </dd>
              </div>
            </dl>
          </ContextPanel>
        </div>
      </section>

      {result ? (
        <details className="ops-data-surface p-4">
          <summary className="cursor-pointer text-xs font-medium text-[var(--sentinel-text)]">
            Aggregated owners and coverage limitations
          </summary>
          <div className="mt-4 grid gap-2 sm:grid-cols-2">
            {result.owners.slice(0, 10).map((owner, index) => (
              <div
                key={owner.owner_address ?? `unresolved-${index}`}
                className="border border-[var(--sentinel-border-subtle)] p-3"
              >
                <EvidenceAddress
                  address={owner.owner_address}
                  label="Copy owner address"
                  compact
                />
                <p className="mt-2 text-[11px] text-[var(--sentinel-text-secondary)]">
                  {owner.token_account_count} accounts · {formatPercent(owner.percentage_of_verified_supply)} · {classificationLabel(owner.classification)}
                </p>
              </div>
            ))}
          </div>
          <p className="mt-4 border-t border-[var(--sentinel-border-subtle)] pt-3 text-[11px] leading-5 text-[var(--sentinel-text-secondary)]">
            {result.coverage.coverage_note}
          </p>
          {result.warnings.length ? (
            <ul className="mt-2 list-disc space-y-1 pl-5 text-[11px] text-[var(--sentinel-warning)]">
              {result.warnings.map((warning) => <li key={warning}>{warning}</li>)}
            </ul>
          ) : null}
        </details>
      ) : null}

      <EvidenceNotice title="Not a complete census">
        Only the largest RPC-returned token accounts are analyzed. Missing
        owners are evidence gaps, not clean results.
      </EvidenceNotice>
    </div>
  );
}
