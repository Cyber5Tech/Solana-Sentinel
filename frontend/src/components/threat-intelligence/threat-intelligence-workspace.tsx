"use client";

import { useEffect, useState, type FormEvent } from "react";

import {
  IntelligenceIcon,
  RefreshIcon,
  ShieldAlertIcon,
} from "@/components/dashboard/icons";
import {
  EmptyState,
  MetricCard,
  MetricGrid,
  Panel,
} from "@/components/dashboard/panel";
import type {
  IntelligenceHistoryListResponse,
  IntelligenceHistorySummary,
  IntelligenceLookupDetailResponse,
  IntelligenceLookupStatus,
  IntelligenceSeverity,
  ProviderIntelligenceResult,
} from "@/lib/api/threat-intelligence-types";

const HISTORY_PAGE_SIZE = 6;

type Filters = {
  subjectType: "" | "mint" | "wallet";
  address: string;
  status: "" | IntelligenceLookupStatus;
};

const EMPTY_FILTERS: Filters = {
  subjectType: "",
  address: "",
  status: "",
};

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
      payload.error ?? payload.detail ?? "Historical intelligence request failed.",
    );
  }
  return payload;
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

function HistoryRow({
  item,
  selected,
  onSelect,
}: {
  item: IntelligenceHistorySummary;
  selected: boolean;
  onSelect: () => void;
}) {
  return (
    <button
      type="button"
      onClick={onSelect}
      className={`w-full rounded-xl border p-4 text-left transition ${
        selected
          ? "border-cyan-400/25 bg-cyan-400/[0.045]"
          : "border-white/[0.07] bg-white/[0.012] hover:border-white/[0.12]"
      }`}
    >
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="truncate text-xs font-semibold text-slate-200">
            {item.provider_name}
          </p>
          <p className="mt-1 break-all font-mono text-[9px] text-slate-500">
            {item.subject_address}
          </p>
        </div>
        <StatusPill status={item.status} />
      </div>
      <div className="mt-3 grid grid-cols-2 gap-2 text-[9px] text-slate-500">
        <span className="uppercase tracking-wider">{item.subject_type}</span>
        <span className="text-right">
          {item.findings_count} provider findings
        </span>
        <span className="col-span-2">
          Requested {formatTimestamp(item.requested_at)}
        </span>
      </div>
    </button>
  );
}

