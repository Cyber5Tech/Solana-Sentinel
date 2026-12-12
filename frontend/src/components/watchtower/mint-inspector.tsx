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
import type { MintInspectionResponse } from "@/lib/api/mint-inspection-types";
import type { ApiErrorResponse } from "@/lib/api/watchtower-types";
import { describeApiFailure } from "@/lib/demo-contract.mjs";
import { solanaNetworkLabel } from "@/lib/solana-networks";
import { useSentinelMint } from "@/lib/use-sentinel-mint";

const BASE58_MINT = /^[1-9A-HJ-NP-Za-km-z]{32,44}$/;
const dateTime = new Intl.DateTimeFormat("en-US", {
  dateStyle: "medium",
  timeStyle: "short",
});

function formatInteger(value: string | number | null): string {
  if (value === null) return "Unavailable";
  try {
    return BigInt(value).toLocaleString("en-US");
  } catch {
    return String(value);
  }
}

function formatTimestamp(value: string): string {
  const parsed = new Date(value);
  return Number.isNaN(parsed.getTime()) ? value : dateTime.format(parsed);
}

export function MintInspector() {
  const [mintAddress, setMintAddress] = useSentinelMint();
  const [fieldError, setFieldError] = useState<string | null>(null);
  const [requestError, setRequestError] = useState<string | null>(null);
  const [result, setResult] = useState<MintInspectionResponse | null>(null);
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
      const response = await fetch("/api/backend/watchtower/inspect-mint", {
        method: "POST",
        headers: {
          Accept: "application/json",
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ mintAddress: address }),
        cache: "no-store",
      });
      const payload = (await response.json()) as
        | MintInspectionResponse
        | ApiErrorResponse;
      if (!response.ok) {
        const errorPayload = payload as ApiErrorResponse;
        throw new Error(
          describeApiFailure({
            status: response.status,
            detail: errorPayload.error ?? errorPayload.detail,
            retryAfter: response.headers.get("retry-after"),
            fallback: "Mint inspection failed.",
          }),
        );
      }
      setResult(payload as MintInspectionResponse);
    } catch (error) {
      setRequestError(
        error instanceof Error
          ? error.message
          : "Mint inspection failed unexpectedly.",
      );
    } finally {
      setIsLoading(false);
    }
  }

  const authorityRows = result
    ? [
        {
          label: "Mint authority",
          status: result.mint_authority.status,
          address: result.mint_authority.address,
          detail:
            result.mint_authority.status === "present"
              ? "Authority can create additional supply"
              : result.mint_authority.status === "revoked"
                ? "No active authority"
                : "Authority state unavailable",
        },
        {
          label: "Freeze authority",
          status: result.freeze_authority.status,
          address: result.freeze_authority.address,
          detail:
            result.freeze_authority.status === "present"
              ? "Authority can freeze token accounts"
              : result.freeze_authority.status === "revoked"
                ? "No active authority"
                : "Authority state unavailable",
        },
        {
          label: "Account owner",
          status: "confirmed",
          address: result.account.owner_program_id,
          detail: result.account.token_program,
        },
      ]
    : [];

  return (
    <div className="space-y-6">
      <MetricGrid label="Account state">
        <MetricCard
          label="Decimals"
          value={result?.decimals ?? "—"}
          detail={result ? "Precision" : "No inspection run"}
        />
        <MetricCard
          label="Supply"
          value={result ? formatInteger(result.supply_raw) : "—"}
          detail={result ? result.supply_semantics.replaceAll("-", " ") : "Raw supply"}
        />
        <MetricCard
          label="Initialized"
          value={
            result
              ? result.is_initialized === null
                ? "Unknown"
                : result.is_initialized
                  ? "Yes"
                  : "No"
              : "—"
          }
          detail={result ? "Confirmed on Solana RPC" : "Not evaluated"}
        />
        <MetricCard
          label="Extensions"
          value={result ? result.extensions.length : "—"}
          detail={result ? "Token-2022 records" : "Not decoded"}
        />
      </MetricGrid>

      <section className="space-y-3">
        <SectionHeading
          title="Mint target"
          description="Read the confirmed account directly from Solana JSON-RPC."
        />
        <form onSubmit={handleSubmit} className="space-y-2">
          <label
            htmlFor="onchain-mint-address"
            className="text-[10px] font-medium uppercase tracking-[0.08em] text-[var(--sentinel-text-muted)]"
          >
            Solana mint address
          </label>
          <div className="flex flex-col gap-2 sm:flex-row">
            <input
              id="onchain-mint-address"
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
              {isLoading ? "Inspecting…" : "Inspect mint"}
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
            <p className="font-medium text-[var(--sentinel-text)]">Inspection failed</p>
            <p className="mt-1">{requestError}</p>
          </div>
        </div>
      ) : null}

      <section className="space-y-3">
        <SectionHeading
          title="Inspection evidence"
          description="Identity, authorities, account state and source provenance."
          action={
            result ? (
              <EvidenceAddress
                address={result.account.address}
                compact
                label="Copy mint address"
              />
            ) : null
          }
        />
        <div className="ops-evidence-layout">
          <div className="ops-data-surface overflow-x-auto">
            <table className="ops-table min-w-[720px]">
              <caption className="sr-only">Mint inspection evidence</caption>
              <thead>
                <tr>
                  <th scope="col">Level</th>
                  <th scope="col">Check</th>
                  <th scope="col">Value</th>
                  <th scope="col">Status</th>
                  <th scope="col" className="text-right">Observed</th>
                </tr>
              </thead>
              <tbody>
                {isLoading ? (
                  <tr>
                    <td colSpan={5} className="py-10 text-center text-xs text-[var(--sentinel-accent)]">
                      Reading confirmed account state…
                    </td>
                  </tr>
                ) : authorityRows.length ? (
                  authorityRows.map((row) => (
                    <tr key={row.label}>
                      <td className={`text-[11px] font-semibold uppercase ${
                        row.status === "present"
                          ? "text-[var(--sentinel-warning)]"
                          : "text-[var(--sentinel-info)]"
                      }`}>
                        {row.status === "present" ? "Context" : "Info"}
                      </td>
                      <td>
                        <p className="font-medium text-[var(--sentinel-text)]">{row.label}</p>
                        <p className="mt-1 text-[11px] text-[var(--sentinel-text-muted)]">{row.detail}</p>
                      </td>
                      <td>
                        <EvidenceAddress address={row.address} compact />
                      </td>
                      <td className="text-[11px] text-[var(--sentinel-text-secondary)]">
                        {row.status}
                      </td>
                      <td className="whitespace-nowrap text-right font-mono text-[11px]">
                        {formatTimestamp(result!.inspected_at)}
                      </td>
                    </tr>
                  ))
                ) : (
                  <tr>
                    <td colSpan={5} className="py-10 text-center text-xs text-[var(--sentinel-text-muted)]">
                      No mint has been inspected.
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
                <dt className="text-xs text-[var(--sentinel-text-secondary)]">Token program</dt>
                <dd className="mt-1 text-[13px]">{result?.account.token_program ?? "Not inspected"}</dd>
              </div>
              <div>
                <dt className="text-xs text-[var(--sentinel-text-secondary)]">RPC source</dt>
                <dd className="mt-1 text-[13px]">{result?.source.rpc_host ?? "Server-side only"}</dd>
              </div>
              <div>
                <dt className="text-xs text-[var(--sentinel-text-secondary)]">Network</dt>
                <dd className="mt-1 text-[13px]">
                  {result ? solanaNetworkLabel(result.source.network) : "Mainnet Beta"}
                </dd>
              </div>
            </dl>
          </ContextPanel>
        </div>
      </section>

      {result ? (
        <details className="ops-data-surface p-4">
          <summary className="cursor-pointer text-xs font-medium text-[var(--sentinel-text)]">
            Technical account detail and Token-2022 extensions
          </summary>
          <dl className="mt-4 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            {[
              ["UI supply", result.supply_ui ?? "Unavailable"],
              ["Account space", formatInteger(result.account.space)],
              ["Lamports", formatInteger(result.account.lamports)],
              ["Slot", formatInteger(result.account.slot)],
            ].map(([label, value]) => (
              <div key={label}>
                <dt className="text-[10px] uppercase tracking-[0.06em] text-[var(--sentinel-text-muted)]">{label}</dt>
                <dd className="mt-1 break-words font-mono text-xs">{value}</dd>
              </div>
            ))}
          </dl>
          {result.extensions.length ? (
            <div className="mt-4 grid gap-2 border-t border-[var(--sentinel-border-subtle)] pt-4 sm:grid-cols-2">
              {result.extensions.map((extension) => (
                <div key={`${extension.type_id}-${extension.data_length}`} className="border border-[var(--sentinel-border-subtle)] p-3">
                  <p className="text-xs font-medium">{extension.name}</p>
                  <p className="mt-1 font-mono text-[10px] text-[var(--sentinel-text-muted)]">
                    type {extension.type_id} · {extension.data_length} bytes · {extension.decoded ? "decoded" : "decoded unavailable"}
                  </p>
                </div>
              ))}
            </div>
          ) : (
            <p className="mt-4 border-t border-[var(--sentinel-border-subtle)] pt-4 text-xs text-[var(--sentinel-text-muted)]">
              No Token-2022 extensions were returned.
            </p>
          )}
        </details>
      ) : null}

      <EvidenceNotice title="Sanitized metadata">
        RPC credentials and raw RPC paths are never exposed. Historical network
        metadata is labelled where relevant.
      </EvidenceNotice>
    </div>
  );
}
