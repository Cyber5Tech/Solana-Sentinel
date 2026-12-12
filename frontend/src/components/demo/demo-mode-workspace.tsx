"use client";

import Link from "next/link";
import { useEffect, useState, type ReactNode } from "react";

import {
  ArrowIcon,
  CaseIcon,
  IntelligenceIcon,
  InvestigationIcon,
  RefreshIcon,
  ShieldAlertIcon,
  TokenIcon,
  WatchlistIcon,
  WatchtowerIcon,
} from "@/components/dashboard/icons";
import {
  EmptyState,
  MetricCard,
  MetricGrid,
  PageHeader,
  Panel,
} from "@/components/dashboard/panel";
import type {
  AlertDetailResponse,
  DetectionEvaluationRecord,
} from "@/lib/api/alerts-types";
import type {
  DetectionResponse,
  RuleResult,
} from "@/lib/api/detection-types";
import type { DemoSummaryResponse } from "@/lib/api/demo-types";
import type { HolderAnalysisResponse } from "@/lib/api/holder-analysis-types";
import type { MintInspectionResponse } from "@/lib/api/mint-inspection-types";
import type { InvestigationReport } from "@/lib/api/sentinel-types";
import {
  buildDemoActionPayload,
  createProviderActionLock,
  describeApiFailure,
} from "@/lib/demo-contract.mjs";
import { solanaNetworkLabel } from "@/lib/solana-networks";

const steps = [
  {
    title: "Briefing",
    eyebrow: "0:00–0:30",
    description: "Meet the Mainnet Beta token and evidence-first workflow.",
  },
  {
    title: "Mint inspection",
    eyebrow: "0:30–1:00",
    description: "Read actual mint authorities and on-chain provenance.",
  },
  {
    title: "Watchtower",
    eyebrow: "1:00–1:45",
    description: "Run one collection that also retrieves market context.",
  },
  {
    title: "Alert lifecycle",
    eyebrow: "1:45–2:20",
    description: "Inspect the persistent finding and its audited status history.",
  },
  {
    title: "Sentinel",
    eyebrow: "2:20–3:10",
    description: "Review a citation-bound investigation already stored in SQLite.",
  },
  {
    title: "Threat intelligence",
    eyebrow: "3:10–3:45",
    description: "Review stored third-party observations without live provider access.",
  },
  {
    title: "Architecture",
    eyebrow: "3:45–4:30",
    description: "See how deterministic evidence and AI analysis stay separated.",
  },
] as const;

async function fetchJson<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, {
    ...init,
    headers: { Accept: "application/json", ...init?.headers },
    cache: "no-store",
  });
  let payload: (T & { detail?: string; error?: string }) | null = null;
  try {
    payload = (await response.json()) as T & {
      detail?: string;
      error?: string;
    };
  } catch {
    if (response.ok) {
      throw new Error("The backend returned a malformed response.");
    }
  }
  if (!response.ok) {
    throw new Error(
      describeApiFailure({
        status: response.status,
        detail: payload?.error ?? payload?.detail,
        retryAfter: response.headers.get("retry-after"),
        fallback: "Demo request failed.",
      }),
    );
  }
  if (payload === null) {
    throw new Error("The backend returned an empty response.");
  }
  return payload;
}

function formatTimestamp(value: string | null) {
  return value ? new Date(value).toLocaleString() : "Not recorded";
}

function ruleTone(status: RuleResult["status"]) {
  if (status === "alert") return "text-amber-300 border-amber-400/20";
  if (status === "clear") return "text-emerald-300 border-emerald-400/20";
  if (status === "stale") return "text-rose-300 border-rose-400/20";
  return "text-slate-400 border-white/[0.08]";
}

function DemoMetric({
  label,
  value,
  icon,
}: {
  label: string;
  value: string | number;
  icon: ReactNode;
}) {
  return (
    <div className="rounded-xl border border-white/[0.07] bg-white/[0.018] p-4">
      <span className="text-cyan-300">{icon}</span>
      <p className="mt-3 text-[9px] font-semibold uppercase tracking-[0.16em] text-slate-500">
        {label}
      </p>
      <p className="mt-1 text-xl font-semibold text-white">{value}</p>
    </div>
  );
}

function DemoCallout({
  title,
  children,
  tone = "cyan",
}: {
  title: string;
  children: ReactNode;
  tone?: "cyan" | "amber" | "rose" | "emerald";
}) {
  const styles = {
    cyan: "border-cyan-400/12 bg-cyan-400/[0.025]",
    amber: "border-amber-400/12 bg-amber-400/[0.025]",
    rose: "border-rose-400/12 bg-rose-400/[0.025]",
    emerald: "border-emerald-400/12 bg-emerald-400/[0.025]",
  };
  return (
    <div className={`rounded-xl border p-4 ${styles[tone]}`}>
      <p className="text-[9px] font-semibold uppercase tracking-[0.16em] text-slate-400">
        {title}
      </p>
      <div className="mt-2 text-xs leading-6 text-slate-400">{children}</div>
    </div>
  );
}