function ProviderObservation({
  provider,
}: {
  provider: ProviderIntelligenceResult;
}) {
  return (
    <section className="rounded-xl border border-white/[0.07]">
      <header className="flex flex-wrap items-start justify-between gap-3 border-b border-white/[0.06] px-4 py-3">
        <div>
          <p className="text-sm font-semibold text-slate-200">
            {provider.provider.provider_name}
          </p>
          <p className="mt-1 text-[10px] text-slate-500">
            Retrieved {formatTimestamp(provider.retrieved_at)} · freshness{" "}
            {provider.freshness}
          </p>
          <p className="mt-1 text-[10px] text-slate-500">
            Provider observed{" "}
            {formatTimestamp(provider.provider_observed_at)}
          </p>
        </div>
        <StatusPill status={provider.status} />
      </header>

      <div className="space-y-3 p-4">
        <div className="rounded-lg border border-amber-400/10 bg-amber-400/[0.02] px-3 py-2.5 text-[10px] leading-5 text-amber-100/80">
          These are historical third-party claims. Missing findings do not prove
          that a token or address is safe.
        </div>

        <div className="flex flex-wrap gap-x-4 gap-y-2 text-[10px]">
          <a
            href={provider.provider.attribution_url}
            target="_blank"
            rel="noreferrer"
            className="text-cyan-300 hover:text-cyan-200"
          >
            Provider attribution
          </a>
          <a
            href={provider.provider.documentation_url}
            target="_blank"
            rel="noreferrer"
            className="text-slate-400 hover:text-slate-300"
          >
            Provider documentation
          </a>
          <span className="font-mono text-slate-500">
            Response {provider.response_hash.slice(0, 12)}…
          </span>
        </div>

        {provider.provider_risk_score !== null ? (
          <div className="rounded-lg border border-cyan-400/10 bg-cyan-400/[0.02] px-3 py-2.5 text-[10px] leading-5 text-slate-400">
            Provider risk score:{" "}
            <strong className="text-slate-200">
              {provider.provider_risk_score}
            </strong>
            {provider.risk_score_scale
              ? ` (${provider.risk_score_scale})`
              : ""}
            . This is the stored provider assessment, not a Sentinel verdict.
          </div>
        ) : null}

        {provider.findings.length === 0 ? (
          <div className="rounded-lg border border-white/[0.06] px-3 py-4 text-[11px] leading-5 text-slate-500">
            No provider findings were stored. This is not a safe-result verdict.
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
                <p className="mt-2 font-mono text-[9px] text-slate-500">
                  {finding.category} · {finding.source_pointer}
                </p>
                <details className="mt-2">
                  <summary className="cursor-pointer text-[9px] uppercase tracking-wider text-slate-500">
                    Stored provider value
                  </summary>
                  <pre className="mt-1 max-h-44 overflow-auto rounded border border-white/[0.05] bg-black/20 p-2 text-[9px] text-slate-400">
                    {JSON.stringify(finding.value, null, 2)}
                  </pre>
                </details>
              </article>
            ))}
          </div>
        )}

        {provider.coverage.limitations.length ? (
          <div>
            <p className="text-[9px] font-semibold uppercase tracking-wider text-slate-500">
              Stored coverage limitations
            </p>
            <ul className="mt-2 list-disc space-y-1 pl-4 text-[10px] leading-5 text-slate-400">
              {provider.coverage.limitations.map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ul>
          </div>
        ) : null}

        {provider.warnings.length ? (
          <div>
            <p className="text-[9px] font-semibold uppercase tracking-wider text-slate-500">
              Provider warnings
            </p>
            <ul className="mt-2 list-disc space-y-1 pl-4 text-[10px] leading-5 text-amber-100/75">
              {provider.warnings.map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ul>
          </div>
        ) : null}
      </div>
    </section>
  );
}

function ObservationDetail({
  detail,
}: {
  detail: IntelligenceLookupDetailResponse | null;
}) {
  const summary = detail?.summary;

  return (
    <Panel
      title="Historical observation"
      description="Immutable provider-neutral evidence retained in SQLite."
      badge={
        summary ? <StatusPill status={summary.status} /> : undefined
      }
    >
      {!summary ? (
        <EmptyState
          icon={<IntelligenceIcon className="h-5 w-5" />}
          title="Select an observation"
          description="Choose a stored record to inspect its attribution, timestamps, findings and coverage."
        />
      ) : (
        <div className="space-y-4 p-4">
          <div className="grid gap-3 text-[10px] sm:grid-cols-2">
            <div>
              <p className="uppercase tracking-wider text-slate-600">
                Provider
              </p>
              <p className="mt-1 text-slate-300">{summary.provider_name}</p>
            </div>
            <div>
              <p className="uppercase tracking-wider text-slate-600">
                Subject
              </p>
              <p className="mt-1 break-all font-mono text-slate-300">
                {summary.subject_address}
              </p>
            </div>
            <div>
              <p className="uppercase tracking-wider text-slate-600">
                Requested
              </p>
              <p className="mt-1 text-slate-300">
                {formatTimestamp(summary.requested_at)}
              </p>
            </div>
            <div>
              <p className="uppercase tracking-wider text-slate-600">
                Completed
              </p>
              <p className="mt-1 text-slate-300">
                {formatTimestamp(summary.completed_at)}
              </p>
            </div>
          </div>

          {detail.error ? (
            <div className="rounded-lg border border-rose-400/15 bg-rose-400/[0.025] px-3 py-3 text-[10px] leading-5 text-rose-100/80">
              Stored failure: {detail.error.code}
              {detail.error.provider_code
                ? ` · provider code ${detail.error.provider_code}`
                : ""}
              {detail.error.provider_message
                ? ` · ${detail.error.provider_message}`
                : ""}
            </div>
          ) : null}

          {detail.result?.providers.length ? (
            detail.result.providers.map((provider) => (
              <ProviderObservation
                key={provider.provider.provider_id}
                provider={provider}
              />
            ))
          ) : (
            <div className="rounded-lg border border-white/[0.06] px-3 py-4 text-[11px] leading-5 text-slate-500">
              No normalized provider result was stored. This is unavailable
              evidence, not a clean result.
            </div>
          )}
        </div>
      )}
    </Panel>
  );
}

