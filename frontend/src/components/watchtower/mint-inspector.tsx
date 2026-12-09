"use client";

import { useState, type FormEvent } from "react";

import {
  ActivityIcon,
  InvestigationIcon,
  ShieldAlertIcon,
  TokenIcon,
} from "@/components/dashboard/icons";
import { EmptyState, Panel } from "@/components/dashboard/panel";
import type {
  AuthorityState,
  MintInspectionResponse,
} from "@/lib/api/mint-inspection-types";
import type { ApiErrorResponse } from "@/lib/api/watchtower-types";

const BASE58_MINT = /^[1-9A-HJ-NP-Za-km-z]{32,44}$/;
const dateTime = new Intl.DateTimeFormat("en-US", {
  dateStyle: "medium",
  timeStyle: "short",
});

const authorityStyles = {
  present: "border-amber-400/15 bg-amber-400/[0.05] text-amber-200",
  revoked: "border-emerald-400/15 bg-emerald-400/[0.05] text-emerald-200",
  unknown: "border-slate-500/15 bg-slate-500/[0.05] text-slate-400",
};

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

function formatDate(value: string): string {
  const parsed = new Date(value);
  return Number.isNaN(parsed.getTime()) ? value : dateTime.format(parsed);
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

function AuthorityCard({
  label,
  authority,
}: {
  label: string;
  authority: AuthorityState;
}) {
  const statusLabel =
    authority.status === "present"
      ? "Present"
      : authority.status === "revoked"
        ? "Revoked"
        : "Unknown";

  return (
    <div className="rounded-lg border border-white/[0.06] bg-[#080d16]/75 p-3.5">
      <div className="flex items-center justify-between gap-3">
        <p className="text-[9px] font-semibold uppercase tracking-[0.16em] text-slate-600">
          {label}
        </p>
        <span
          className={`rounded-full border px-2 py-1 text-[9px] font-semibold uppercase tracking-wider ${authorityStyles[authority.status]}`}
        >
          {statusLabel}
        </span>
      </div>
      <p className="mt-2 break-all font-mono text-[11px] text-slate-300">
        {authority.status === "revoked"
          ? "No active authority"
          : (authority.address ?? "Address unavailable")}
      </p>
    </div>
  );
}

function MintResult({ result }: { result: MintInspectionResponse }) {
  return (
    <div className="border-t border-white/[0.07] p-4 sm:p-5">
      <div className="flex flex-col gap-3 rounded-xl border border-cyan-400/10 bg-cyan-400/[0.025] p-4 sm:flex-row sm:items-center sm:justify-between">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="text-sm font-semibold text-white">Mint account</h3>
            <span className="rounded-full border border-cyan-400/15 bg-cyan-400/[0.05] px-2 py-1 text-[9px] font-semibold uppercase tracking-wider text-cyan-300">
              {result.account.token_program}
            </span>
            <span
              className={`rounded-full border px-2 py-1 text-[9px] font-semibold uppercase tracking-wider ${networkStyles[result.source.network]}`}
            >
              {networkLabels[result.source.network]}
            </span>
            <span className="rounded-full border border-white/[0.07] px-2 py-1 text-[9px] font-semibold uppercase tracking-wider text-slate-500">
              Read only
            </span>
          </div>
          <p className="mt-2 break-all font-mono text-[10px] text-slate-600">
            {result.account.address}
          </p>
        </div>
        <span className="shrink-0 font-mono text-[10px] text-slate-600">
          Slot {formatInteger(result.account.slot)}
        </span>
      </div>

      <div className="mt-4 grid gap-3 sm:grid-cols-2">
        <AuthorityCard label="Mint authority" authority={result.mint_authority} />
        <AuthorityCard
          label="Freeze authority"
          authority={result.freeze_authority}
        />
      </div>

      <dl className="mt-3 grid grid-cols-2 gap-2 lg:grid-cols-4">
        {[
          ["Decimals", result.decimals ?? "Unavailable"],
          ["Initialized", result.is_initialized === null ? "Unknown" : result.is_initialized ? "Yes" : "No"],
          ["Raw supply", formatInteger(result.supply_raw)],
          [
            result.is_native_mint ? "Native mint public supply" : "UI supply",
            result.supply_ui ?? "Unavailable",
          ],
        ].map(([label, value]) => (
          <div
            key={String(label)}
            className="rounded-lg border border-white/[0.06] bg-[#080d16]/75 p-3.5"
          >
            <dt className="text-[9px] font-semibold uppercase tracking-[0.16em] text-slate-600">
              {label}
            </dt>
            <dd className="mt-2 break-all font-mono text-sm font-semibold text-slate-200">
              {value}
            </dd>
          </div>
        ))}
      </dl>

      {result.is_native_mint ? (
        <div className="mt-3 rounded-lg border border-amber-400/15 bg-amber-400/[0.035] p-3.5">
          <p className="text-[9px] font-semibold uppercase tracking-[0.16em] text-amber-300">
            Native Mint semantics
          </p>
          <p className="mt-1.5 text-[10px] leading-5 text-slate-500">
            {result.supply_note}
          </p>
        </div>
      ) : null}

      <section className="mt-4">
        <div className="flex items-center gap-2">
          <TokenIcon className="h-4 w-4 text-cyan-300" />
          <h4 className="text-xs font-semibold uppercase tracking-[0.14em] text-slate-400">
            Token-2022 extensions
          </h4>
        </div>
        {result.extensions.length > 0 ? (
          <div className="mt-3 grid gap-2">
            {result.extensions.map((extension) => (
              <article
                key={`${extension.type_id}-${extension.data_length}`}
                className="rounded-lg border border-white/[0.06] bg-[#080d16]/70 p-3.5"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="text-xs font-medium text-slate-300">
                    {extension.name}
                  </p>
                  <span className="font-mono text-[9px] text-slate-600">
                    type {extension.type_id} · {extension.data_length} bytes
                  </span>
                </div>
                {Object.keys(extension.details).length > 0 ? (
                  <dl className="mt-2 space-y-1">
                    {Object.entries(extension.details).map(([key, value]) => (
                      <div
                        key={key}
                        className="flex flex-col gap-1 text-[10px] sm:flex-row sm:justify-between"
                      >
                        <dt className="text-slate-600">{key}</dt>
                        <dd className="break-all font-mono text-slate-400">
                          {String(value)}
                        </dd>
                      </div>
                    ))}
                  </dl>
                ) : (
                  <p className="mt-2 text-[10px] text-slate-600">
                    Extension identified; no safety interpretation applied.
                  </p>
                )}
              </article>
            ))}
          </div>
        ) : (
          <p className="mt-3 rounded-lg border border-white/[0.06] p-4 text-xs text-slate-600">
            {result.account.token_program === "token-2022"
              ? "No Token-2022 extensions were found on this mint."
              : "Legacy SPL Token mints do not use Token-2022 extensions."}
          </p>
        )}
      </section>

      <div className="mt-4 flex items-start gap-2.5 rounded-xl border border-rose-400/10 bg-rose-400/[0.025] px-4 py-3">
        <ShieldAlertIcon className="mt-0.5 h-4 w-4 shrink-0 text-rose-300" />
        <p className="text-[10px] leading-5 text-slate-500">{result.risk_note}</p>
      </div>

      <footer className="mt-4 flex flex-col gap-1 border-t border-white/[0.06] pt-3 text-[9px] uppercase tracking-wider text-slate-600 sm:flex-row sm:justify-between">
        <span>
          Source: {networkLabels[result.source.network]} ·{" "}
          {result.source.rpc_host} · {result.source.commitment}
        </span>
        <span>Inspected {formatDate(result.inspected_at)}</span>
      </footer>
    </div>
  );
}

export function MintInspector() {
  const [mintAddress, setMintAddress] = useState("");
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
          errorPayload.error ??
            errorPayload.detail ??
            "Mint inspection failed.",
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

  return (
    <Panel
      id="watchtower"
      title="On-chain mint inspector"
      description="Read mint state directly from Solana JSON-RPC with no wallet or transaction signing."
      badge={
        <span className="rounded-full border border-cyan-400/15 bg-cyan-400/[0.05] px-2 py-1 text-[9px] font-semibold uppercase tracking-[0.14em] text-cyan-300">
          Read only
        </span>
      }
      action={
        <span className="text-[9px] font-semibold uppercase tracking-[0.14em] text-slate-600">
          Solana RPC
        </span>
      }
    >
      <form
        className="border-b border-white/[0.07] px-4 py-4 sm:px-5"
        onSubmit={handleSubmit}
      >
        <label
          htmlFor="onchain-mint-address"
          className="text-[10px] font-semibold uppercase tracking-[0.16em] text-slate-500"
        >
          Solana token mint
        </label>
        <div className="mt-2 flex flex-col gap-2 sm:flex-row">
          <input
            id="onchain-mint-address"
            type="text"
            value={mintAddress}
            autoComplete="off"
            spellCheck={false}
            placeholder="Enter a base58 mint address"
            aria-invalid={fieldError ? true : undefined}
            aria-describedby={
              fieldError ? "onchain-mint-error" : "onchain-mint-help"
            }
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
            {isLoading ? "Inspecting…" : "Inspect mint"}
          </button>
        </div>
        <p
          id="onchain-mint-help"
          className="mt-2 text-[10px] leading-4 text-slate-600"
        >
          RPC credentials remain on the backend. This operation never modifies
          on-chain state.
        </p>
        {fieldError ? (
          <p
            id="onchain-mint-error"
            role="alert"
            className="mt-2 text-[10px] text-rose-300"
          >
            {fieldError}
          </p>
        ) : null}
      </form>

      <div aria-live="polite" aria-busy={isLoading}>
        {isLoading ? (
          <div className="flex min-h-48 items-center justify-center gap-3 px-6 py-10 text-xs font-medium text-cyan-300">
            <span className="h-4 w-4 animate-spin rounded-full border-2 border-cyan-300/20 border-t-cyan-300" />
            Reading confirmed account state
          </div>
        ) : requestError ? (
          <div
            role="alert"
            className="flex min-h-48 flex-col items-center justify-center px-6 py-10 text-center"
          >
            <ShieldAlertIcon className="h-5 w-5 text-rose-300" />
            <p className="mt-4 text-sm font-medium text-rose-200">
              Inspection failed
            </p>
            <p className="mt-1.5 max-w-md text-xs leading-5 text-slate-500">
              {requestError}
            </p>
          </div>
        ) : result ? (
          <MintResult result={result} />
        ) : (
          <EmptyState
            icon={<ActivityIcon className="h-5 w-5" />}
            title="No mint inspected"
            description="Inspect the confirmed on-chain state of a legacy SPL Token or Token-2022 mint."
          />
        )}
      </div>
    </Panel>
  );
}
