"use client";

import { useEffect, useState, type FormEvent } from "react";

import {
  CaseIcon,
  IntelligenceIcon,
  RefreshIcon,
  ShieldAlertIcon,
  TokenIcon,
} from "@/components/dashboard/icons";
import { EmptyState, Panel } from "@/components/dashboard/panel";
import type {
  IntelligenceHistoryListResponse,
  IntelligenceHistorySummary,
  IntelligenceLookupDetailResponse,
  IntelligenceLookupStatus,
  IntelligenceProviderStatus,
  IntelligenceProvidersResponse,
  IntelligenceSeverity,
  IntelligenceSubjectType,
  ProviderIntelligenceResult,
  ThreatIntelligenceLookupResponse,
} from "@/lib/api/threat-intelligence-types";

const BASE58_ALPHABET =
  "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz";
const BASE58_INDEX = new Map(
  Array.from(BASE58_ALPHABET).map((character, index) => [
    character,
    BigInt(index),
  ]),
);
const HISTORY_PAGE_SIZE = 5;

const statusStyles: Record<IntelligenceLookupStatus, string> = {
  complete: "border-emerald-400/20 bg-emerald-400/[0.05] text-emerald-300",
  partial: "border-amber-400/20 bg-amber-400/[0.05] text-amber-300",
  unavailable: "border-rose-400/20 bg-rose-400/[0.05] text-rose-300",
};

const severityStyles: Record<IntelligenceSeverity, string> = {
  critical: "text-rose-300",
  high: "text-orange-300",
  medium: "text-amber-300",
  low: "text-cyan-300",
  info: "text-slate-300",
};

const providerStatusStyles: Record<
  IntelligenceProviderStatus["live_status"],
  string
> = {
  operational: "border-emerald-400/20 bg-emerald-400/[0.05] text-emerald-300",
  degraded: "border-rose-400/20 bg-rose-400/[0.05] text-rose-300",
  configured_unverified:
    "border-amber-400/20 bg-amber-400/[0.05] text-amber-300",
  unconfigured: "border-slate-500/20 bg-white/[0.025] text-slate-500",
};

function formatTimestamp(value: string | null) {
  return value ? new Date(value).toLocaleString() : "Not recorded";
}

async function responsePayload<T>(response: Response): Promise<T> {
  const payload = (await response.json()) as T & {
    detail?: string;
    error?: string;
  };
  if (!response.ok) {
    throw new Error(
      payload.error ?? payload.detail ?? "Intelligence request failed.",
    );
  }
  return payload;
}

function isSolanaAddress(value: string): boolean {
  const address = value.trim();
  if (address.length < 32 || address.length > 44) return false;
  let decoded = BigInt(0);
  for (const character of address) {
    const digit = BASE58_INDEX.get(character);
    if (digit === undefined) return false;
    decoded = decoded * BigInt(58) + digit;
  }
  let byteLength = 0;
  let remaining = decoded;
  while (remaining > 0) {
    remaining >>= BigInt(8);
    byteLength += 1;
  }
  const leadingZeroes = address.length - address.replace(/^1+/, "").length;
  return leadingZeroes + byteLength === 32;
}

function StatusPill({ status }: { status: IntelligenceLookupStatus }) {
  return (
    <span
      className={`rounded-full border px-2 py-1 text-[9px] font-semibold uppercase tracking-wider ${statusStyles[status]}`}
    >
      {status}
    </span>
  );
}

