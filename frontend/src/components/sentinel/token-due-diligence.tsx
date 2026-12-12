"use client";

import Link from "next/link";
import { useEffect, useMemo, useState, type ReactNode } from "react";

import {
  CaseIcon,
  IntelligenceIcon,
  InvestigationIcon,
  RefreshIcon,
  ShieldAlertIcon,
  TokenIcon,
  WatchtowerIcon,
} from "@/components/dashboard/icons";
import {
  EmptyState,
  EvidenceNotice,
  MetricCard,
  MetricGrid,
  Panel,
} from "@/components/dashboard/panel";
import type { SystemCapabilitiesResponse } from "@/lib/api/capabilities-types";
import type {
  CollectionStatus,
  ConfidenceLevel,
  DueDiligenceClaim,
  DueDiligenceEvidenceItem,
  DueDiligenceListResponse,
  DueDiligenceSource,
  TokenDueDiligenceReport,
} from "@/lib/api/due-diligence-types";
import { describeApiFailure } from "@/lib/demo-contract.mjs";
import { solanaNetworkLabel } from "@/lib/solana-networks";
import { useSentinelMint } from "@/lib/use-sentinel-mint";

const evidenceCategoryLabels: Record<
  DueDiligenceEvidenceItem["category"],
  string
> = {
  token_identity: "Investigation scope",
  coingecko_token: "CoinGecko token data",
  coingecko_liquidity: "CoinGecko liquidity",
  coingecko_trading: "CoinGecko trading",
  coingecko_pool: "CoinGecko pool",
  solana_mint: "Solana mint account",
  holder_coverage: "Holder coverage",
  holder_owner: "Resolved owner",
  watchtower_rule: "Watchtower rule",
  watchtower_alert: "Watchtower alert",
  persistent_alert: "Persistent alert",
  third_party_intelligence: "Third-party intelligence",
};

const sourceLabels: Record<DueDiligenceSource["source"], string> = {
  coingecko_onchain: "CoinGecko Onchain",
  solana_rpc: "Solana RPC",
  holder_analysis: "Holder analysis",
  watchtower_detection: "Watchtower",
  persistent_alerts: "Persistent alerts",
  third_party_intelligence: "External intelligence",
};

const confidenceStyles: Record<ConfidenceLevel, string> = {
  low: "border-amber-400/20 bg-amber-400/[0.05] text-amber-200",
  medium: "border-cyan-400/20 bg-cyan-400/[0.05] text-cyan-200",
  high: "border-emerald-400/20 bg-emerald-400/[0.05] text-emerald-200",
};

const collectionStyles: Record<CollectionStatus, string> = {
  complete: "border-emerald-400/20 bg-emerald-400/[0.05] text-emerald-200",
  partial: "border-amber-400/20 bg-amber-400/[0.05] text-amber-200",
  unavailable: "border-rose-400/20 bg-rose-400/[0.05] text-rose-200",
};

async function parseResponse<T>(response: Response): Promise<T> {
  const payload = (await response.json()) as T & {
    error?: string;
    detail?: string;
  };
  if (!response.ok) {
    throw new Error(
      describeApiFailure({
        status: response.status,
        detail: payload.error ?? payload.detail,
        retryAfter: response.headers.get("retry-after"),
        fallback: "Sentinel request failed.",
      }),
    );
  }
  return payload;
}

function formatTimestamp(value: string) {
  return new Date(value).toLocaleString();
}

function freshnessLabel(seconds: number | null) {
  if (seconds === null) return "Unavailable";
  if (seconds < 60) return `${seconds}s`;
  if (seconds < 3_600) return `${Math.floor(seconds / 60)}m`;
  return `${(seconds / 3_600).toFixed(1)}h`;
}

function EvidenceButtons({
  ids,
  activeId,
  onSelect,
}: {
  ids: string[];
  activeId: string | null;
  onSelect: (id: string) => void;
}) {
  if (ids.length === 0) return null;
  return (
    <div className="mt-2 flex flex-wrap gap-1.5">
      {ids.map((id) => (
        <button
          key={id}
          type="button"
          aria-pressed={activeId === id}
          onClick={() => onSelect(id)}
          className={`rounded border px-1.5 py-0.5 font-mono text-[9px] transition ${
            activeId === id
              ? "border-cyan-300/40 bg-cyan-300/10 text-cyan-200"
              : "border-white/[0.08] bg-black/15 text-slate-500 hover:border-cyan-300/25 hover:text-cyan-300"
          }`}
        >
          {id}
        </button>
      ))}
    </div>
  );
}

