"use client";

import { useState, type FormEvent } from "react";

import { IntelligenceIcon, InvestigationIcon, ShieldAlertIcon } from "@/components/dashboard/icons";
import { EmptyState, Panel } from "@/components/dashboard/panel";
import type { DetectionResponse, RuleStatus } from "@/lib/api/detection-types";
import type { ApiErrorResponse } from "@/lib/api/watchtower-types";
import { solanaNetworkLabel } from "@/lib/solana-networks";

const BASE58_MINT = /^[1-9A-HJ-NP-Za-km-z]{32,44}$/;

const severityStyles = {
  critical: "border-rose-400/25 bg-rose-400/[0.07] text-rose-200",
  high: "border-orange-400/25 bg-orange-400/[0.06] text-orange-200",
  medium: "border-amber-400/20 bg-amber-400/[0.05] text-amber-200",
  low: "border-cyan-400/15 bg-cyan-400/[0.04] text-cyan-200",
  info: "border-slate-500/15 bg-slate-500/[0.04] text-slate-300",
} as const;

const statusStyles: Record<RuleStatus, string> = {
  alert: "text-rose-300",
  clear: "text-emerald-300",
  insufficient_data: "text-amber-300",
  not_evaluated: "text-slate-400",
  stale: "text-violet-300",
};