function ProviderSummary({ provider }: { provider: IntelligenceProviderStatus }) {
  return (
    <div className="rounded-xl border border-white/[0.07] bg-white/[0.015] p-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="text-sm font-semibold text-slate-200">
            {provider.provider_name}
          </p>
          <p className="mt-1 text-[10px] leading-4 text-slate-400">
            External security intelligence · Mainnet Beta
          </p>
        </div>
        <span
          className={`rounded-full border px-2 py-1 text-[9px] font-semibold uppercase tracking-wider ${providerStatusStyles[provider.live_status]}`}
        >
          {provider.live_status.replaceAll("_", " ")}
        </span>
      </div>
      <dl className="mt-3 grid gap-2 text-[10px] sm:grid-cols-2 lg:grid-cols-3">
        <div>
          <dt className="uppercase tracking-wider text-slate-500">
            Configuration
          </dt>
          <dd className="mt-1 text-slate-200">
            {provider.configured
              ? provider.enabled
                ? "Credentials loaded"
                : "Credentials loaded / disabled"
              : "Credentials missing"}
          </dd>
        </div>
        <div>
          <dt className="uppercase tracking-wider text-slate-500">
            Authentication
          </dt>
          <dd className="mt-1 text-slate-200">
            {provider.authentication_mode === "app_credentials"
              ? "App key + secret"
              : provider.authentication_mode === "access_token"
                ? "Access token"
                : "Not configured"}
          </dd>
        </div>
        <div>
          <dt className="uppercase tracking-wider text-slate-500">
            Live availability
          </dt>
          <dd className="mt-1">
            <span
              className={`rounded-full border px-2 py-1 text-[9px] font-semibold uppercase tracking-wider ${providerStatusStyles[provider.live_status]}`}
            >
              {provider.live_status.replaceAll("_", " ")}
            </span>
          </dd>
        </div>
        <div>
          <dt className="uppercase tracking-wider text-slate-500">
            Last success
          </dt>
          <dd className="mt-1 text-slate-300">
            {formatTimestamp(provider.last_success_at)}
          </dd>
        </div>
        <div>
          <dt className="uppercase tracking-wider text-slate-500">
            Last failure
          </dt>
          <dd className="mt-1 text-slate-300">
            {formatTimestamp(provider.last_failure_at)}
          </dd>
        </div>
      </dl>
      {provider.last_provider_code ? (
        <p className="mt-3 rounded-lg border border-rose-400/10 bg-rose-400/[0.025] px-3 py-2 text-[10px] leading-5 text-rose-200/90">
          Last provider error: {provider.last_provider_code} ·{" "}
          {provider.last_provider_message ?? "No sanitized message returned."}
        </p>
      ) : null}
      {provider.known_limitations.length > 0 ? (
        <ul className="mt-3 list-disc space-y-1 pl-4 text-[10px] leading-5 text-amber-100/80">
          {provider.known_limitations.map((limitation) => (
            <li key={limitation}>{limitation}</li>
          ))}
        </ul>
      ) : null}
    </div>
  );
}

function CoverageSection({ provider }: { provider: ProviderIntelligenceResult }) {
  return (
    <div className="grid gap-3 lg:grid-cols-2">
      <details className="rounded-lg border border-white/[0.06] bg-black/10">
        <summary className="cursor-pointer px-3 py-2.5 text-[10px] font-semibold uppercase tracking-wider text-slate-400">
          Checked fields · {provider.coverage.checked_fields.length}
        </summary>
        <div className="flex flex-wrap gap-1.5 border-t border-white/[0.05] p-3">
          {provider.coverage.checked_fields.length > 0 ? (
            provider.coverage.checked_fields.map((field) => (
              <span
                key={field}
                className="rounded border border-emerald-400/10 bg-emerald-400/[0.025] px-2 py-1 font-mono text-[9px] text-emerald-300/85"
              >
                {field}
              </span>
            ))
          ) : (
            <p className="text-[10px] text-slate-400">None reported.</p>
          )}
        </div>
      </details>
      <details className="rounded-lg border border-white/[0.06] bg-black/10">
        <summary className="cursor-pointer px-3 py-2.5 text-[10px] font-semibold uppercase tracking-wider text-slate-400">
          Unavailable fields · {provider.coverage.unavailable_fields.length}
        </summary>
        <div className="flex flex-wrap gap-1.5 border-t border-white/[0.05] p-3">
          {provider.coverage.unavailable_fields.length > 0 ? (
            provider.coverage.unavailable_fields.map((field) => (
              <span
                key={field}
                className="rounded border border-amber-400/10 bg-amber-400/[0.025] px-2 py-1 font-mono text-[9px] text-amber-300/85"
              >
                {field}
              </span>
            ))
          ) : (
            <p className="text-[10px] text-slate-400">
              No unavailable expected fields were reported.
            </p>
          )}
        </div>
      </details>
    </div>
  );
}