export function DemoModeWorkspace() {
  const [activeStep, setActiveStep] = useState(0);
  const [visited, setVisited] = useState<Set<number>>(() => new Set([0]));
  const [summary, setSummary] = useState<DemoSummaryResponse | null>(null);
  const [summaryError, setSummaryError] = useState<string | null>(null);
  const [summaryLoading, setSummaryLoading] = useState(true);
  const [refreshingSummary, setRefreshingSummary] = useState(false);

  const [mint, setMint] = useState<MintInspectionResponse | null>(null);
  const [mintLoading, setMintLoading] = useState(false);
  const [mintError, setMintError] = useState<string | null>(null);
  const [holders, setHolders] = useState<HolderAnalysisResponse | null>(null);
  const [holdersLoading, setHoldersLoading] = useState(false);
  const [holdersError, setHoldersError] = useState<string | null>(null);

  const [evaluation, setEvaluation] =
    useState<DetectionEvaluationRecord | null>(null);
  const [evaluationError, setEvaluationError] = useState<string | null>(null);
  const [detection, setDetection] = useState<DetectionResponse | null>(null);
  const [detectionLoading, setDetectionLoading] = useState(false);
  const [detectionError, setDetectionError] = useState<string | null>(null);

  const [alertDetail, setAlertDetail] = useState<AlertDetailResponse | null>(
    null,
  );
  const [alertError, setAlertError] = useState<string | null>(null);

  const [investigation, setInvestigation] =
    useState<InvestigationReport | null>(null);
  const [investigationError, setInvestigationError] = useState<string | null>(
    null,
  );
  const [providerLock] = useState(createProviderActionLock);
  const providerBusy =
    mintLoading || holdersLoading || detectionLoading;

  useEffect(() => {
    return () => {
      providerLock.clear();
    };
  }, [providerLock]);

  async function loadSummary() {
    setSummaryError(null);
    try {
      const payload = await fetchJson<DemoSummaryResponse>(
        "/api/backend/demo/summary",
      );
      setSummary(payload);
      return payload;
    } catch (error) {
      setSummaryError(
        error instanceof Error
          ? error.message
          : "Demo records are unavailable.",
      );
      return null;
    } finally {
      setSummaryLoading(false);
      setRefreshingSummary(false);
    }
  }

  useEffect(() => {
    let cancelled = false;
    async function loadInitialSummary() {
      try {
        const payload = await fetchJson<DemoSummaryResponse>(
          "/api/backend/demo/summary",
        );
        if (!cancelled) setSummary(payload);
      } catch (error) {
        if (!cancelled) {
          setSummaryError(
            error instanceof Error
              ? error.message
              : "Demo records are unavailable.",
          );
        }
      } finally {
        if (!cancelled) setSummaryLoading(false);
      }
    }
    void loadInitialSummary();
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (!summary) return;
    let cancelled = false;

    if (activeStep === 3 && summary.latest_alert && !alertDetail) {
      void fetchJson<AlertDetailResponse>(
        `/api/backend/watchtower/alerts/${summary.latest_alert.alert_id}`,
      )
        .then((payload) => {
          if (!cancelled) setAlertDetail(payload);
        })
        .catch((error) => {
          if (!cancelled) {
            setAlertError(
              error instanceof Error
                ? error.message
                : "Stored alert evidence is unavailable.",
            );
          }
        });
    }

    if (activeStep === 4 && summary.latest_investigation && !investigation) {
      void fetchJson<InvestigationReport>(
        `/api/backend/sentinel/investigations/${summary.latest_investigation.investigation_id}`,
      )
        .then((payload) => {
          if (!cancelled) setInvestigation(payload);
        })
        .catch((error) => {
          if (!cancelled) {
            setInvestigationError(
              error instanceof Error
                ? error.message
                : "Stored investigation is unavailable.",
            );
          }
        });
    }

    return () => {
      cancelled = true;
    };
  }, [
    activeStep,
    alertDetail,
    investigation,
    summary,
  ]);

  function goToStep(next: number) {
    const bounded = Math.max(0, Math.min(steps.length - 1, next));
    setActiveStep(bounded);
    setVisited((current) => new Set(current).add(bounded));
  }

  async function inspectMint() {
    const mintAddress = summary?.token.mint_address;
    if (!mintAddress) {
      setMintError("The configured demo mint is not available.");
      return;
    }
    if (!providerLock.tryAcquire("inspect-mint")) return;
    setMintLoading(true);
    setMintError(null);
    setMint(null);
    try {
      const payload = await fetchJson<MintInspectionResponse>(
        "/api/backend/watchtower/inspect-mint",
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(buildDemoActionPayload(mintAddress)),
        },
      );
      setMint(payload);
    } catch (error) {
      setMintError(
        error instanceof Error ? error.message : "Mint inspection failed.",
      );
    } finally {
      setMintLoading(false);
      providerLock.release("inspect-mint");
    }
  }

  async function analyzeHolders() {
    const mintAddress = summary?.token.mint_address;
    if (!mintAddress) {
      setHoldersError("The configured demo mint is not available.");
      return;
    }
    if (!providerLock.tryAcquire("analyze-holders")) return;
    setHoldersLoading(true);
    setHoldersError(null);
    setHolders(null);
    try {
      const payload = await fetchJson<HolderAnalysisResponse>(
        "/api/backend/watchtower/holders",
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(buildDemoActionPayload(mintAddress)),
        },
      );
      setHolders(payload);
    } catch (error) {
      setHoldersError(
        error instanceof Error ? error.message : "Holder analysis failed.",
      );
    } finally {
      setHoldersLoading(false);
      providerLock.release("analyze-holders");
    }
  }

  async function loadStoredEvaluation() {
    if (!summary?.latest_evaluation || evaluation) return;
    setEvaluationError(null);
    try {
      const payload = await fetchJson<DetectionEvaluationRecord>(
        `/api/backend/watchtower/evaluations/${summary.latest_evaluation.evaluation_id}`,
      );
      setEvaluation(payload);
    } catch (error) {
      setEvaluationError(
        error instanceof Error
          ? error.message
          : "Stored detection evaluation is unavailable.",
      );
    }
  }

  async function runDetection() {
    const mintAddress = summary?.token.mint_address;
    if (!mintAddress) {
      setDetectionError("The configured demo mint is not available.");
      return;
    }
    if (!providerLock.tryAcquire("run-detection")) return;
    setDetectionLoading(true);
    setDetectionError(null);
    setDetection(null);
    try {
      const payload = await fetchJson<DetectionResponse>(
        "/api/backend/watchtower/detect",
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(buildDemoActionPayload(mintAddress)),
        },
      );
      setDetection(payload);
      setAlertDetail(null);
      setAlertError(null);
      setRefreshingSummary(true);
      const refreshed = await loadSummary();
      if (refreshed?.latest_evaluation) {
        const detail = await fetchJson<DetectionEvaluationRecord>(
          `/api/backend/watchtower/evaluations/${refreshed.latest_evaluation.evaluation_id}`,
        );
        setEvaluation(detail);
      }
    } catch (error) {
      setDetectionError(
        error instanceof Error ? error.message : "Detection run failed.",
      );
    } finally {
      setDetectionLoading(false);
      providerLock.release("run-detection");
    }
  }

  function renderBriefing() {
    if (summaryLoading) return <DemoLoading label="Reading demo records" />;
    if (summaryError || !summary) {
      return <DemoFailure message={summaryError ?? "Demo records unavailable."} />;
    }
    return (
      <div className="space-y-4">
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
          <DemoMetric
            label="Persistent alerts"
            value={summary.counts.alerts}
            icon={<ShieldAlertIcon className="h-4 w-4" />}
          />
          <DemoMetric
            label="Evaluations"
            value={summary.counts.evaluations}
            icon={<WatchtowerIcon className="h-4 w-4" />}
          />
          <DemoMetric
            label="Investigations"
            value={summary.counts.investigations}
            icon={<InvestigationIcon className="h-4 w-4" />}
          />
          <DemoMetric
            label="Watchlist targets"
            value={summary.counts.watchlist_targets}
            icon={<WatchlistIcon className="h-4 w-4" />}
          />
        </div>
        <DemoCallout title="Demo token" tone="emerald">
          <p className="break-all font-mono text-slate-300">
            {summary.token.mint_address}
          </p>
          <p className="mt-2">
            {summary.token.label} on{" "}
            {solanaNetworkLabel(summary.token.network)}. Displayed records come
            from the local SQLite database or explicit read-only Solana RPC and
            CoinGecko requests. Missing evidence is never treated as a clean
            result.
          </p>
        </DemoCallout>
        <DemoCallout title="What judges will see" tone="cyan">
          Observed token state → deterministic rule outcomes → persistent alert
          lifecycle → citation-bound AI investigation → external intelligence
          status. No automatic safe or malicious verdict is produced.
        </DemoCallout>
        <p className="text-[10px] leading-5 text-slate-500">
          {summary.safety_notice}
        </p>
      </div>
    );
  }

  function renderMintInspection() {
    const demoMint = summary?.token.mint_address;
    return (
      <div className="space-y-4">
        <DemoCallout title="What mint inspection answers" tone="cyan">
          The inspector reads the mint account directly. A present mint
          authority can create more supply. A present freeze authority can
          freeze token accounts. Revoked means no authority address remains.
        </DemoCallout>
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => void inspectMint()}
            disabled={!demoMint || providerBusy}
            className="rounded-lg border border-cyan-300/20 bg-cyan-300 px-4 py-2.5 text-xs font-semibold text-slate-950 disabled:cursor-wait disabled:opacity-50"
          >
            {mintLoading
              ? "Inspecting Mainnet Beta mint..."
              : mint
                ? "Refresh mint inspection"
                : "Inspect Mainnet Beta mint"}
          </button>
          <button
            type="button"
            onClick={() => void analyzeHolders()}
            disabled={!demoMint || providerBusy}
            className="rounded-lg border border-white/[0.1] px-4 py-2.5 text-xs font-semibold text-slate-300 disabled:cursor-wait disabled:opacity-50"
          >
            {holdersLoading ? "Analyzing holders..." : "Analyze largest holders"}
          </button>
        </div>
        {!demoMint ? (
          <DemoFailure message="The configured demo mint is unavailable." />
        ) : null}
        {mintError ? <DemoFailure message={mintError} /> : null}
        {mintLoading ? <DemoLoading label="Reading confirmed mint account" /> : null}
        {mint ? (
          <>
            <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
              <DemoMetric
                label="Mint authority"
                value={authorityLabel(mint.mint_authority.status)}
                icon={<IntelligenceIcon className="h-4 w-4" />}
              />
              <DemoMetric
                label="Freeze authority"
                value={authorityLabel(mint.freeze_authority.status)}
                icon={<TokenIcon className="h-4 w-4" />}
              />
              <DemoMetric
                label="Decimals"
                value={mint.decimals ?? "Unavailable"}
                icon={<CaseIcon className="h-4 w-4" />}
              />
            </div>
            <DemoCallout title="Observed account facts" tone="emerald">
              <dl className="grid gap-2 sm:grid-cols-2">
                <Fact label="Token program" value={mint.account.token_program} />
                <Fact label="Initialized" value={String(mint.is_initialized)} />
                <Fact label="Raw supply" value={mint.supply_raw ?? "Unavailable"} />
                <Fact label="UI supply" value={mint.supply_ui ?? "Unavailable"} />
                <Fact
                  label="Mint authority address"
                  value={mint.mint_authority.address ?? "None"}
                />
                <Fact
                  label="Freeze authority address"
                  value={mint.freeze_authority.address ?? "None"}
                />
              </dl>
            </DemoCallout>
            <DemoCallout title="Evidence provenance" tone="amber">
              {mint.source.name} -{" "}
              {solanaNetworkLabel(mint.source.network)} -{" "}
              {mint.source.rpc_host} - slot {mint.account.slot} -{" "}
              {formatTimestamp(mint.inspected_at)}
            </DemoCallout>
            <p className="text-[10px] leading-5 text-slate-500">
              {mint.supply_note} This observation is not a security verdict.
            </p>
          </>
        ) : null}
        {holdersError ? <DemoFailure message={holdersError} /> : null}
        {holdersLoading ? (
          <DemoLoading label="Reading RPC-provided largest token accounts" />
        ) : null}
        {holders ? (
          <DemoCallout title="Holder coverage" tone="amber">
            <p>
              {holders.coverage.token_accounts_resolved} of{" "}
              {holders.coverage.token_accounts_returned} largest token accounts
              resolved across {holders.coverage.unique_owners_resolved} owners.
              This is partial-by-design and is not a complete holder census.
            </p>
            <p className="mt-2">{holders.coverage.coverage_note}</p>
            <p className="mt-2 text-slate-500">
              {holders.source.name} -{" "}
              {solanaNetworkLabel(holders.source.network)} -{" "}
              {holders.source.rpc_host}
            </p>
          </DemoCallout>
        ) : null}
      </div>
    );
  }

  function renderWatchtower() {
    const rules = detection?.rule_results ?? evaluation?.rule_results ?? [];
    const alerts = detection?.alerts ?? evaluation?.alerts ?? [];
    const warnings = detection?.evidence.data_warnings ?? evaluation?.evidence.data_warnings ?? [];
    return (
      <div className="space-y-4">
        <DemoCallout title="Deterministic engine" tone="cyan">
          Watchtower compares verified account evidence against versioned rules.
          Alert outcomes are distinct from clear results and from rules that
          could not be evaluated because evidence is unavailable.
        </DemoCallout>
        <div className="flex flex-wrap gap-2">
          {summary?.latest_evaluation ? (
            <button
              type="button"
              onClick={() => void loadStoredEvaluation()}
              className="rounded-lg border border-white/[0.08] px-3 py-2 text-[10px] font-semibold uppercase tracking-wider text-slate-300"
            >
              Load stored result
            </button>
          ) : null}
          <button
            type="button"
            onClick={() => void runDetection()}
            disabled={providerBusy}
            className="rounded-lg border border-violet-300/20 bg-violet-300 px-3 py-2 text-[10px] font-semibold uppercase tracking-wider text-slate-950 disabled:cursor-wait disabled:opacity-50"
          >
            {detectionLoading ? "Evaluating…" : "Run detection now"}
          </button>
        </div>
        {evaluationError ? <DemoFailure message={evaluationError} /> : null}
        {detectionError ? <DemoFailure message={detectionError} /> : null}
        {!rules.length ? (
          <p className="text-xs text-slate-500">
            No evaluation is loaded. Run the detection engine explicitly; the
            existing deduplication prevents duplicate alerts.
          </p>
        ) : (
          <div className="grid gap-2 sm:grid-cols-2">
            {rules.map((rule) => (
              <div
                key={rule.rule_id}
                className={`rounded-lg border bg-black/10 p-3 ${ruleTone(rule.status)}`}
              >
                <div className="flex items-center justify-between gap-2">
                  <p className="font-mono text-[9px]">{rule.rule_id}</p>
                  <span className="text-[9px] font-semibold uppercase">
                    {rule.status.replaceAll("_", " ")}
                  </span>
                </div>
                <p className="mt-2 text-[10px] leading-5 text-slate-400">
                  {rule.summary}
                </p>
                <p className="mt-1 text-[9px] uppercase tracking-wider text-slate-500">
                  Evidence: {rule.evidence_completeness}
                </p>
              </div>
            ))}
          </div>
        )}
        {alerts.length > 0 ? (
          <DemoCallout title="Why active mint authority matters" tone="amber">
            The authority can issue additional supply. This is a risk
            indicator, not proof of malicious intent. The alert remains
            separate from unavailable holder, liquidity and market evidence.
          </DemoCallout>
        ) : null}
        {warnings.length > 0 ? (
          <div>
            <p className="text-[9px] font-semibold uppercase tracking-wider text-amber-300/80">
              Evidence warnings
            </p>
            <ul className="mt-1 list-disc pl-4 text-[10px] leading-5 text-amber-100/75">
              {warnings.map((warning) => (
                <li key={warning}>{warning}</li>
              ))}
            </ul>
          </div>
        ) : null}
      </div>
    );
  }

  function renderAlertLifecycle() {
    const alert = alertDetail?.alert ?? summary?.latest_alert ?? null;
    const alertId =
      alert && "alert_id" in alert ? alert.alert_id : alert?.id ?? null;
    return (
      <div className="space-y-4">
        <DemoCallout title="Persistent findings, not a transient console" tone="cyan">
          Alerts are deduplicated by rule, mint and network. Repeated evidence
          updates the same alert record and preserves observation history.
        </DemoCallout>
        {alertError ? <DemoFailure message={alertError} /> : null}
        {!alert ? (
          <EmptyState
            icon={<ShieldAlertIcon className="h-5 w-5" />}
            title="No persistent alert for this mint"
            description="Run Watchtower detection first. Demo Mode will use the resulting existing alert without seeding a duplicate."
          />
        ) : (
          <>
            <div className="rounded-xl border border-amber-400/15 bg-amber-400/[0.025] p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-mono text-[10px] text-amber-200">
                  {alert.rule_id} · v{alert.rule_version}
                </span>
                <span className="rounded-full border border-amber-400/20 px-2 py-1 text-[9px] font-semibold uppercase text-amber-300">
                  {alert.current_status}
                </span>
              </div>
              <h3 className="mt-3 text-base font-semibold text-slate-100">
                {alert.title}
              </h3>
              <p className="mt-1 text-xs leading-5 text-slate-400">
                {alert.description}
              </p>
              <dl className="mt-3 grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
                <Fact label="Severity" value={alert.severity} />
                <Fact label="Evidence" value={alert.evidence_completeness} />
                <Fact label="First seen" value={formatTimestamp(alert.first_seen_at)} />
                <Fact label="Last seen" value={formatTimestamp(alert.last_seen_at)} />
              </dl>
            </div>
            <DemoCallout title="Observed facts" tone="amber">
              <pre className="overflow-auto text-[9px] leading-5 text-slate-300">
                {JSON.stringify(alert.observed_facts, null, 2)}
              </pre>
            </DemoCallout>
            {alertDetail?.status_history ? (
              <div>
                <p className="text-[9px] font-semibold uppercase tracking-wider text-slate-500">
                  Lifecycle history
                </p>
                <div className="mt-2 flex flex-wrap gap-2">
                  {alertDetail.status_history.map((item) => (
                    <span
                      key={item.id}
                      className="rounded border border-white/[0.07] px-2 py-1 text-[9px] text-slate-400"
                    >
                      {item.to_status}
                    </span>
                  ))}
                </div>
              </div>
            ) : null}
            <Link
              href={`/alerts?alert_id=${alertId}`}
              className="inline-flex items-center gap-2 text-[10px] font-semibold uppercase tracking-wider text-cyan-300 hover:text-cyan-200"
            >
              Open full alert record <ArrowIcon className="h-3.5 w-3.5" />
            </Link>
          </>
        )}
      </div>
    );
  }

  function renderSentinel() {
    const stored = investigation
      ? {
          investigation_id: investigation.investigation_id,
          provider: investigation.provider,
          model: investigation.model,
          confidence_level: investigation.confidence_assessment.level,
          investigation_summary: investigation.investigation_summary,
          created_at: investigation.created_at,
        }
      : summary?.latest_investigation ?? null;
    return (
      <div className="space-y-4">
        <DemoCallout title="Explicit AI investigation" tone="cyan">
          Sentinel receives bounded stored Watchtower evidence and returns
          cited analysis. It never fetches new chain data or changes the alert
          lifecycle automatically.
        </DemoCallout>
        {investigationError ? <DemoFailure message={investigationError} /> : null}
        {!stored ? (
          <EmptyState
            icon={<InvestigationIcon className="h-5 w-5" />}
            title="No stored investigation"
            description="Open Sentinel to launch an investigation explicitly. Demo Mode will not consume AI credits automatically."
          />
        ) : (
          <>
            <div className="rounded-xl border border-violet-400/15 bg-violet-400/[0.025] p-4">
              <div className="flex flex-wrap items-center gap-2">
                <span className="rounded-full border border-violet-400/20 px-2 py-1 text-[9px] font-semibold uppercase text-violet-300">
                  {stored.provider} · {stored.model}
                </span>
                <span className="rounded-full border border-emerald-400/15 px-2 py-1 text-[9px] font-semibold uppercase text-emerald-300">
                  Confidence {stored.confidence_level}
                </span>
              </div>
              <p className="mt-3 text-xs leading-6 text-slate-300">
                {stored.investigation_summary}
              </p>
              <p className="mt-3 text-[9px] text-slate-500">
                Created {formatTimestamp(stored.created_at)} · investigation{" "}
                {stored.investigation_id}
              </p>
            </div>
            {investigation ? (
              <div className="grid gap-3 lg:grid-cols-2">
                <DemoCallout title="Evidence gaps" tone="amber">
                  {investigation.evidence_gaps.length > 0 ? (
                    <ul className="list-disc space-y-1 pl-4">
                      {investigation.evidence_gaps.map((gap) => (
                        <li key={gap.description}>{gap.description}</li>
                      ))}
                    </ul>
                  ) : (
                    "No evidence gaps were returned."
                  )}
                </DemoCallout>
                <DemoCallout title="Recommended next steps" tone="cyan">
                  {investigation.recommended_steps.length > 0 ? (
                    <ol className="list-decimal space-y-1 pl-4">
                      {investigation.recommended_steps.map((step) => (
                        <li key={`${step.action}-${step.rationale}`}>
                          {step.action} — {step.rationale}
                        </li>
                      ))}
                    </ol>
                  ) : (
                    "No follow-up steps were returned."
                  )}
                </DemoCallout>
              </div>
            ) : null}
            <Link
              href={
                summary?.latest_alert
                  ? `/sentinel?alert_id=${summary.latest_alert.alert_id}`
                  : "/sentinel"
              }
              className="inline-flex items-center gap-2 text-[10px] font-semibold uppercase tracking-wider text-violet-300 hover:text-violet-200"
            >
              Open Sentinel workspace <ArrowIcon className="h-3.5 w-3.5" />
            </Link>
          </>
        )}
      </div>
    );
  }

  function renderThreatIntelligence() {
    return (
      <div className="space-y-4">
        <DemoCallout title="Historical intelligence only" tone="amber">
          No live token-security provider integration is active. Previously
          stored third-party observations remain readable with their original
          attribution, but missing intelligence is not evidence that a token is
          safe. Watchtower findings remain independent.
        </DemoCallout>
        <Link
          href="/threat-intelligence"
          className="inline-flex items-center gap-2 text-[10px] font-semibold uppercase tracking-wider text-cyan-300 hover:text-cyan-200"
        >
          Open Threat Intelligence workspace{" "}
          <ArrowIcon className="h-3.5 w-3.5" />
        </Link>
      </div>
    );
  }

  function renderArchitecture() {
    const cards = [
      {
        title: "Watchtower",
        label: "Collect + detect",
        body: "Read-only Solana RPC and market evidence feed deterministic, versioned rules. Partial and unavailable evidence stay explicit.",
        icon: <WatchtowerIcon className="h-5 w-5" />,
      },
      {
        title: "Alert Management",
        label: "Persist + review",
        body: "SQLite preserves alert identity, evidence observations, lifecycle history and cross-scan deduplication.",
        icon: <ShieldAlertIcon className="h-5 w-5" />,
      },
      {
        title: "Sentinel",
        label: "Investigate",
        body: "DeepSeek analyzes a bounded evidence packet with citation validation. AI hypotheses never become verified facts.",
        icon: <InvestigationIcon className="h-5 w-5" />,
      },
      {
        title: "Threat Intelligence",
        label: "Historical context",
        body: "Stored third-party claims remain historical evidence with original attribution. No live token-security provider lookup is active.",
        icon: <IntelligenceIcon className="h-5 w-5" />,
      },
    ];
    return (
      <div className="space-y-4">
        <DemoCallout title="Evidence boundary" tone="emerald">
          Watchtower owns direct chain evidence. Sentinel interprets stored
          evidence. Threat Intelligence contributes attributed external claims.
          No layer produces an automatic malicious or safe verdict.
        </DemoCallout>
        <div className="grid gap-3 sm:grid-cols-2">
          {cards.map((card) => (
            <div
              key={card.title}
              className="rounded-xl border border-white/[0.07] bg-white/[0.015] p-4"
            >
              <span className="text-cyan-300">{card.icon}</span>
              <p className="mt-3 text-[9px] font-semibold uppercase tracking-[0.16em] text-slate-500">
                {card.label}
              </p>
              <h3 className="mt-1 text-sm font-semibold text-slate-100">
                {card.title}
              </h3>
              <p className="mt-2 text-[10px] leading-5 text-slate-400">
                {card.body}
              </p>
            </div>
          ))}
        </div>
        <div className="flex flex-wrap gap-2">
          <Link
            href="/watchtower"
            className="rounded-lg border border-white/[0.08] px-3 py-2 text-[10px] font-semibold uppercase tracking-wider text-slate-300 hover:text-white"
          >
            Watchtower
          </Link>
          <Link
            href="/alerts"
            className="rounded-lg border border-white/[0.08] px-3 py-2 text-[10px] font-semibold uppercase tracking-wider text-slate-300 hover:text-white"
          >
            Alerts
          </Link>
          <Link
            href="/sentinel"
            className="rounded-lg border border-white/[0.08] px-3 py-2 text-[10px] font-semibold uppercase tracking-wider text-slate-300 hover:text-white"
          >
            Sentinel
          </Link>
          <Link
            href="/threat-intelligence"
            className="rounded-lg border border-white/[0.08] px-3 py-2 text-[10px] font-semibold uppercase tracking-wider text-slate-300 hover:text-white"
          >
            Threat Intelligence
          </Link>
        </div>
      </div>
    );
  }

  function renderStep() {
    if (activeStep === 0) return renderBriefing();
    if (activeStep === 1) return renderMintInspection();
    if (activeStep === 2) return renderWatchtower();
    if (activeStep === 3) return renderAlertLifecycle();
    if (activeStep === 4) return renderSentinel();
    if (activeStep === 5) return renderThreatIntelligence();
    return renderArchitecture();
  }

  return (
    <div className="ops-page">
      <PageHeader
        title="Guided public demo"
        description="Explore the evidence workflow with explicit provider capacity limits."
        actions={
          <>
            <Link href="/" className="ops-button">
              Exit demo
            </Link>
            <button
              type="button"
              onClick={() => goToStep(activeStep + 1)}
              disabled={activeStep === steps.length - 1}
              className="ops-button ops-button-primary"
            >
              Continue demo
            </button>
          </>
        }
      />

      <MetricGrid label="USDC · Mainnet Beta">
        <MetricCard
          label="Mint"
          value={summary?.token.label.includes("USD") ? "USDC" : summary?.token.label ?? "—"}
          detail="Standard SPL"
        />
        <MetricCard
          label="Steps"
          value={`${visited.size} / ${steps.length}`}
          detail="Walkthrough progress"
        />
        <MetricCard
          label="Alerts"
          value={summary?.counts.alerts ?? "—"}
          detail="Persistent records"
        />
        <MetricCard
          label="AI credits"
          value="Explicit action"
          detail="No automatic investigation"
        />
      </MetricGrid>

      <div className="space-y-5">
      <section className="ops-data-surface">
        <div className="overflow-x-auto border-t border-white/[0.06] bg-[#080d16]/70">
          <ol className="flex min-w-max">
            {steps.map((step, index) => {
              const active = index === activeStep;
              const complete = visited.has(index) && !active;
              return (
                <li key={step.title} className="flex-1">
                  <button
                    type="button"
                    onClick={() => goToStep(index)}
                    className={`relative flex h-full min-w-[155px] flex-col border-r border-white/[0.05] px-3 py-3 text-left ${
                      active
                        ? "bg-cyan-400/[0.055]"
                        : "hover:bg-white/[0.018]"
                    }`}
                  >
                    <span
                      className={`text-[8px] font-semibold uppercase tracking-[0.15em] ${
                        active
                          ? "text-cyan-300"
                          : complete
                            ? "text-emerald-300/70"
                            : "text-slate-600"
                      }`}
                    >
                      {complete ? "Visited" : step.eyebrow}
                    </span>
                    <span
                      className={`mt-1 text-xs font-medium ${
                        active ? "text-white" : "text-slate-400"
                      }`}
                    >
                      {step.title}
                    </span>
                    {active ? (
                      <span className="absolute inset-x-0 bottom-0 h-0.5 bg-cyan-300" />
                    ) : null}
                  </button>
                </li>
              );
            })}
          </ol>
        </div>
      </section>

      <Panel
        title={steps[activeStep].title}
        description={steps[activeStep].description}
        badge={
          <span className="rounded-full border border-white/[0.07] px-2 py-1 text-[9px] font-semibold uppercase tracking-wider text-slate-500">
            Step {activeStep + 1} of {steps.length}
          </span>
        }
        action={
          <button
            type="button"
            onClick={() => {
              setRefreshingSummary(true);
              void loadSummary();
            }}
            disabled={refreshingSummary}
            className="inline-flex items-center gap-1.5 rounded-lg border border-white/[0.08] px-2.5 py-1.5 text-[9px] font-medium uppercase tracking-wider text-slate-500 hover:text-slate-300 disabled:opacity-40"
          >
            <RefreshIcon
              className={`h-3.5 w-3.5 ${refreshingSummary ? "animate-spin" : ""}`}
            />
            Records
          </button>
        }
        className="mt-0"
      >
        <div className="p-4 sm:p-5">{renderStep()}</div>
        <div className="flex flex-col gap-3 border-t border-white/[0.07] px-4 py-3 sm:flex-row sm:items-center sm:justify-between">
          <button
            type="button"
            onClick={() => goToStep(activeStep - 1)}
            disabled={activeStep === 0}
            className="rounded-lg border border-white/[0.08] px-3 py-2 text-[10px] font-semibold uppercase tracking-wider text-slate-400 disabled:opacity-30"
          >
            Previous
          </button>
          <p className="text-center text-[9px] uppercase tracking-[0.14em] text-slate-600">
            Demo never changes alert status automatically
          </p>
          <button
            type="button"
            onClick={() => goToStep(activeStep + 1)}
            disabled={activeStep === steps.length - 1}
            className="rounded-lg border border-cyan-300/20 bg-cyan-300 px-3 py-2 text-[10px] font-semibold uppercase tracking-wider text-slate-950 disabled:opacity-30"
          >
            Next step
          </button>
        </div>
      </Panel>
      </div>
    </div>
  );
}

function Fact({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <dt className="text-[9px] uppercase tracking-wider text-slate-500">
        {label}
      </dt>
      <dd className="mt-1 break-all font-mono text-[10px] text-slate-300">
        {value}
      </dd>
    </div>
  );
}

function authorityLabel(status: "present" | "revoked" | "unknown") {
  if (status === "present") return "Present";
  if (status === "revoked") return "Revoked";
  return "Unknown";
}

function DemoLoading({ label }: { label: string }) {
  return (
    <div className="flex min-h-36 items-center justify-center gap-3 text-xs text-cyan-300">
      <span className="h-4 w-4 animate-spin rounded-full border-2 border-cyan-300/20 border-t-cyan-300" />
      {label}
    </div>
  );
}

function DemoFailure({ message }: { message: string }) {
  return (
    <div
      role="alert"
      className="rounded-xl border border-rose-400/15 bg-rose-400/[0.025] p-4 text-xs leading-5 text-rose-200"
    >
      {message}
    </div>
  );
}