function ClaimSection({
  title,
  tone,
  claims,
  activeEvidenceId,
  onSelectEvidence,
}: {
  title: string;
  tone: "market" | "verified" | "analysis" | "risk" | "external";
  claims: DueDiligenceClaim[];
  activeEvidenceId: string | null;
  onSelectEvidence: (id: string) => void;
}) {
  const styles = {
    market: "border-cyan-400/12 bg-cyan-400/[0.02] text-cyan-300",
    verified: "border-emerald-400/12 bg-emerald-400/[0.02] text-emerald-300",
    analysis: "border-violet-400/12 bg-violet-400/[0.02] text-violet-300",
    risk: "border-amber-400/12 bg-amber-400/[0.02] text-amber-300",
    external: "border-rose-400/12 bg-rose-400/[0.02] text-rose-300",
  }[tone];
  return (
    <section className={`rounded-xl border p-4 ${styles}`}>
      <h4 className="text-[9px] font-semibold uppercase tracking-[0.18em]">
        {title}
      </h4>
      {claims.length > 0 ? (
        <ul className="mt-3 space-y-3">
          {claims.map((claim, index) => (
            <li key={`${claim.claim}-${index}`}>
              <p className="text-xs leading-5 text-slate-300">{claim.claim}</p>
              <EvidenceButtons
                ids={claim.evidence_ids}
                activeId={activeEvidenceId}
                onSelect={onSelectEvidence}
              />
            </li>
          ))}
        </ul>
      ) : (
        <p className="mt-3 text-xs leading-5 text-slate-500">
          No evidence-backed claim was returned for this section.
        </p>
      )}
    </section>
  );
}

function Metadata({
  label,
  value,
}: {
  label: string;
  value: ReactNode;
}) {
  return (
    <div className="min-w-0 rounded-lg border border-white/[0.06] bg-white/[0.015] p-3">
      <dt className="text-[9px] font-semibold uppercase tracking-wider text-slate-600">
        {label}
      </dt>
      <dd className="mt-1.5 break-all text-xs font-medium text-slate-300">
        {value}
      </dd>
    </div>
  );
}

function EvidenceInspector({
  item,
  onClose,
}: {
  item: DueDiligenceEvidenceItem | null;
  onClose: () => void;
}) {
  if (!item) {
    return (
      <div className="rounded-xl border border-dashed border-white/[0.08] p-4 text-xs leading-5 text-slate-600">
        Select an evidence ID in the report to inspect its source, retrieval
        time, network and normalized observation.
      </div>
    );
  }
  return (
    <div className="rounded-xl border border-cyan-400/15 bg-[#071019] p-4">
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="font-mono text-[10px] text-cyan-300">
            {item.evidence_id}
          </p>
          <h4 className="mt-1 text-xs font-semibold text-slate-200">
            {evidenceCategoryLabels[item.category]}
          </h4>
        </div>
        <button
          type="button"
          onClick={onClose}
          className="text-[10px] text-slate-600 hover:text-slate-300"
        >
          Close
        </button>
      </div>
      <dl className="mt-3 grid gap-2 sm:grid-cols-2">
        <Metadata label="Source" value={item.source} />
        <Metadata label="Retrieved" value={formatTimestamp(item.retrieved_at)} />
        <Metadata
          label="Network"
          value={solanaNetworkLabel(item.network)}
        />
        <Metadata label="RPC host" value={item.rpc_host ?? "Not applicable"} />
        <Metadata label="Slot" value={item.slot ?? "Not supplied"} />
        <Metadata
          label="Pool context"
          value={
            item.pool_context
              ? JSON.stringify(item.pool_context, null, 2)
              : "Not applicable"
          }
        />
      </dl>
      <pre className="mt-3 max-h-72 overflow-auto rounded-lg border border-white/[0.06] bg-black/25 p-3 text-[10px] leading-5 text-slate-400">
        {JSON.stringify(item.data, null, 2)}
      </pre>
    </div>
  );
}