function NoLookupState() {
  const sections = [
    {
      title: "Identity",
      description:
        "Mint or wallet address, subject type and the Mainnet Beta network.",
    },
    {
      title: "Provider evidence",
      description:
        "Provider status, retrieval time, severity when supplied, and explicit third-party claim labels.",
    },
    {
      title: "Coverage",
      description:
        "Checked fields, unavailable fields, warnings and limitations that qualify the evidence.",
    },
    {
      title: "Traceability",
      description:
        "Provider attribution, source pointers, response hash and an immutable lookup reference.",
    },
  ];

  return (
    <div className="border-t border-white/[0.07] p-4 sm:p-5">
      <div className="rounded-xl border border-cyan-400/10 bg-cyan-400/[0.02] p-4 sm:p-5">
        <div className="flex items-start gap-3">
          <span className="grid h-10 w-10 shrink-0 place-items-center rounded-lg border border-cyan-400/15 bg-cyan-400/[0.05] text-cyan-300">
            <IntelligenceIcon className="h-5 w-5" />
          </span>
          <div>
            <h3 className="text-sm font-semibold text-slate-100">
              Evidence report structure
            </h3>
            <p className="mt-1 max-w-2xl text-[11px] leading-5 text-slate-400">
              A lookup returns provider-attributed observations only. It does
              not create a safe or malicious verdict and does not modify
              Watchtower alerts.
            </p>
          </div>
        </div>
        <div className="mt-4 grid gap-2 sm:grid-cols-2">
          {sections.map((section, index) => (
            <div
              key={section.title}
              className="rounded-lg border border-white/[0.06] bg-[#080d16]/70 p-3"
            >
              <p className="text-[9px] font-semibold uppercase tracking-[0.14em] text-cyan-300/70">
                0{index + 1} · {section.title}
              </p>
              <p className="mt-1.5 text-[10px] leading-5 text-slate-400">
                {section.description}
              </p>
            </div>
          ))}
        </div>
        <p className="mt-3 text-[10px] leading-5 text-slate-500">
          Provider findings are claims supplied by an external source. Absence
          of findings is not proof that the subject is safe.
        </p>
      </div>
    </div>
  );
}

