"use client";

import { useEffect, useState, type ReactNode } from "react";

import {
  CaseIcon,
  IntelligenceIcon,
  InvestigationIcon,
  RefreshIcon,
  ShieldAlertIcon,
} from "@/components/dashboard/icons";
import {
  EmptyState,
  EvidenceNotice,
  MetricCard,
  MetricGrid,
  Panel,
} from "@/components/dashboard/panel";
import type {
  AlertDetailResponse,
  AlertListResponse,
  AlertRecord,
} from "@/lib/api/alerts-types";
import type {
  DetectionEvaluationListResponse,
  DetectionEvaluationSummary,
} from "@/lib/api/alerts-types";
import type {
  ConfidenceLevel,
  InvestigationListResponse,
  InvestigationReport,
  InvestigationSourceType,
} from "@/lib/api/sentinel-types";
import { describeApiFailure } from "@/lib/demo-contract.mjs";
import { solanaNetworkLabel } from "@/lib/solana-networks";

const confidenceStyles: Record<ConfidenceLevel, string> = {
  low: "border-amber-400/20 bg-amber-400/[0.05] text-amber-200",
  medium: "border-cyan-400/20 bg-cyan-400/[0.05] text-cyan-200",
  high: "border-emerald-400/20 bg-emerald-400/[0.05] text-emerald-200",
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

function EvidenceIds({ ids }: { ids: string[] }) {
  if (ids.length === 0) return null;
  return (
    <div className="mt-2 flex flex-wrap gap-1">
      {ids.map((id) => (
        <span
          key={id}
          className="rounded border border-white/[0.07] bg-black/15 px-1.5 py-0.5 font-mono text-[8px] text-slate-500"
        >
          {id}
        </span>
      ))}
    </div>
  );
}

function ReportSection({
  title,
  tone,
  children,
}: {
  title: string;
  tone: "verified" | "analysis" | "gaps" | "steps";
  children: ReactNode;
}) {
  const styles = {
    verified: "border-emerald-400/12 bg-emerald-400/[0.025]",
    analysis: "border-cyan-400/12 bg-cyan-400/[0.025]",
    gaps: "border-amber-400/12 bg-amber-400/[0.025]",
    steps: "border-violet-400/12 bg-violet-400/[0.025]",
  };
  const labels = {
    verified: "text-emerald-300",
    analysis: "text-cyan-300",
    gaps: "text-amber-300",
    steps: "text-violet-300",
  };

  return (
    <section className={`rounded-xl border p-4 ${styles[tone]}`}>
      <h4
        className={`text-[9px] font-semibold uppercase tracking-[0.18em] ${labels[tone]}`}
      >
        {title}
      </h4>
      <div className="mt-3">{children}</div>
    </section>
  );
}

function InvestigationReportView({
  report,
}: {
  report: InvestigationReport;
}) {
  return (
    <div className="border-t border-white/[0.07] p-4 sm:p-5">
      <div className="rounded-xl border border-white/[0.07] bg-[#080d16]/75 p-4">
        <div className="flex flex-col gap-3 lg:flex-row lg:items-start lg:justify-between">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <span className="rounded-full border border-cyan-400/15 bg-cyan-400/[0.05] px-2 py-1 text-[9px] font-semibold uppercase tracking-wider text-cyan-300">
                AI-assisted analysis
              </span>
              <span
                className={`rounded-full border px-2 py-1 text-[9px] font-semibold uppercase tracking-wider ${confidenceStyles[report.confidence_assessment.level]}`}
              >
                Confidence: {report.confidence_assessment.level}
              </span>
              <span className="rounded-full border border-white/[0.07] px-2 py-1 text-[9px] uppercase tracking-wider text-slate-500">
                No automatic verdict
              </span>
            </div>
            <h3 className="mt-3 text-base font-semibold text-slate-100">
              {report.investigation_summary}
            </h3>
            <p className="mt-2 break-all font-mono text-[10px] text-slate-600">
              {report.mint_address} - {solanaNetworkLabel(report.network)}
            </p>
          </div>
          <dl className="grid shrink-0 grid-cols-2 gap-x-5 gap-y-2 text-[9px]">
            <div>
              <dt className="text-slate-600">Investigation</dt>
              <dd className="mt-1 font-mono text-slate-400">
                {report.investigation_id.toUpperCase()}
              </dd>
            </div>
            <div>
              <dt className="text-slate-600">Source</dt>
              <dd className="mt-1 uppercase text-slate-400">
                {report.source_type}
              </dd>
            </div>
            <div>
              <dt className="text-slate-600">Provider</dt>
              <dd className="mt-1 text-slate-400">{report.provider}</dd>
            </div>
            <div>
              <dt className="text-slate-600">Model</dt>
              <dd className="mt-1 text-slate-400">{report.model}</dd>
            </div>
            <div className="col-span-2">
              <dt className="text-slate-600">Created</dt>
              <dd className="mt-1 text-slate-400">
                {formatTimestamp(report.created_at)}
              </dd>
            </div>
          </dl>
        </div>
        <EvidenceIds ids={report.summary_evidence_ids} />
      </div>

      <div className="mt-4 grid gap-3 xl:grid-cols-2">
        <ReportSection title="Verified observations" tone="verified">
          {report.verified_observations.length > 0 ? (
            <ul className="space-y-3">
              {report.verified_observations.map((item, index) => (
                <li key={`${item.claim}-${index}`}>
                  <p className="text-xs leading-5 text-slate-300">
                    {item.claim}
                  </p>
                  <EvidenceIds ids={item.evidence_ids} />
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-xs text-slate-500">
              No verified observation was returned.
            </p>
          )}
        </ReportSection>

        <ReportSection title="AI analysis" tone="analysis">
          {report.analysis.length > 0 ? (
            <ul className="space-y-3">
              {report.analysis.map((item, index) => (
                <li key={`${item.claim}-${index}`}>
                  <p className="text-xs leading-5 text-slate-300">
                    {item.claim}
                  </p>
                  <EvidenceIds ids={item.evidence_ids} />
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-xs text-slate-500">
              No analytical claim was returned.
            </p>
          )}
        </ReportSection>

        <ReportSection title="Evidence gaps" tone="gaps">
          {report.evidence_gaps.length > 0 ? (
            <ul className="space-y-3">
              {report.evidence_gaps.map((item, index) => (
                <li key={`${item.description}-${index}`}>
                  <p className="text-xs leading-5 text-slate-300">
                    {item.description}
                  </p>
                  <EvidenceIds ids={item.evidence_ids} />
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-xs text-slate-500">
              No evidence gap was returned.
            </p>
          )}
        </ReportSection>

        <ReportSection title="Recommended investigation" tone="steps">
          {report.recommended_steps.length > 0 ? (
            <ol className="space-y-3">
              {report.recommended_steps.map((item, index) => (
                <li key={`${item.action}-${index}`}>
                  <p className="text-xs font-medium leading-5 text-slate-300">
                    {index + 1}. {item.action}
                  </p>
                  <p className="mt-1 text-[10px] leading-5 text-slate-500">
                    {item.rationale}
                  </p>
                  <EvidenceIds ids={item.evidence_ids} />
                </li>
              ))}
            </ol>
          ) : (
            <p className="text-xs text-slate-500">
              No follow-up step was returned.
            </p>
          )}
        </ReportSection>
      </div>

      <div className="mt-3 rounded-xl border border-white/[0.07] p-4">
        <h4 className="text-[9px] font-semibold uppercase tracking-[0.18em] text-slate-500">
          Confidence qualification
        </h4>
        <p className="mt-2 text-xs leading-5 text-slate-400">
          {report.confidence_assessment.rationale}
        </p>
        <EvidenceIds ids={report.confidence_assessment.evidence_ids} />
        {report.limitations.length > 0 ? (
          <ul className="mt-3 list-disc space-y-1 pl-4 text-[10px] leading-5 text-slate-500">
            {report.limitations.map((limitation) => (
              <li key={limitation}>{limitation}</li>
            ))}
          </ul>
        ) : null}
      </div>
    </div>
  );
}

export function SentinelInvestigation({
  id = "sentinel-investigation",
  title = "Sentinel investigation",
  description = "AI-assisted analysis over immutable Watchtower evidence, with validated citations and no automatic security verdict.",
}: {
  id?: string;
  title?: string;
  description?: string;
} = {}) {
  const [sourceType, setSourceType] =
    useState<InvestigationSourceType>("alert");
  const [alerts, setAlerts] = useState<AlertRecord[]>([]);
  const [evaluations, setEvaluations] = useState<
    DetectionEvaluationSummary[]
  >([]);
  const [sourceId, setSourceId] = useState("");
  const [sourcesLoading, setSourcesLoading] = useState(true);
  const [sourceLoadError, setSourceLoadError] = useState<string | null>(null);
  const [history, setHistory] = useState<InvestigationListResponse | null>(
    null,
  );
  const [historyLoading, setHistoryLoading] = useState(false);
  const [historyError, setHistoryError] = useState<string | null>(null);
  const [historyRefresh, setHistoryRefresh] = useState(0);
  const [report, setReport] = useState<InvestigationReport | null>(null);
  const [isInvestigating, setIsInvestigating] = useState(false);
  const [investigationError, setInvestigationError] = useState<string | null>(
    null,
  );

  useEffect(() => {
    let cancelled = false;
    async function loadSources() {
      setSourcesLoading(true);
      setSourceLoadError(null);
      try {
        const [alertResponse, evaluationResponse] = await Promise.all([
          fetch("/api/backend/watchtower/alerts", { cache: "no-store" }),
          fetch("/api/backend/watchtower/evaluations", { cache: "no-store" }),
        ]);
        const alertPayload = await parseResponse<AlertListResponse>(
          alertResponse,
        );
        const evaluationPayload =
          await parseResponse<DetectionEvaluationListResponse>(
            evaluationResponse,
          );
        const query = new URLSearchParams(window.location.search);
        const requestedAlertId = query.get("alert_id");
        const requestedEvaluationId = query.get("evaluation_id");
        let availableAlerts = alertPayload.items;
        if (
          requestedAlertId &&
          !availableAlerts.some((item) => item.id === requestedAlertId)
        ) {
          const linkedAlertResponse = await fetch(
            `/api/backend/watchtower/alerts/${encodeURIComponent(requestedAlertId)}`,
            { cache: "no-store" },
          );
          if (linkedAlertResponse.ok) {
            const linkedAlert =
              await parseResponse<AlertDetailResponse>(
                linkedAlertResponse,
              );
            availableAlerts = [linkedAlert.alert, ...availableAlerts];
          }
        }
        if (!cancelled) {
          setAlerts(availableAlerts);
          setEvaluations(evaluationPayload.items);
          if (
            requestedAlertId &&
            availableAlerts.some((item) => item.id === requestedAlertId)
          ) {
            setSourceType("alert");
            setSourceId(requestedAlertId);
          } else if (
            requestedEvaluationId &&
            evaluationPayload.items.some(
              (item) => item.evaluation_id === requestedEvaluationId,
            )
          ) {
            setSourceType("evaluation");
            setSourceId(requestedEvaluationId);
          }
        }
      } catch (error) {
        if (!cancelled) {
          setSourceLoadError(
            error instanceof Error
              ? error.message
              : "Investigation sources could not be loaded.",
          );
        }
      } finally {
        if (!cancelled) setSourcesLoading(false);
      }
    }
    void loadSources();
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (!sourceId) return;
    let cancelled = false;
    async function loadHistory() {
      setHistoryLoading(true);
      setHistoryError(null);
      try {
        const query = new URLSearchParams({
          source_type: sourceType,
          source_id: sourceId,
        });
        const response = await fetch(
          `/api/backend/sentinel/investigations?${query.toString()}`,
          { cache: "no-store" },
        );
        const payload = await parseResponse<InvestigationListResponse>(
          response,
        );
        if (!cancelled) setHistory(payload);
      } catch (error) {
        if (!cancelled) {
          setHistoryError(
            error instanceof Error
              ? error.message
              : "Investigation history could not be loaded.",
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
  }, [historyRefresh, sourceId, sourceType]);

  function chooseSourceType(type: InvestigationSourceType) {
    setSourceType(type);
    setSourceId("");
    setReport(null);
    setInvestigationError(null);
  }

  function chooseSource(id: string) {
    setSourceId(id);
    setHistory(null);
    setHistoryError(null);
    setHistoryLoading(false);
    setReport(null);
    setInvestigationError(null);
  }

  async function investigate() {
    if (!sourceId) return;
    if (
      !window.confirm(
        "Run Sentinel analysis? This sends the selected bounded evidence packet to the configured AI provider and may consume AI credits.",
      )
    ) {
      return;
    }
    setInvestigationError(null);
    setIsInvestigating(true);
    try {
      const response = await fetch("/api/backend/sentinel/investigate", {
        method: "POST",
        headers: {
          Accept: "application/json",
          "Content-Type": "application/json",
        },
        body: JSON.stringify(
          sourceType === "alert"
            ? { alert_id: sourceId }
            : { evaluation_id: sourceId },
        ),
        cache: "no-store",
      });
      const payload = await parseResponse<InvestigationReport>(response);
      setReport(payload);
      setHistoryRefresh((value) => value + 1);
    } catch (error) {
      setInvestigationError(
        error instanceof Error
          ? error.message
          : "Sentinel investigation failed.",
      );
    } finally {
      setIsInvestigating(false);
    }
  }

  async function viewPrevious(investigationId: string) {
    setInvestigationError(null);
    setReport(null);
    setIsInvestigating(true);
    try {
      const response = await fetch(
        `/api/backend/sentinel/investigations/${investigationId}`,
        { cache: "no-store" },
      );
      const payload = await parseResponse<InvestigationReport>(response);
      setReport(payload);
    } catch (error) {
      setInvestigationError(
        error instanceof Error
          ? error.message
          : "Investigation report could not be loaded.",
      );
    } finally {
      setIsInvestigating(false);
    }
  }

  useEffect(() => {
    const requestedReportId = new URLSearchParams(window.location.search).get(
      "investigation_id",
    );
    if (!requestedReportId) return;
    const reportId = requestedReportId;

    let cancelled = false;
    async function openLinkedReport() {
      setInvestigationError(null);
      setReport(null);
      setIsInvestigating(true);
      try {
        const response = await fetch(
          `/api/backend/sentinel/investigations/${encodeURIComponent(reportId)}`,
          { cache: "no-store" },
        );
        const payload = await parseResponse<InvestigationReport>(response);
        if (!cancelled) setReport(payload);
      } catch (error) {
        if (!cancelled) {
          setInvestigationError(
            error instanceof Error
              ? error.message
              : "Investigation report could not be loaded.",
          );
        }
      } finally {
        if (!cancelled) setIsInvestigating(false);
      }
    }

    void openLinkedReport();
    return () => {
      cancelled = true;
    };
  }, []);

  const activeSources = sourceType === "alert" ? alerts : evaluations;
  const selectedAlert = alerts.find((item) => item.id === sourceId);
  const selectedEvaluation = evaluations.find(
    (item) => item.evaluation_id === sourceId,
  );
  const selectedMint =
    report?.mint_address ??
    selectedAlert?.mint_address ??
    selectedEvaluation?.mint_address ??
    null;

  return (
    <div className="space-y-6">
      <MetricGrid label="Investigation source">
        <MetricCard
          label="Source"
          value={sourceType === "alert" ? "Alert" : "Evaluation"}
          detail={sourceId ? sourceId.slice(0, 8) : "Not selected"}
        />
        <MetricCard
          label="Mint"
          value={
            selectedMint
              ? `${selectedMint.slice(0, 6)}…${selectedMint.slice(-4)}`
              : "—"
          }
          detail="Mainnet Beta"
        />
        <MetricCard
          label="Evidence"
          value={report ? report.referenced_evidence_ids.length : "—"}
          detail={report ? "Citation-bound" : "Not collected"}
        />
        <MetricCard
          label="AI credits"
          value={report ? "Used" : "0 used"}
          detail="Explicit launch only"
        />
      </MetricGrid>

      <Panel
      id={id}
      title={title}
      description={description}
      badge={
        <span className="rounded-full border border-violet-400/15 bg-violet-400/[0.05] px-2 py-1 text-[9px] font-semibold uppercase tracking-[0.14em] text-violet-300">
          Evidence grounded
        </span>
      }
      action={
        <button
          type="button"
          onClick={() => setHistoryRefresh((value) => value + 1)}
          disabled={!sourceId}
          className="inline-flex items-center gap-1.5 rounded-lg border border-white/[0.08] px-2.5 py-1.5 text-[9px] font-medium uppercase tracking-wider text-slate-500 transition hover:border-white/[0.14] hover:text-slate-300 disabled:opacity-40"
        >
          <RefreshIcon className="h-3.5 w-3.5" />
          History
        </button>
      }
    >
      <div className="border-b border-white/[0.07] p-4 sm:p-5">
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => chooseSourceType("alert")}
            className={`inline-flex items-center gap-2 rounded-lg border px-3 py-2 text-[10px] font-semibold uppercase tracking-wider transition ${
              sourceType === "alert"
                ? "border-cyan-400/20 bg-cyan-400/[0.07] text-cyan-200"
                : "border-white/[0.07] text-slate-500 hover:text-slate-300"
            }`}
          >
            <ShieldAlertIcon className="h-3.5 w-3.5" />
            Persistent alert
          </button>
          <button
            type="button"
            onClick={() => chooseSourceType("evaluation")}
            className={`inline-flex items-center gap-2 rounded-lg border px-3 py-2 text-[10px] font-semibold uppercase tracking-wider transition ${
              sourceType === "evaluation"
                ? "border-cyan-400/20 bg-cyan-400/[0.07] text-cyan-200"
                : "border-white/[0.07] text-slate-500 hover:text-slate-300"
            }`}
          >
            <CaseIcon className="h-3.5 w-3.5" />
            Detection evaluation
          </button>
        </div>

        <div className="mt-3 grid gap-2 sm:grid-cols-[minmax(0,1fr)_auto]">
          <label className="text-[9px] font-semibold uppercase tracking-wider text-slate-600">
            Investigation source
            <select
              value={sourceId}
              disabled={sourcesLoading}
              onChange={(event) => chooseSource(event.target.value)}
              className="mt-1.5 w-full rounded-lg border border-white/[0.08] bg-[#060a11] px-3 py-2.5 text-xs font-normal tracking-normal text-slate-300 focus:border-cyan-400/40 focus:outline-none disabled:opacity-50"
            >
              <option value="">
                {sourcesLoading
                  ? "Loading sources…"
                  : `Select ${sourceType === "alert" ? "an alert" : "an evaluation"}`}
              </option>
              {sourceType === "alert"
                ? alerts.map((item) => (
                    <option key={item.id} value={item.id}>
                      {item.title} · {item.mint_address.slice(0, 8)}… ·{" "}
                      {item.current_status}
                    </option>
                  ))
                : evaluations.map((item) => (
                    <option
                      key={item.evaluation_id}
                      value={item.evaluation_id}
                    >
                      {item.overall_status.replaceAll("_", " ")} ·{" "}
                      {item.mint_address.slice(0, 8)}… ·{" "}
                      {formatTimestamp(item.observed_at)}
                    </option>
                  ))}
            </select>
          </label>
          <button
            type="button"
            onClick={() => void investigate()}
            disabled={!sourceId || isInvestigating}
            className="self-end rounded-lg border border-violet-300/20 bg-violet-300 px-4 py-2.5 text-xs font-semibold text-slate-950 transition hover:bg-violet-200 disabled:cursor-wait disabled:opacity-50"
          >
            <span className="inline-flex items-center gap-2">
              <InvestigationIcon className="h-4 w-4" />
              {isInvestigating ? "Investigating…" : "Run Sentinel"}
            </span>
          </button>
        </div>
        <p className="mt-2 text-[10px] leading-4 text-slate-600">
          Sentinel receives only bounded stored Watchtower evidence. It cannot
          fetch new blockchain data, alter alerts, or create a safe/malicious
          verdict.
        </p>
        {sourceLoadError ? (
          <p role="alert" className="mt-2 text-[10px] text-rose-300">
            {sourceLoadError}
          </p>
        ) : null}
      </div>

      {sourceId ? (
        <div className="grid gap-3 border-b border-white/[0.07] px-4 py-3 sm:px-5 lg:grid-cols-[minmax(0,1fr)_minmax(260px,.55fr)]">
          <div>
            <p className="text-[9px] font-semibold uppercase tracking-wider text-slate-600">
              Selected source
            </p>
            <p className="mt-1 text-xs text-slate-400">
              {sourceType === "alert"
                ? alerts.find((item) => item.id === sourceId)?.title
                : evaluations.find(
                    (item) => item.evaluation_id === sourceId,
                  )?.overall_status.replaceAll("_", " ")}
            </p>
          </div>
          <div>
            <div className="flex items-center justify-between gap-2">
              <p className="text-[9px] font-semibold uppercase tracking-wider text-slate-600">
                Previous reports
              </p>
              <span className="text-[9px] text-slate-600">
                {history?.total ?? "—"}
              </span>
            </div>
            {historyLoading ? (
              <p className="mt-1 text-[10px] text-slate-600">Loading history…</p>
            ) : historyError ? (
              <p role="alert" className="mt-1 text-[10px] text-rose-300">
                {historyError}
              </p>
            ) : history && history.items.length > 0 ? (
              <div className="mt-1 flex flex-wrap gap-1.5">
                {history.items.map((item) => (
                  <button
                    key={item.investigation_id}
                    type="button"
                    onClick={() => void viewPrevious(item.investigation_id)}
                    className="rounded border border-white/[0.07] px-2 py-1 text-[9px] text-slate-500 hover:border-cyan-400/20 hover:text-cyan-300"
                  >
                    {formatTimestamp(item.created_at)} · {item.confidence_level}
                  </button>
                ))}
              </div>
            ) : (
              <p className="mt-1 text-[10px] text-slate-600">
                No prior investigation reports.
              </p>
            )}
          </div>
        </div>
      ) : null}

      <div aria-live="polite" aria-busy={isInvestigating}>
        {investigationError ? (
          <div
            role="alert"
            className="flex min-h-44 flex-col items-center justify-center px-6 py-10 text-center"
          >
            <ShieldAlertIcon className="h-5 w-5 text-rose-300" />
            <p className="mt-3 text-sm font-medium text-rose-200">
              Investigation unavailable
            </p>
            <p className="mt-1 max-w-md text-xs leading-5 text-slate-500">
              {investigationError}
            </p>
          </div>
        ) : isInvestigating && !report ? (
          <div className="flex min-h-44 items-center justify-center gap-3 px-6 py-10 text-xs font-medium text-violet-300">
            <span className="h-4 w-4 animate-spin rounded-full border-2 border-violet-300/20 border-t-violet-300" />
            Validating evidence-grounded analysis
          </div>
        ) : report ? (
          <InvestigationReportView report={report} />
        ) : (
          <EmptyState
            icon={<IntelligenceIcon className="h-5 w-5" />}
            title="No Sentinel report selected"
            description={
              sourceId
                ? "Run an investigation or open a previous report."
                : activeSources.length === 0
                  ? "No source records are available for this investigation type."
                  : "Choose an alert or historical evaluation to begin."
            }
          />
        )}
      </div>
      </Panel>

      <EvidenceNotice title="Assistance only">
        Verified observations remain separate from AI-generated analysis. No
        report creates an automatic token verdict.
      </EvidenceNotice>
    </div>
  );
}