export function ThreatIntelligenceWorkspace() {
  const [draftFilters, setDraftFilters] = useState<Filters>(EMPTY_FILTERS);
  const [filters, setFilters] = useState<Filters>(EMPTY_FILTERS);
  const [historyPage, setHistoryPage] = useState(0);
  const [history, setHistory] =
    useState<IntelligenceHistoryListResponse | null>(null);
  const [historyLoading, setHistoryLoading] = useState(true);
  const [historyError, setHistoryError] = useState<string | null>(null);
  const [refreshToken, setRefreshToken] = useState(0);
  const [selectedLookupId, setSelectedLookupId] = useState<string | null>(null);
  const [selected, setSelected] =
    useState<IntelligenceLookupDetailResponse | null>(null);
  const [selectedLoading, setSelectedLoading] = useState(false);
  const [selectedError, setSelectedError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;

    const query = new URLSearchParams({
      limit: String(HISTORY_PAGE_SIZE),
      offset: String(historyPage * HISTORY_PAGE_SIZE),
    });
    if (filters.subjectType) query.set("subject_type", filters.subjectType);
    if (filters.address.trim()) query.set("address", filters.address.trim());
    if (filters.status) query.set("status", filters.status);

    void fetch(`/api/backend/threat-intelligence/history?${query}`, {
      cache: "no-store",
    })
      .then((response) =>
        responsePayload<IntelligenceHistoryListResponse>(response),
      )
      .then((payload) => {
        if (!cancelled) setHistory(payload);
      })
      .catch((error) => {
        if (!cancelled) {
          setHistory(null);
          setHistoryError(
            error instanceof Error
              ? error.message
              : "Historical observations could not be loaded.",
          );
        }
      })
      .finally(() => {
        if (!cancelled) setHistoryLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [filters, historyPage, refreshToken]);

  useEffect(() => {
    if (!selectedLookupId) {
      return;
    }

    let cancelled = false;
    void fetch(
      `/api/backend/threat-intelligence/history/${encodeURIComponent(selectedLookupId)}`,
      { cache: "no-store" },
    )
      .then((response) =>
        responsePayload<IntelligenceLookupDetailResponse>(response),
      )
      .then((payload) => {
        if (!cancelled) setSelected(payload);
      })
      .catch((error) => {
        if (!cancelled) {
          setSelected(null);
          setSelectedError(
            error instanceof Error
              ? error.message
              : "Historical observation could not be loaded.",
          );
        }
      })
      .finally(() => {
        if (!cancelled) setSelectedLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [selectedLookupId]);

  function applyFilters(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setHistoryLoading(true);
    setHistoryError(null);
    setHistoryPage(0);
    setFilters({
      subjectType: draftFilters.subjectType,
      address: draftFilters.address.trim(),
      status: draftFilters.status,
    });
    setRefreshToken((value) => value + 1);
    setSelectedLookupId(null);
    setSelected(null);
    setSelectedError(null);
    setSelectedLoading(false);
  }

  function resetFilters() {
    setHistoryLoading(true);
    setHistoryError(null);
    setDraftFilters(EMPTY_FILTERS);
    setFilters(EMPTY_FILTERS);
    setHistoryPage(0);
    setSelectedLookupId(null);
    setSelected(null);
    setSelectedError(null);
    setSelectedLoading(false);
    setRefreshToken((value) => value + 1);
  }

  function selectObservation(lookupId: string) {
    setSelectedLookupId(lookupId);
    setSelected(null);
    setSelectedError(null);
    setSelectedLoading(true);
  }

  function refreshHistory() {
    setHistoryLoading(true);
    setHistoryError(null);
    setRefreshToken((value) => value + 1);
  }

  function changeHistoryPage(nextPage: number) {
    setHistoryLoading(true);
    setHistoryError(null);
    setHistoryPage(nextPage);
  }

  const totalPages = Math.max(
    1,
    Math.ceil((history?.total ?? 0) / HISTORY_PAGE_SIZE),
  );
  const providerCount = new Set(
    (history?.items ?? []).map((item) => item.provider_id),
  ).size;
  const partialCount = (history?.items ?? []).filter(
    (item) => item.status === "partial",
  ).length;

  return (
    <div className="space-y-5">
      <MetricGrid label="Third-party claims">
        <MetricCard
          label="Providers"
          value="0 active"
          detail={`${providerCount} historical`}
        />
        <MetricCard
          label="Records"
          value={history?.total ?? "—"}
          detail="Read-only"
        />
        <MetricCard
          label="Partial"
          value={historyLoading ? "—" : partialCount}
          detail="Coverage"
        />
        <MetricCard
          label="Verdicts"
          value="None"
          detail="No automatic verdict"
        />
      </MetricGrid>

      <div className="ops-notice">
        <div>
        This workspace is read only. No live token-security provider
        integration is active; historical observations remain available with
        their original attribution and provenance.
        </div>
      </div>

      <Panel
        title="Historical intelligence observations"
        description="Filter immutable third-party observations retained from earlier provider runs."
        badge={
          <span className="rounded-full border border-cyan-400/15 bg-cyan-400/[0.04] px-2 py-1 text-[9px] font-semibold uppercase tracking-wider text-cyan-300">
            No live providers
          </span>
        }
        action={
          <button
            type="button"
            onClick={refreshHistory}
            className="inline-flex items-center gap-1.5 rounded-lg border border-white/[0.08] px-2.5 py-1.5 text-[9px] font-medium uppercase tracking-wider text-slate-500 hover:text-slate-300"
          >
            <RefreshIcon className="h-3.5 w-3.5" />
            Refresh
          </button>
        }
      >
        <form
          onSubmit={applyFilters}
          className="grid gap-3 border-b border-white/[0.07] p-4 md:grid-cols-[140px_minmax(0,1fr)_150px_auto_auto]"
        >
          <label className="text-[9px] font-semibold uppercase tracking-wider text-slate-500">
            Subject
            <select
              value={draftFilters.subjectType}
              onChange={(event) =>
                setDraftFilters((current) => ({
                  ...current,
                  subjectType: event.target.value as Filters["subjectType"],
                }))
              }
              className="mt-1.5 w-full rounded-lg border border-white/[0.08] bg-[#060a11] px-3 py-2 text-xs text-slate-200 focus:border-cyan-400/40 focus:outline-none"
            >
              <option value="">All subjects</option>
              <option value="mint">Mint</option>
              <option value="wallet">Wallet</option>
            </select>
          </label>
          <label className="text-[9px] font-semibold uppercase tracking-wider text-slate-500">
            Address
            <input
              value={draftFilters.address}
              onChange={(event) =>
                setDraftFilters((current) => ({
                  ...current,
                  address: event.target.value,
                }))
              }
              placeholder="Optional Base58 Solana address"
              className="mt-1.5 w-full rounded-lg border border-white/[0.08] bg-[#060a11] px-3 py-2 font-mono text-xs font-normal tracking-normal text-slate-200 placeholder:text-slate-700 focus:border-cyan-400/40 focus:outline-none"
            />
          </label>
          <label className="text-[9px] font-semibold uppercase tracking-wider text-slate-500">
            Status
            <select
              value={draftFilters.status}
              onChange={(event) =>
                setDraftFilters((current) => ({
                  ...current,
                  status: event.target.value as Filters["status"],
                }))
              }
              className="mt-1.5 w-full rounded-lg border border-white/[0.08] bg-[#060a11] px-3 py-2 text-xs text-slate-200 focus:border-cyan-400/40 focus:outline-none"
            >
              <option value="">All statuses</option>
              <option value="complete">Complete</option>
              <option value="partial">Partial</option>
              <option value="unavailable">Unavailable</option>
            </select>
          </label>
          <button
            type="submit"
            className="self-end rounded-lg border border-cyan-400/20 bg-cyan-400/[0.07] px-3 py-2 text-[9px] font-semibold uppercase tracking-wider text-cyan-200"
          >
            Apply
          </button>
          <button
            type="button"
            onClick={resetFilters}
            className="self-end rounded-lg border border-white/[0.08] px-3 py-2 text-[9px] font-semibold uppercase tracking-wider text-slate-500"
          >
            Reset
          </button>
        </form>

        {historyError ? (
          <div className="m-4 rounded-lg border border-rose-400/15 bg-rose-400/[0.025] px-3 py-3 text-[10px] leading-5 text-rose-100/80">
            {historyError}
          </div>
        ) : null}

        {historyLoading ? (
          <div className="flex min-h-48 items-center justify-center gap-3 text-xs text-cyan-300">
            <span className="h-4 w-4 animate-spin rounded-full border-2 border-cyan-300/20 border-t-cyan-300" />
            Loading stored observations
          </div>
        ) : history?.items.length ? (
          <div className="space-y-3 p-4">
            {history.items.map((item) => (
              <HistoryRow
                key={item.lookup_id}
                item={item}
                selected={selectedLookupId === item.lookup_id}
                onSelect={() => selectObservation(item.lookup_id)}
              />
            ))}
            <div className="flex items-center justify-between border-t border-white/[0.06] pt-3">
              <button
                type="button"
                disabled={historyPage === 0}
                onClick={() => changeHistoryPage(historyPage - 1)}
                className="rounded-lg border border-white/[0.08] px-3 py-1.5 text-[9px] uppercase tracking-wider text-slate-400 disabled:opacity-30"
              >
                Previous
              </button>
              <span className="text-[9px] uppercase tracking-wider text-slate-500">
                Page {historyPage + 1} of {totalPages}
              </span>
              <button
                type="button"
                disabled={historyPage + 1 >= totalPages}
                onClick={() => changeHistoryPage(historyPage + 1)}
                className="rounded-lg border border-white/[0.08] px-3 py-1.5 text-[9px] uppercase tracking-wider text-slate-400 disabled:opacity-30"
              >
                Next
              </button>
            </div>
          </div>
        ) : (
          <EmptyState
            icon={<ShieldAlertIcon className="h-5 w-5" />}
            title="No historical observations found"
            description="No stored provider observations match these filters. No live provider lookup is available."
          />
        )}
      </Panel>

      {selectedError ? (
        <div className="rounded-xl border border-rose-400/15 bg-rose-400/[0.025] px-4 py-3 text-[10px] leading-5 text-rose-100/80">
          {selectedError}
        </div>
      ) : null}
      {selectedLoading ? (
        <div className="flex min-h-40 items-center justify-center gap-3 rounded-xl border border-white/[0.06] text-xs text-cyan-300">
          <span className="h-4 w-4 animate-spin rounded-full border-2 border-cyan-300/20 border-t-cyan-300" />
          Loading historical observation
        </div>
      ) : (
        <ObservationDetail detail={selected} />
      )}
    </div>
  );
}