function LookupResult({ result }: { result: ThreatIntelligenceLookupResponse }) {
  return (
    <div className="space-y-4 border-t border-white/[0.07] p-4 sm:p-5">
      <div className="flex flex-col gap-3 rounded-xl border border-cyan-400/10 bg-cyan-400/[0.025] p-4 lg:flex-row lg:items-start lg:justify-between">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <StatusPill status={result.status} />
            <span className="rounded-full border border-amber-400/15 bg-amber-400/[0.04] px-2 py-1 text-[9px] font-semibold uppercase tracking-wider text-amber-300">
              Third-party claims
            </span>
            <span className="rounded-full border border-rose-400/15 bg-rose-400/[0.04] px-2 py-1 text-[9px] font-semibold uppercase tracking-wider text-rose-200">
              Mainnet Beta
            </span>
          </div>
          <p className="mt-3 break-all font-mono text-xs text-slate-300">
            {result.subject.address}
          </p>
          <p className="mt-1 text-[10px] uppercase tracking-wider text-slate-400">
            {result.subject.subject_type} · lookup {result.lookup_id}
          </p>
        </div>
        <div className="text-left text-[10px] leading-5 text-slate-400 lg:text-right">
          <p>Requested {formatTimestamp(result.requested_at)}</p>
          <p className="mt-1">Completed {formatTimestamp(result.completed_at)}</p>
          <p className="mt-1 text-slate-400">
            No automatic security verdict
          </p>
        </div>
      </div>

      <div className="rounded-lg border border-amber-400/10 bg-amber-400/[0.02] px-3 py-2.5 text-[10px] leading-5 text-amber-100/85">
        External findings are provider claims. Missing findings do not prove
        that this address or token is safe.
      </div>

      {result.providers.map((provider) => (
        <section
          key={provider.provider.provider_id}
          className="rounded-xl border border-white/[0.07]"
        >
          <header className="flex flex-wrap items-center justify-between gap-2 border-b border-white/[0.06] px-4 py-3">
            <div>
              <p className="text-sm font-semibold text-slate-200">
                {provider.provider.provider_name}
              </p>
              <p className="mt-1 text-[10px] text-slate-400">
                Retrieved {formatTimestamp(provider.retrieved_at)} · freshness{" "}
                {provider.freshness}
              </p>
            </div>
            <StatusPill status={provider.status} />
          </header>

          <div className="space-y-3 p-4">
            {provider.findings.length === 0 ? (
              <div className="rounded-lg border border-white/[0.06] px-3 py-4 text-[11px] leading-5 text-slate-400">
                No provider findings were returned. This is not a safe-result
                verdict.
              </div>
            ) : (
              <div className="grid gap-2 xl:grid-cols-2">
                {provider.findings.map((finding, index) => (
                  <article
                    key={`${finding.code}-${index}`}
                    className="rounded-lg border border-white/[0.06] bg-white/[0.015] p-3"
                  >
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <div className="min-w-0">
                        <p className="text-xs font-medium text-slate-300">
                          {finding.label}
                        </p>
                        <p className="mt-1 font-mono text-[9px] text-cyan-300/80">
                          {finding.code}
                        </p>
                      </div>
                      <span
                        className={`text-[9px] font-semibold uppercase tracking-wider ${
                          finding.severity
                            ? severityStyles[finding.severity]
                            : "text-slate-400"
                        }`}
                      >
                        {finding.severity ?? "severity unspecified"}
                      </span>
                    </div>
                    <p className="mt-2 text-[11px] leading-5 text-slate-400">
                      {finding.description}
                    </p>
                    <p className="mt-2 break-all font-mono text-[9px] text-slate-500">
                      Source: {finding.source_pointer}
                    </p>
                    <details className="mt-2">
                      <summary className="cursor-pointer text-[9px] uppercase tracking-wider text-slate-500">
                        Provider value
                      </summary>
                      <pre className="mt-1 max-h-40 overflow-auto rounded border border-white/[0.05] bg-black/20 p-2 text-[9px] text-slate-400">
                        {JSON.stringify(finding.value, null, 2)}
                      </pre>
                    </details>
                  </article>
                ))}
              </div>
            )}

            <CoverageSection provider={provider} />

            {provider.warnings.length > 0 ? (
              <div>
                <p className="text-[10px] font-semibold uppercase tracking-wider text-amber-300/80">
                  Warnings
                </p>
                <ul className="mt-1 list-disc space-y-1 pl-4 text-[10px] leading-5 text-amber-100/80">
                  {provider.warnings.map((warning) => (
                    <li key={warning}>{warning}</li>
                  ))}
                </ul>
              </div>
            ) : null}

            {provider.coverage.limitations.length > 0 ? (
              <div>
                <p className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">
                  Limitations
                </p>
                <ul className="mt-1 list-disc space-y-1 pl-4 text-[10px] leading-5 text-slate-400">
                  {provider.coverage.limitations.map((limitation) => (
                    <li key={limitation}>{limitation}</li>
                  ))}
                </ul>
              </div>
            ) : null}

            <div className="flex flex-wrap items-center justify-between gap-2 border-t border-white/[0.05] pt-3 text-[10px] text-slate-500">
              <span className="break-all">
                Response hash{" "}
                <span className="font-mono">
                  {provider.response_hash.slice(0, 16)}…
                </span>
                {provider.source_record_id
                  ? ` · source record ${provider.source_record_id}`
                  : ""}
              </span>
              <span className="flex gap-3">
                <a
                  href={provider.provider.attribution_url}
                  target="_blank"
                  rel="noreferrer"
                  className="text-cyan-300/70 hover:text-cyan-200"
                >
                  Provider attribution
                </a>
                <a
                  href={provider.provider.documentation_url}
                  target="_blank"
                  rel="noreferrer"
                  className="text-slate-500 hover:text-slate-300"
                >
                  Documentation
                </a>
              </span>
            </div>
          </div>
        </section>
      ))}
    </div>
  );
}

function HistoryRow({
  item,
  onOpen,
}: {
  item: IntelligenceHistorySummary;
  onOpen: () => void;
}) {
  return (
    <button
      type="button"
      onClick={onOpen}
      className="w-full rounded-lg border border-white/[0.06] bg-white/[0.012] p-3 text-left transition hover:border-cyan-400/15 hover:bg-cyan-400/[0.025]"
    >
      <div className="flex items-start justify-between gap-2">
        <span className="rounded border border-white/[0.06] px-1.5 py-0.5 text-[9px] uppercase tracking-wider text-slate-400">
          {item.subject_type}
        </span>
        <StatusPill status={item.status} />
      </div>
      <p className="mt-2 truncate font-mono text-[10px] text-slate-300">
        {item.subject_address}
      </p>
      <div className="mt-2 flex items-center justify-between gap-2 text-[9px] text-slate-400">
        <span>{formatTimestamp(item.requested_at)}</span>
        <span>
          {item.findings_count} finding{item.findings_count === 1 ? "" : "s"}
        </span>
      </div>
      {item.provider_code ? (
        <p className="mt-2 text-[9px] leading-4 text-rose-200/85">
          {item.provider_code} ·{" "}
          {item.provider_message ?? "No sanitized provider message."}
        </p>
      ) : null}
    </button>
  );
}