function ReportView({
  report,
  selectedEvidenceId,
  onSelectEvidence,
  onCloseEvidence,
}: {
  report: TokenDueDiligenceReport;
  selectedEvidenceId: string | null;
  onSelectEvidence: (id: string) => void;
  onCloseEvidence: () => void;
}) {
  const selectedEvidence =
    report.evidence_items.find(
      (item) => item.evidence_id === selectedEvidenceId,
    ) ?? null;
  const hasCoinGeckoEvidence = report.collection.sources.some(
    (source) =>
      source.source === "coingecko_onchain" &&
      (source.status === "available" || source.status === "partial"),
  );

  return (
    <div className="border-t border-white/[0.07]">
      <div className="p-4 sm:p-5">
        <div className="rounded-xl border border-white/[0.07] bg-[#080d16]/80 p-4">
          <div className="flex flex-col gap-4 xl:flex-row xl:items-start xl:justify-between">
            <div className="min-w-0">
              <div className="flex flex-wrap gap-2">
                <span className="rounded-full border border-emerald-400/20 bg-emerald-400/[0.05] px-2 py-1 text-[9px] font-semibold uppercase tracking-wider text-emerald-200">
                  Investigation {report.status}
                </span>
                <span
                  className={`rounded-full border px-2 py-1 text-[9px] font-semibold uppercase tracking-wider ${collectionStyles[report.collection.status]}`}
                >
                  {report.collection.status} coverage
                </span>
                <span
                  className={`rounded-full border px-2 py-1 text-[9px] font-semibold uppercase tracking-wider ${confidenceStyles[report.confidence_assessment.level]}`}
                >
                  Confidence: {report.confidence_assessment.level}
                </span>
                <span className="rounded-full border border-white/[0.07] px-2 py-1 text-[9px] uppercase tracking-wider text-slate-500">
                  Non-comprehensive dataset
                </span>
                <span className="rounded-full border border-white/[0.07] px-2 py-1 text-[9px] uppercase tracking-wider text-slate-500">
                  No automatic verdict
                </span>
              </div>
              <h3 className="mt-3 text-lg font-semibold tracking-tight text-white">
                {report.identity.name ?? "Unidentified Solana token"}
                {report.identity.symbol
                  ? ` / ${report.identity.symbol}`
                  : ""}
              </h3>
              <p className="mt-1 break-all font-mono text-[10px] text-slate-500">
                {report.mint_address}
              </p>
              <p className="mt-4 max-w-4xl text-sm leading-6 text-slate-300">
                {report.investigation_summary}
              </p>
              <EvidenceButtons
                ids={report.summary_evidence_ids}
                activeId={selectedEvidenceId}
                onSelect={onSelectEvidence}
              />
            </div>
            <dl className="grid shrink-0 grid-cols-2 gap-2 text-[9px] sm:grid-cols-3 xl:max-w-md">
              <Metadata
                label="Network"
                value={solanaNetworkLabel(report.network)}
              />
              <Metadata
                label="Token program"
                value={report.identity.token_program ?? "Unavailable"}
              />
              <Metadata
                label="Decimals"
                value={report.identity.decimals ?? "Unavailable"}
              />
              <Metadata label="Provider" value={report.provider} />
              <Metadata label="Model" value={report.model} />
              <Metadata
                label="Created"
                value={formatTimestamp(report.created_at)}
              />
              <Metadata
                label="Report ID"
                value={report.due_diligence_id}
              />
            </dl>
          </div>
        </div>

        <div className="mt-3 grid gap-3 lg:grid-cols-[minmax(0,1.3fr)_minmax(280px,.7fr)]">
          <section className="rounded-xl border border-white/[0.07] p-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h4 className="text-[9px] font-semibold uppercase tracking-[0.18em] text-slate-500">
                Data sources
              </h4>
              <span className="text-[9px] text-slate-600">
                Market freshness:{" "}
                {freshnessLabel(report.collection.market_freshness_seconds)}
              </span>
            </div>
            <div className="mt-3 grid gap-2 sm:grid-cols-2 xl:grid-cols-3">
              {report.collection.sources.map((source) => (
                <div
                  key={source.source}
                  className="rounded-lg border border-white/[0.06] bg-white/[0.015] p-3"
                >
                  <div className="flex items-center justify-between gap-2">
                    <p className="text-[10px] font-medium text-slate-300">
                      {sourceLabels[source.source]}
                    </p>
                    <span className="text-[8px] font-semibold uppercase tracking-wider text-slate-500">
                      {source.status.replaceAll("_", " ")}
                    </span>
                  </div>
                  <p className="mt-1 text-[9px] text-slate-600">
                    {source.observed_at
                      ? formatTimestamp(source.observed_at)
                      : "No observation time"}
                  </p>
                </div>
              ))}
            </div>
            {hasCoinGeckoEvidence ? (
              <p className="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-[9px] text-slate-600">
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
            ) : null}
          </section>

          <section className="rounded-xl border border-amber-400/12 bg-amber-400/[0.025] p-4">
            <h4 className="text-[9px] font-semibold uppercase tracking-[0.18em] text-amber-300">
              Coverage limitations
            </h4>
            {report.collection.warnings.length > 0 ? (
              <ul className="mt-2 max-h-40 list-disc space-y-1 overflow-auto pl-4 text-[10px] leading-4 text-slate-400">
                {report.collection.warnings.map((warning, index) => (
                  <li key={`${warning}-${index}`}>{warning}</li>
                ))}
              </ul>
            ) : (
              <p className="mt-2 text-[10px] leading-4 text-slate-500">
                No source warning was returned. Holder coverage remains partial
                unless a complete account census is available.
              </p>
            )}
          </section>
        </div>

        <div className="mt-3 grid gap-3 xl:grid-cols-[minmax(0,1.35fr)_minmax(320px,.65fr)]">
          <div className="space-y-3">
            <div className="grid gap-3 lg:grid-cols-2">
              <ClaimSection
                title="Market overview"
                tone="market"
                claims={report.market_overview}
                activeEvidenceId={selectedEvidenceId}
                onSelectEvidence={onSelectEvidence}
              />
              <ClaimSection
                title="Liquidity and trading"
                tone="market"
                claims={report.liquidity_and_trading}
                activeEvidenceId={selectedEvidenceId}
                onSelectEvidence={onSelectEvidence}
              />
              <ClaimSection
                title="On-chain observations"
                tone="verified"
                claims={report.onchain_observations}
                activeEvidenceId={selectedEvidenceId}
                onSelectEvidence={onSelectEvidence}
              />
              <ClaimSection
                title="Holder coverage"
                tone="verified"
                claims={report.holder_concentration}
                activeEvidenceId={selectedEvidenceId}
                onSelectEvidence={onSelectEvidence}
              />
              <ClaimSection
                title="Watchtower findings"
                tone="analysis"
                claims={report.watchtower_findings}
                activeEvidenceId={selectedEvidenceId}
                onSelectEvidence={onSelectEvidence}
              />
              <ClaimSection
                title="Third-party observations"
                tone="external"
                claims={report.third_party_observations}
                activeEvidenceId={selectedEvidenceId}
                onSelectEvidence={onSelectEvidence}
              />
            </div>

            <ClaimSection
              title="Cross-source analysis"
              tone="analysis"
              claims={report.cross_source_analysis}
              activeEvidenceId={selectedEvidenceId}
              onSelectEvidence={onSelectEvidence}
            />
            <ClaimSection
              title="Conditional risk considerations"
              tone="risk"
              claims={report.risk_considerations}
              activeEvidenceId={selectedEvidenceId}
              onSelectEvidence={onSelectEvidence}
            />

            <div className="grid gap-3 lg:grid-cols-2">
              <section className="rounded-xl border border-amber-400/12 bg-amber-400/[0.025] p-4">
                <h4 className="text-[9px] font-semibold uppercase tracking-[0.18em] text-amber-300">
                  Evidence gaps
                </h4>
                {report.evidence_gaps.length > 0 ? (
                  <ul className="mt-3 space-y-3">
                    {report.evidence_gaps.map((gap, index) => (
                      <li key={`${gap.description}-${index}`}>
                        <p className="text-xs leading-5 text-slate-300">
                          {gap.description}
                        </p>
                        <EvidenceButtons
                          ids={gap.evidence_ids}
                          activeId={selectedEvidenceId}
                          onSelect={onSelectEvidence}
                        />
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="mt-3 text-xs text-slate-500">
                    No evidence gap was returned.
                  </p>
                )}
              </section>

              <section className="rounded-xl border border-violet-400/12 bg-violet-400/[0.025] p-4">
                <h4 className="text-[9px] font-semibold uppercase tracking-[0.18em] text-violet-300">
                  Recommended follow-up
                </h4>
                {report.recommended_follow_up.length > 0 ? (
                  <ol className="mt-3 space-y-3">
                    {report.recommended_follow_up.map((step, index) => (
                      <li key={`${step.action}-${index}`}>
                        <p className="text-xs font-medium leading-5 text-slate-300">
                          {index + 1}. {step.action}
                        </p>
                        <p className="mt-1 text-[10px] leading-4 text-slate-500">
                          {step.rationale}
                        </p>
                        <EvidenceButtons
                          ids={step.evidence_ids}
                          activeId={selectedEvidenceId}
                          onSelect={onSelectEvidence}
                        />
                      </li>
                    ))}
                  </ol>
                ) : (
                  <p className="mt-3 text-xs text-slate-500">
                    No follow-up action was returned.
                  </p>
                )}
              </section>
            </div>
          </div>

          <aside className="space-y-3">
            <EvidenceInspector
              item={selectedEvidence}
              onClose={onCloseEvidence}
            />

            <section className="rounded-xl border border-white/[0.07] p-4">
              <h4 className="text-[9px] font-semibold uppercase tracking-[0.18em] text-slate-500">
                Correlated alerts
              </h4>
              {report.correlated_alerts.length > 0 ? (
                <ul className="mt-3 space-y-2">
                  {report.correlated_alerts.map((alert) => (
                    <li
                      key={alert.alert_id}
                      className="rounded-lg border border-white/[0.06] p-2.5"
                    >
                      <div className="flex items-start justify-between gap-2">
                        <div>
                          <p className="text-[10px] font-medium text-slate-300">
                            {alert.rule_id}
                          </p>
                          <p className="mt-1 text-[9px] text-slate-600">
                            {alert.severity} · {alert.current_status}
                          </p>
                        </div>
                        <Link
                          href={`/alerts?alert_id=${alert.alert_id}`}
                          className="text-[9px] text-cyan-300 hover:text-cyan-200"
                        >
                          Open
                        </Link>
                      </div>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="mt-3 text-[10px] leading-4 text-slate-500">
                  This evaluation produced zero correlated alerts. That is not
                  an automatic safety conclusion.
                </p>
              )}
            </section>

            <section className="rounded-xl border border-white/[0.07] p-4">
              <h4 className="text-[9px] font-semibold uppercase tracking-[0.18em] text-slate-500">
                Confidence qualification
              </h4>
              <p className="mt-2 text-xs leading-5 text-slate-400">
                {report.confidence_assessment.rationale}
              </p>
              <EvidenceButtons
                ids={report.confidence_assessment.evidence_ids}
                activeId={selectedEvidenceId}
                onSelect={onSelectEvidence}
              />
              {report.limitations.length > 0 ? (
                <ul className="mt-3 list-disc space-y-1 pl-4 text-[10px] leading-4 text-slate-500">
                  {report.limitations.map((limitation) => (
                    <li key={limitation}>{limitation}</li>
                  ))}
                </ul>
              ) : null}
            </section>

            <details className="rounded-xl border border-white/[0.07] p-4">
              <summary className="cursor-pointer text-[9px] font-semibold uppercase tracking-[0.18em] text-slate-500">
                All evidence ({report.evidence_items.length})
              </summary>
              <div className="mt-3 max-h-80 space-y-1.5 overflow-auto">
                {report.evidence_items.map((item) => (
                  <button
                    key={item.evidence_id}
                    type="button"
                    onClick={() => onSelectEvidence(item.evidence_id)}
                    className="flex w-full items-start justify-between gap-2 rounded border border-white/[0.05] px-2 py-1.5 text-left hover:border-cyan-400/15"
                  >
                    <span className="font-mono text-[9px] text-slate-500">
                      {item.evidence_id}
                    </span>
                    <span className="text-right text-[8px] text-slate-600">
                      {evidenceCategoryLabels[item.category]}
                    </span>
                  </button>
                ))}
              </div>
            </details>
          </aside>
        </div>
      </div>
    </div>
  );
}

export function TokenDueDiligence() {
  const [capabilities, setCapabilities] =
    useState<SystemCapabilitiesResponse | null>(null);
  const [capabilitiesError, setCapabilitiesError] = useState<string | null>(
    null,
  );
  const [mintAddress, setMintAddress] = useSentinelMint();
  const [report, setReport] = useState<TokenDueDiligenceReport | null>(null);
  const [history, setHistory] = useState<DueDiligenceListResponse | null>(null);
  const [historyLoading, setHistoryLoading] = useState(true);
  const [historyError, setHistoryError] = useState<string | null>(null);
  const [isInvestigating, setIsInvestigating] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [selectedEvidenceId, setSelectedEvidenceId] = useState<string | null>(
    null,
  );
  const [refreshToken, setRefreshToken] = useState(0);

  useEffect(() => {
    let cancelled = false;
    async function loadCapabilities() {
      try {
        const response = await fetch("/api/backend/system/capabilities", {
          cache: "no-store",
        });
        const payload = await parseResponse<SystemCapabilitiesResponse>(
          response,
        );
        if (!cancelled) {
          setCapabilities(payload);
        }
      } catch (loadError) {
        if (!cancelled) {
          setCapabilitiesError(
            loadError instanceof Error
              ? loadError.message
              : "Network configuration is unavailable.",
          );
        }
      }
    }
    void loadCapabilities();
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    let cancelled = false;
    async function loadHistory() {
      setHistoryLoading(true);
      setHistoryError(null);
      try {
        const response = await fetch(
          "/api/backend/sentinel/due-diligence?limit=12",
          { cache: "no-store" },
        );
        const payload = await parseResponse<DueDiligenceListResponse>(
          response,
        );
        if (!cancelled) setHistory(payload);
      } catch (loadError) {
        if (!cancelled) {
          setHistoryError(
            loadError instanceof Error
              ? loadError.message
              : "Previous reports could not be loaded.",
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
  }, [refreshToken]);

  const canRun = useMemo(
    () =>
      Boolean(
        capabilities?.ai.credentials_configured &&
          capabilities.capabilities.token_due_diligence &&
          mintAddress.trim().length >= 32 &&
          mintAddress.trim().length <= 44,
      ) && !isInvestigating,
    [capabilities, isInvestigating, mintAddress],
  );

  async function runDueDiligence() {
    if (!canRun) return;
    if (
      !window.confirm(
        "Run the due-diligence agent? This sends the bounded evidence packet to the configured AI provider and may consume AI credits.",
      )
    ) {
      return;
    }
    setError(null);
    setReport(null);
    setSelectedEvidenceId(null);
    setIsInvestigating(true);
    try {
      const response = await fetch(
        "/api/backend/sentinel/due-diligence",
        {
          method: "POST",
          headers: {
            Accept: "application/json",
            "Content-Type": "application/json",
          },
          body: JSON.stringify({
            mint_address: mintAddress.trim(),
            network: "mainnet-beta",
          }),
          cache: "no-store",
        },
      );
      const payload = await parseResponse<TokenDueDiligenceReport>(response);
      setReport(payload);
      setRefreshToken((value) => value + 1);
    } catch (runError) {
      setError(
        runError instanceof Error
          ? runError.message
          : "Token due diligence failed.",
      );
    } finally {
      setIsInvestigating(false);
    }
  }

  async function openPrevious(reportId: string) {
    setError(null);
    setReport(null);
    setSelectedEvidenceId(null);
    setIsInvestigating(true);
    try {
      const response = await fetch(
        `/api/backend/sentinel/due-diligence/${encodeURIComponent(reportId)}`,
        { cache: "no-store" },
      );
      const payload = await parseResponse<TokenDueDiligenceReport>(response);
      setReport(payload);
    } catch (loadError) {
      setError(
        loadError instanceof Error
          ? loadError.message
          : "The report could not be opened.",
      );
    } finally {
      setIsInvestigating(false);
    }
  }

  return (
    <div className="space-y-6">
      <MetricGrid label="Investigation source">
        <MetricCard
          label="Source"
          value={report?.identity.symbol ?? "Token"}
          detail={report ? report.identity.name ?? "Due diligence" : "Explicit action only"}
        />
        <MetricCard
          label="Mint"
          value={
            report
              ? `${report.mint_address.slice(0, 6)}…${report.mint_address.slice(-4)}`
              : mintAddress
                ? `${mintAddress.slice(0, 6)}…${mintAddress.slice(-4)}`
                : "—"
          }
          detail="Mainnet Beta"
        />
        <MetricCard
          label="Evidence"
          value={report ? report.evidence_items.length : "—"}
          detail={report ? "Citation-bound" : "Not collected"}
        />
        <MetricCard
          label="AI credits"
          value={report ? "Used" : "0 used"}
          detail="Explicit launch only"
        />
      </MetricGrid>

      <Panel
      id="token-due-diligence"
      title="Due diligence report"
      description="One evidence-cited report combining CoinGecko market context, direct Solana observations, partial holder intelligence, Watchtower findings, persistent alerts and stored third-party context."
      badge={
        <span className="rounded-full border border-cyan-400/15 bg-cyan-400/[0.05] px-2 py-1 text-[9px] font-semibold uppercase tracking-[0.14em] text-cyan-300">
          Hackathon feature
        </span>
      }
      action={
        <button
          type="button"
          onClick={() => setRefreshToken((value) => value + 1)}
          disabled={historyLoading}
          className="inline-flex items-center gap-1.5 rounded-lg border border-white/[0.08] px-2.5 py-1.5 text-[9px] font-medium uppercase tracking-wider text-slate-500 transition hover:border-white/[0.14] hover:text-slate-300 disabled:opacity-40"
        >
          <RefreshIcon
            className={`h-3.5 w-3.5 ${historyLoading ? "animate-spin" : ""}`}
          />
          History
        </button>
      }
    >
      <div className="border-b border-white/[0.07] p-4 sm:p-5">
        <div className="grid gap-3 lg:grid-cols-[minmax(0,1.2fr)_minmax(180px,.45fr)_auto]">
          <label className="text-[9px] font-semibold uppercase tracking-wider text-slate-600">
            Solana token mint
            <input
              value={mintAddress}
              onChange={(event) => setMintAddress(event.target.value)}
              placeholder="Enter a 32–44 character base58 mint address"
              spellCheck={false}
              className="mt-1.5 w-full rounded-lg border border-white/[0.08] bg-[#060a11] px-3 py-2.5 font-mono text-xs font-normal tracking-normal text-slate-300 placeholder:font-sans placeholder:text-slate-700 focus:border-cyan-400/40 focus:outline-none"
            />
          </label>
          <div className="text-[9px] font-semibold uppercase tracking-wider text-slate-600">
            Deployment network
            <div className="mt-1.5 rounded-lg border border-white/[0.08] bg-[#060a11] px-3 py-2.5">
              <p className="text-xs font-normal tracking-normal text-slate-300">
                {capabilities
                  ? solanaNetworkLabel(capabilities.rpc.network)
                  : capabilitiesError
                    ? "Unavailable"
                    : "Loading..."}
              </p>
              <p className="mt-1 text-[9px] normal-case tracking-normal text-slate-600">
                Mainnet Beta is the only supported network.
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={() => void runDueDiligence()}
            disabled={!canRun}
            className="self-end rounded-lg border border-cyan-300/20 bg-cyan-300 px-4 py-2.5 text-xs font-semibold text-slate-950 transition hover:bg-cyan-200 disabled:cursor-wait disabled:opacity-50"
          >
            <span className="inline-flex items-center gap-2">
              <InvestigationIcon className="h-4 w-4" />
              {isInvestigating ? "Investigating…" : "Run due diligence"}
            </span>
          </button>
        </div>
        <div className="mt-3 flex flex-wrap gap-x-5 gap-y-1.5 text-[10px] leading-4 text-slate-600">
          <span>CoinGecko is queried only on Mainnet Beta.</span>
          <span>Holder coverage is explicitly labelled.</span>
          <span>
            Third-party intelligence is read only from stored historical
            observations.
          </span>
          <span>Launch is always explicit.</span>
        </div>
        {capabilitiesError ? (
          <p role="alert" className="mt-2 text-[10px] text-rose-300">
            {capabilitiesError}
          </p>
        ) : null}
        {capabilities &&
        !capabilities.ai.credentials_configured ? (
          <p role="alert" className="mt-2 text-[10px] text-amber-300">
            The report is unavailable until the configured AI provider has a
            backend credential. Evidence collection is not started from the
            browser.
          </p>
        ) : null}
      </div>

      <div className="grid border-b border-white/[0.07] lg:grid-cols-[minmax(0,1fr)_minmax(300px,.55fr)]">
        <div className="border-b border-white/[0.07] p-4 sm:p-5 lg:border-b-0 lg:border-r">
          <div className="flex items-center gap-2">
            <IntelligenceIcon className="h-4 w-4 text-violet-300" />
            <h3 className="text-[10px] font-semibold uppercase tracking-[0.16em] text-slate-500">
              How the agent works
            </h3>
          </div>
          <div className="mt-3 grid gap-2 sm:grid-cols-3">
            {[
              [
                <TokenIcon key="token" className="h-4 w-4" />,
                "Collect",
                "CoinGecko, mint, holders and existing alerts.",
              ],
              [
                <WatchtowerIcon key="tower" className="h-4 w-4" />,
                "Correlate",
                "Deterministic rules run once over collected evidence.",
              ],
              [
                <CaseIcon key="case" className="h-4 w-4" />,
                "Validate",
                "DeepSeek claims must cite supplied evidence IDs.",
              ],
            ].map(([icon, title, description]) => (
              <div
                key={String(title)}
                className="rounded-lg border border-white/[0.06] bg-white/[0.015] p-3"
              >
                <span className="text-cyan-300">{icon}</span>
                <p className="mt-2 text-[10px] font-semibold text-slate-300">
                  {title}
                </p>
                <p className="mt-1 text-[9px] leading-4 text-slate-600">
                  {description}
                </p>
              </div>
            ))}
          </div>
        </div>
        <div className="p-4 sm:p-5">
          <div className="flex items-center justify-between gap-2">
            <h3 className="text-[10px] font-semibold uppercase tracking-[0.16em] text-slate-500">
              Previous reports
            </h3>
            <span className="text-[9px] text-slate-600">
              {history?.total ?? "—"}
            </span>
          </div>
          {historyLoading ? (
            <p className="mt-3 text-[10px] text-slate-600">
              Loading report history…
            </p>
          ) : historyError ? (
            <p role="alert" className="mt-3 text-[10px] text-rose-300">
              {historyError}
            </p>
          ) : history && history.items.length > 0 ? (
            <div className="mt-3 max-h-32 space-y-1.5 overflow-auto">
              {history.items.map((item) => (
                <button
                  key={item.due_diligence_id}
                  type="button"
                  onClick={() => void openPrevious(item.due_diligence_id)}
                  className="w-full rounded border border-white/[0.05] px-2.5 py-2 text-left hover:border-cyan-400/15"
                >
                  <span className="flex items-center justify-between gap-2">
                    <span className="font-mono text-[9px] text-slate-500">
                      {item.mint_address.slice(0, 8)}…{item.mint_address.slice(-4)}
                    </span>
                    <span className="text-[8px] uppercase tracking-wider text-slate-600">
                      {item.collection_status}
                    </span>
                  </span>
                  <span className="mt-1 block text-[9px] text-slate-600">
                    {formatTimestamp(item.created_at)} · {item.confidence_level}
                  </span>
                </button>
              ))}
            </div>
          ) : (
            <p className="mt-3 text-[10px] leading-4 text-slate-600">
              No due-diligence reports have been created yet. Opening this page
              does not consume AI credits.
            </p>
          )}
        </div>
      </div>

      <div aria-live="polite" aria-busy={isInvestigating}>
        {error ? (
          <div
            role="alert"
            className="flex min-h-48 flex-col items-center justify-center px-6 py-10 text-center"
          >
            <ShieldAlertIcon className="h-5 w-5 text-rose-300" />
            <p className="mt-3 text-sm font-medium text-rose-200">
              Due diligence unavailable
            </p>
            <p className="mt-1 max-w-lg text-xs leading-5 text-slate-500">
              {error}
            </p>
          </div>
        ) : isInvestigating && !report ? (
          <div className="flex min-h-56 flex-col items-center justify-center gap-3 px-6 py-10 text-center">
            <span className="h-5 w-5 animate-spin rounded-full border-2 border-cyan-300/20 border-t-cyan-300" />
            <div>
              <p className="text-xs font-medium text-cyan-300">
                Collecting evidence and validating the agent report
              </p>
              <p className="mt-1 text-[10px] text-slate-600">
                Provider failures in one source remain visible as partial
                coverage.
              </p>
            </div>
          </div>
        ) : report ? (
          <ReportView
            report={report}
            selectedEvidenceId={selectedEvidenceId}
            onSelectEvidence={setSelectedEvidenceId}
            onCloseEvidence={() => setSelectedEvidenceId(null)}
          />
        ) : (
          <EmptyState
            icon={<InvestigationIcon className="h-5 w-5" />}
            title="No due-diligence report selected"
            description="Enter a mint and explicitly run the agent. Reports cite normalized evidence, expose source coverage and never create an automatic safety or malicious verdict."
          />
        )}
      </div>
      </Panel>

      <EvidenceNotice title="Assistance only">
        AI limitations remain visible and citation-bound. Missing third-party
        intelligence is not a clean result.
      </EvidenceNotice>
    </div>
  );
}