function DetectionResult({ result }: { result: DetectionResponse }) {
  return (
    <div className="border-t border-white/[0.07] p-4 sm:p-5">
      <div className="flex flex-col gap-3 rounded-xl border border-white/[0.07] bg-[#080d16]/70 p-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <p className="text-[9px] font-semibold uppercase tracking-[0.16em] text-slate-600">
            Evaluation result
          </p>
          <p className="mt-1 text-sm font-semibold text-slate-200">
            {result.overall_status === "alerts_present"
              ? `${result.alerts.length} deterministic alert${result.alerts.length === 1 ? "" : "s"}`
              : result.overall_status === "no_alerts"
                ? "No rule alerts"
                : "Insufficient evidence"}
          </p>
        </div>
        <div className="flex flex-wrap gap-2 text-[9px] uppercase tracking-wider text-slate-500">
          <span className="rounded-full border border-white/[0.07] px-2 py-1">
            {solanaNetworkLabel(result.network)}
          </span>
          <span className="rounded-full border border-white/[0.07] px-2 py-1">
            Holder data: {result.evidence.holder_coverage}
          </span>
          <span className="rounded-full border border-white/[0.07] px-2 py-1">
            Market match: {result.evidence.market_network_matches ? "yes" : "no"}
          </span>
        </div>
      </div>

      {result.alerts.length > 0 ? (
        <div className="mt-4 grid gap-3">
          {result.alerts.map((alert) => (
            <article
              key={alert.alert_id}
              className={`rounded-xl border p-4 ${severityStyles[alert.severity]}`}
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <p className="font-mono text-[9px] uppercase tracking-wider opacity-70">
                    {alert.rule_id} · v{alert.rule_version}
                  </p>
                  <h4 className="mt-1 text-sm font-semibold">{alert.title}</h4>
                </div>
                <span className="rounded-full border border-current/20 px-2 py-1 text-[9px] font-semibold uppercase tracking-wider">
                  {alert.severity}
                </span>
              </div>
              <p className="mt-2 text-xs leading-5 text-slate-400">{alert.description}</p>
              <dl className="mt-3 grid gap-1 text-[10px] sm:grid-cols-2">
                {Object.entries(alert.observed_facts).map(([key, value]) => (
                  <div key={key} className="rounded border border-white/[0.06] bg-black/10 p-2">
                    <dt className="text-slate-600">{key}</dt>
                    <dd className="mt-1 break-all font-mono text-slate-400">
                      {typeof value === "string" ? value : JSON.stringify(value)}
                    </dd>
                  </div>
                ))}
              </dl>
              <div className="mt-3 flex flex-wrap gap-2">
                <span className="rounded-full border border-white/[0.08] px-2 py-1 text-[9px] uppercase tracking-wider text-slate-500">
                  {alert.evidence_completeness}
                </span>
                <span className="rounded-full border border-white/[0.08] px-2 py-1 text-[9px] uppercase tracking-wider text-slate-500">
                  No automatic verdict
                </span>
              </div>
              {alert.contextual_indicators.length > 0 ? (
                <ul className="mt-3 list-disc space-y-1 pl-4 text-[10px] leading-5 text-slate-500">
                  {alert.contextual_indicators.map((item) => <li key={item}>{item}</li>)}
                </ul>
              ) : null}
            </article>
          ))}
        </div>
      ) : (
        <div className="mt-4 rounded-xl border border-white/[0.06] p-4 text-xs text-slate-500">
          No deterministic alert was produced. Review rule outcomes and coverage below.
        </div>
      )}

      <section className="mt-4 overflow-x-auto rounded-xl border border-white/[0.07]">
        <table className="w-full min-w-[650px] text-left text-[10px]">
          <caption className="sr-only">Deterministic rule outcomes</caption>
          <thead className="border-b border-white/[0.07] bg-white/[0.02] text-[9px] uppercase tracking-wider text-slate-600">
            <tr>
              <th scope="col" className="px-3 py-3">Rule</th>
              <th scope="col" className="px-3 py-3">Outcome</th>
              <th scope="col" className="px-3 py-3">Evidence</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-white/[0.05]">
            {result.rule_results.map((rule) => (
              <tr key={rule.rule_id}>
                <td className="px-3 py-3">
                  <p className="font-mono text-slate-400">{rule.rule_id}</p>
                  <p className="mt-1 text-slate-500">{rule.summary}</p>
                  {rule.rule_id === "TRADING_ANOMALY" ? (
                    <p className="mt-1 text-[9px] leading-4 text-slate-600">
                      Uses historical deviation and volume-to-liquidity
                      turnover; absolute volume alone is context only.
                    </p>
                  ) : null}
                </td>
                <td className={`px-3 py-3 font-semibold uppercase ${statusStyles[rule.status]}`}>
                  {rule.status.replaceAll("_", " ")}
                </td>
                <td className="px-3 py-3 text-slate-500">{rule.evidence_completeness}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      {result.evidence.data_warnings.length > 0 ? (
        <div className="mt-4 rounded-xl border border-amber-400/10 bg-amber-400/[0.025] p-4">
          <p className="text-[10px] font-semibold uppercase tracking-wider text-amber-300">Evidence warnings</p>
          <ul className="mt-2 space-y-1 text-[10px] leading-5 text-slate-500">
            {result.evidence.data_warnings.map((warning) => <li key={warning}>{warning}</li>)}
          </ul>
        </div>
      ) : null}

      <footer className="mt-4 flex flex-col gap-1 border-t border-white/[0.06] pt-3 text-[9px] uppercase tracking-wider text-slate-600 sm:flex-row sm:justify-between">
        <span>{solanaNetworkLabel(result.network)} · {result.rpc_host}</span>
        <span>Observed {new Date(result.observed_at).toLocaleString()}</span>
      </footer>
    </div>
  );
}

export function DetectionConsole() {
  const [mintAddress, setMintAddress] = useState("");
  const [fieldError, setFieldError] = useState<string | null>(null);
  const [requestError, setRequestError] = useState<string | null>(null);
  const [result, setResult] = useState<DetectionResponse | null>(null);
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
      const response = await fetch("/api/backend/watchtower/detect", {
        method: "POST",
        headers: { Accept: "application/json", "Content-Type": "application/json" },
        body: JSON.stringify({ mintAddress: address }),
        cache: "no-store",
      });
      const payload = (await response.json()) as DetectionResponse | ApiErrorResponse;
      if (!response.ok) {
        const errorPayload = payload as ApiErrorResponse;
        throw new Error(errorPayload.error ?? errorPayload.detail ?? "Detection failed.");
      }
      setResult(payload as DetectionResponse);
    } catch (error) {
      setRequestError(error instanceof Error ? error.message : "Detection failed.");
    } finally {
      setIsLoading(false);
    }
  }

  return (
    <Panel
      id="detection-engine"
      title="Detection engine"
      description="Deterministic rules over current Watchtower evidence, with no automatic safe or malicious verdict."
      badge={
        <span className="rounded-full border border-cyan-400/15 bg-cyan-400/[0.05] px-2 py-1 text-[9px] font-semibold uppercase tracking-[0.14em] text-cyan-300">
          Rules v1
        </span>
      }
      action={<span className="text-[9px] uppercase tracking-wider text-slate-600">Evidence-bound</span>}
    >
      <form className="border-b border-white/[0.07] px-4 py-4 sm:px-5" onSubmit={handleSubmit}>
        <label htmlFor="detection-mint-address" className="text-[10px] font-semibold uppercase tracking-[0.16em] text-slate-500">
          Solana token mint
        </label>
        <div className="mt-2 flex flex-col gap-2 sm:flex-row">
          <input
            id="detection-mint-address"
            type="text"
            value={mintAddress}
            autoComplete="off"
            spellCheck={false}
            placeholder="Enter a base58 mint address"
            aria-invalid={fieldError ? true : undefined}
            aria-describedby={fieldError ? "detection-mint-error" : "detection-mint-help"}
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
            {isLoading ? "Evaluating…" : "Run detection"}
          </button>
        </div>
        <p id="detection-mint-help" className="mt-2 text-[10px] leading-4 text-slate-600">
          Rules evaluate only available evidence. Missing, stale or partial data produces an explicit non-result.
        </p>
        {fieldError ? <p id="detection-mint-error" role="alert" className="mt-2 text-[10px] text-rose-300">{fieldError}</p> : null}
      </form>

      <div aria-live="polite" aria-busy={isLoading}>
        {isLoading ? (
          <div className="flex min-h-48 items-center justify-center gap-3 px-6 py-10 text-xs font-medium text-cyan-300">
            <span className="h-4 w-4 animate-spin rounded-full border-2 border-cyan-300/20 border-t-cyan-300" />
            Evaluating deterministic rules
          </div>
        ) : requestError ? (
          <div role="alert" className="flex min-h-48 flex-col items-center justify-center px-6 py-10 text-center">
            <ShieldAlertIcon className="h-5 w-5 text-rose-300" />
            <p className="mt-4 text-sm font-medium text-rose-200">Detection failed</p>
            <p className="mt-1.5 max-w-md text-xs leading-5 text-slate-500">{requestError}</p>
          </div>
        ) : result ? (
          <DetectionResult result={result} />
        ) : (
          <EmptyState
            icon={<IntelligenceIcon className="h-5 w-5" />}
            title="No detection evaluation run"
            description="Run deterministic rules against current mint, holder and market evidence."
          />
        )}
      </div>
    </Panel>
  );
}