export function ThreatIntelligenceWorkspace() {
  const [provider, setProvider] = useState<IntelligenceProviderStatus | null>(
    null,
  );
  const [providerLoading, setProviderLoading] = useState(true);
  const [providerError, setProviderError] = useState<string | null>(null);
  const [history, setHistory] = useState<IntelligenceHistoryListResponse | null>(
    null,
  );
  const [historyError, setHistoryError] = useState<string | null>(null);
  const [historyLoading, setHistoryLoading] = useState(true);
  const [historyPage, setHistoryPage] = useState(0);
  const [selectedLoading, setSelectedLoading] = useState(false);
  const [subjectType, setSubjectType] =
    useState<IntelligenceSubjectType>("mint");
  const [address, setAddress] = useState("");
  const [validationError, setValidationError] = useState<string | null>(null);
  const [lookupLoading, setLookupLoading] = useState(false);
  const [lookupError, setLookupError] = useState<string | null>(null);
  const [lookup, setLookup] =
    useState<ThreatIntelligenceLookupResponse | null>(null);
  const [refreshToken, setRefreshToken] = useState(0);

  useEffect(() => {
    let cancelled = false;
    async function loadProvider() {
      setProviderLoading(true);
      setProviderError(null);
      try {
        const response = await fetch(
          "/api/backend/threat-intelligence/providers",
          { cache: "no-store" },
        );
        const payload = await responsePayload<IntelligenceProvidersResponse>(
          response,
        );
        if (!cancelled) setProvider(payload.items[0] ?? null);
      } catch (error) {
        if (!cancelled) {
          setProviderError(
            error instanceof Error
              ? error.message
              : "Provider status is unavailable.",
          );
        }
      } finally {
        if (!cancelled) setProviderLoading(false);
      }
    }
    void loadProvider();
    return () => {
      cancelled = true;
    };
  }, [refreshToken]);

  useEffect(() => {
    let cancelled = false;
    async function loadHistory() {
      setHistoryLoading(true);
      setHistoryError(null);
      try {
        const response = await fetch(
          `/api/backend/threat-intelligence/history?limit=${HISTORY_PAGE_SIZE}&offset=${historyPage * HISTORY_PAGE_SIZE}`,
          { cache: "no-store" },
        );
        const payload = await responsePayload<IntelligenceHistoryListResponse>(
          response,
        );
        if (!cancelled) setHistory(payload);
      } catch (error) {
        if (!cancelled) {
          setHistoryError(
            error instanceof Error
              ? error.message
              : "Lookup history is unavailable.",
          );
        }
      } finally {
        if (!cancelled) setHistoryLoading(false);
      }
    }
    void loadHistory();
    return () => {
      cancelled = true;
    };
  }, [historyPage, refreshToken]);

  async function submitLookup(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setValidationError(null);
    setLookupError(null);
    if (!isSolanaAddress(address)) {
      setValidationError(
        "Enter a valid 32-byte Solana address in base58 format.",
      );
      return;
    }
    setLookupLoading(true);
    setLookup(null);
    try {
      const response = await fetch(
        "/api/backend/threat-intelligence/lookup",
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            subject_type: subjectType,
            address: address.trim(),
            network: "mainnet-beta",
          }),
        },
      );
      const payload = await responsePayload<ThreatIntelligenceLookupResponse>(
        response,
      );
      setLookup(payload);
      setHistoryPage(0);
      setRefreshToken((value) => value + 1);
    } catch (error) {
      setLookupError(
        error instanceof Error
          ? error.message
          : "Threat intelligence lookup failed.",
      );
      setHistoryPage(0);
      setRefreshToken((value) => value + 1);
    } finally {
      setLookupLoading(false);
    }
  }

  async function openHistory(item: IntelligenceHistorySummary) {
    setSelectedLoading(true);
    setLookupError(null);
    try {
      const response = await fetch(
        `/api/backend/threat-intelligence/history/${item.lookup_id}`,
        { cache: "no-store" },
      );
      const payload = await responsePayload<IntelligenceLookupDetailResponse>(
        response,
      );
      if (payload.result) {
        setLookup(payload.result);
      } else {
        setLookup(null);
        const providerCode = payload.error?.provider_code ?? "unknown";
        const providerMessage =
          payload.error?.provider_message ?? "No sanitized provider message.";
        setLookupError(
          `Lookup unavailable · provider code ${providerCode} · ${providerMessage}`,
        );
      }
    } catch (error) {
      setLookupError(
        error instanceof Error
          ? error.message
          : "Historical lookup could not be loaded.",
      );
    } finally {
      setSelectedLoading(false);
    }
  }

  const historyTotalPages = Math.max(
    1,
    Math.ceil((history?.total ?? 0) / HISTORY_PAGE_SIZE),
  );

  return (
    <div className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_340px]">
      <Panel
        title="External intelligence lookup"
        description="Query provider-attributed claims for Solana mints and wallets. Watchtower evidence remains the deterministic source of truth."
        badge={
          <span className="rounded-full border border-violet-400/15 bg-violet-400/[0.04] px-2 py-1 text-[9px] font-semibold uppercase tracking-wider text-violet-300">
            Mainnet Beta only
          </span>
        }
        action={
          <button
            type="button"
            onClick={() => setRefreshToken((value) => value + 1)}
            className="inline-flex items-center gap-1.5 rounded-lg border border-white/[0.08] px-2.5 py-1.5 text-[9px] font-medium uppercase tracking-wider text-slate-500 hover:text-slate-300"
          >
            <RefreshIcon className="h-3.5 w-3.5" />
            Refresh
          </button>
        }
      >
        <div className="border-b border-white/[0.07] p-4 sm:p-5">
          {providerLoading ? (
            <div
              aria-live="polite"
              className="flex min-h-32 items-center justify-center gap-3 rounded-xl border border-white/[0.06] bg-[#080d16]/70 text-xs text-cyan-300"
            >
              <span className="h-4 w-4 animate-spin rounded-full border-2 border-cyan-300/20 border-t-cyan-300" />
              Reading provider configuration and availability
            </div>
          ) : provider ? (
            <ProviderSummary provider={provider} />
          ) : null}
          {providerError ? (
            <p role="alert" className="mt-3 text-xs text-rose-300">
              {providerError}
            </p>
          ) : null}
        </div>

        <form
          onSubmit={submitLookup}
          className="border-b border-white/[0.07] p-4 sm:p-5"
        >
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() => setSubjectType("mint")}
              className={`inline-flex items-center gap-2 rounded-lg border px-3 py-2 text-[10px] font-semibold uppercase tracking-wider ${
                subjectType === "mint"
                  ? "border-cyan-400/20 bg-cyan-400/[0.07] text-cyan-200"
                  : "border-white/[0.07] text-slate-500"
              }`}
            >
              <TokenIcon className="h-3.5 w-3.5" />
              Token mint
            </button>
            <button
              type="button"
              onClick={() => setSubjectType("wallet")}
              className={`inline-flex items-center gap-2 rounded-lg border px-3 py-2 text-[10px] font-semibold uppercase tracking-wider ${
                subjectType === "wallet"
                  ? "border-cyan-400/20 bg-cyan-400/[0.07] text-cyan-200"
                  : "border-white/[0.07] text-slate-500"
              }`}
            >
              <IntelligenceIcon className="h-3.5 w-3.5" />
              Wallet
            </button>
          </div>

          <label className="mt-4 block text-[10px] font-semibold uppercase tracking-wider text-slate-500">
            Solana address
            <input
              value={address}
              required
              minLength={32}
              maxLength={44}
              spellCheck={false}
              onChange={(event) => {
                setAddress(event.target.value);
                setValidationError(null);
              }}
              placeholder="Base58 Solana mint or wallet address"
              className="mt-1.5 w-full rounded-lg border border-white/[0.08] bg-[#060a11] px-3 py-2.5 font-mono text-xs font-normal tracking-normal text-slate-200 placeholder:text-slate-700 focus:border-cyan-400/40 focus:outline-none"
            />
          </label>

          <div className="mt-3 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex flex-wrap items-center gap-2 text-[10px] leading-5 text-slate-400">
              <span className="rounded border border-rose-400/15 bg-rose-400/[0.04] px-2 py-1 font-semibold uppercase tracking-wider text-rose-200">
                Mainnet Beta
              </span>
              Provider calls are read-only and create no alerts.
            </div>
            <button
              type="submit"
              disabled={lookupLoading}
              className="rounded-lg border border-violet-300/20 bg-violet-300 px-4 py-2.5 text-xs font-semibold text-slate-950 hover:bg-violet-200 disabled:cursor-wait disabled:opacity-50"
            >
              {lookupLoading ? "Querying provider…" : "Run intelligence lookup"}
            </button>
          </div>
          {validationError ? (
            <p role="alert" className="mt-2 text-[10px] text-rose-300">
              {validationError}
            </p>
          ) : null}
        </form>

        {lookupLoading || selectedLoading ? (
          <div className="flex min-h-44 items-center justify-center gap-3 px-5 py-10 text-xs text-cyan-300">
            <span className="h-4 w-4 animate-spin rounded-full border-2 border-cyan-300/20 border-t-cyan-300" />
            {lookupLoading
              ? "Authenticating and requesting provider intelligence"
              : "Loading historical lookup"}
          </div>
        ) : lookupError ? (
          <div
            role="alert"
            className="flex min-h-44 flex-col items-center justify-center px-6 py-10 text-center"
          >
            <ShieldAlertIcon className="h-5 w-5 text-rose-300" />
            <p className="mt-3 text-sm font-medium text-rose-200">
              Intelligence unavailable
            </p>
            <p className="mt-1 max-w-2xl text-xs leading-5 text-slate-300">
              {lookupError}
            </p>
            <p className="mt-2 text-[10px] leading-5 text-slate-400">
              No security verdict was created. The failed attempt is retained
              in lookup history when persistence succeeds.
            </p>
          </div>
        ) : lookup ? (
          <LookupResult result={lookup} />
        ) : (
          <NoLookupState />
        )}
      </Panel>

      <Panel
        title="Lookup history"
        description="Immutable normalized provider observations."
        badge={
          history ? (
            <span className="rounded-full border border-white/[0.07] px-2 py-1 text-[9px] text-slate-500">
              {history.total}
            </span>
          ) : null
        }
      >
        {historyLoading ? (
          <p className="px-4 py-8 text-xs text-cyan-300">Loading history…</p>
        ) : historyError ? (
          <p role="alert" className="px-4 py-8 text-xs text-rose-300">
            {historyError}
          </p>
        ) : history && history.items.length > 0 ? (
          <>
            <div className="space-y-2 p-3">
              {history.items.map((item) => (
                <HistoryRow
                  key={item.lookup_id}
                  item={item}
                  onOpen={() => void openHistory(item)}
                />
              ))}
            </div>
            <nav
              aria-label="Lookup history pagination"
              className="flex items-center justify-between gap-2 border-t border-white/[0.06] px-3 py-3 text-[9px] text-slate-400"
            >
              <button
                type="button"
                onClick={() =>
                  setHistoryPage((page) => Math.max(0, page - 1))
                }
                disabled={historyPage === 0 || historyLoading}
                className="rounded border border-white/[0.07] px-2 py-1.5 uppercase tracking-wider text-slate-400 hover:text-slate-200 disabled:cursor-not-allowed disabled:opacity-35"
              >
                Previous
              </button>
              <span className="text-center">
                Page {historyPage + 1} of {historyTotalPages} · {history.total}{" "}
                record{history.total === 1 ? "" : "s"}
              </span>
              <button
                type="button"
                onClick={() =>
                  setHistoryPage((page) =>
                    Math.min(historyTotalPages - 1, page + 1),
                  )
                }
                disabled={
                  historyPage + 1 >= historyTotalPages || historyLoading
                }
                className="rounded border border-white/[0.07] px-2 py-1.5 uppercase tracking-wider text-slate-400 hover:text-slate-200 disabled:cursor-not-allowed disabled:opacity-35"
              >
                Next
              </button>
            </nav>
          </>
        ) : (
          <EmptyState
            icon={<CaseIcon className="h-5 w-5" />}
            title="No intelligence history"
            description="Completed and failed provider lookups will appear here."
          />
        )}
      </Panel>
    </div>
  );
}
