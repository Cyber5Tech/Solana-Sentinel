"use client";

import { useState, type FormEvent } from "react";

import {
  ContextPanel,
  EvidenceNotice,
  MetricCard,
  MetricGrid,
  SectionHeading,
} from "@/components/dashboard/panel";
import type { DetectionResponse, RuleStatus } from "@/lib/api/detection-types";
import type { ApiErrorResponse } from "@/lib/api/watchtower-types";
import { describeApiFailure } from "@/lib/demo-contract.mjs";
import { solanaNetworkLabel } from "@/lib/solana-networks";
import { useSentinelMint } from "@/lib/use-sentinel-mint";

const BASE58_MINT = /^[1-9A-HJ-NP-Za-km-z]{32,44}$/;

const statusTone: Record<RuleStatus, string> = {
  alert: "text-[var(--sentinel-danger)]",
  clear: "text-[var(--sentinel-success)]",
  insufficient_data: "text-[var(--sentinel-warning)]",
  not_evaluated: "text-[var(--sentinel-text-secondary)]",
  stale: "text-[var(--sentinel-warning)]",
};

function formatTimestamp(value: string): string {
  const parsed = new Date(value);
  return Number.isNaN(parsed.getTime())
    ? value
    : new Intl.DateTimeFormat("en-US", {
        dateStyle: "medium",
        timeStyle: "short",
      }).format(parsed);
}

function resultLabel(status: DetectionResponse["overall_status"]): string {
  if (status === "alerts_present") return "Alerts present";
  if (status === "no_alerts") return "No rule alerts";
  return "Insufficient evidence";
}

function coverageLabel(result: DetectionResponse): string {
  const available = [
    result.evidence.mint_available,
    result.evidence.holder_analysis_available,
    result.evidence.market_data_available,
  ].filter(Boolean).length;
  return `${available}/3 sources`;
}

export function DetectionConsole() {
  const [mintAddress, setMintAddress] = useSentinelMint();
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
        headers: {
          Accept: "application/json",
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ mintAddress: address }),
        cache: "no-store",
      });
      const payload = (await response.json()) as
        | DetectionResponse
        | ApiErrorResponse;
      if (!response.ok) {
        const errorPayload = payload as ApiErrorResponse;
        throw new Error(
          describeApiFailure({
            status: response.status,
            detail: errorPayload.error ?? errorPayload.detail,
            retryAfter: response.headers.get("retry-after"),
            fallback: "Detection failed.",
          }),
        );
      }
      setResult(payload as DetectionResponse);
    } catch (error) {
      setRequestError(
        error instanceof Error ? error.message : "Detection failed.",
      );
    } finally {
      setIsLoading(false);
    }
  }

  return (
    <div className="space-y-6">
      <MetricGrid label="Analysis workflow">
        <MetricCard
          label="Network"
          value={result ? solanaNetworkLabel(result.network) : "Mainnet Beta"}
          detail="Active runtime"
        />
        <MetricCard
          label="Evaluation"
          value={result ? resultLabel(result.overall_status) : "Not run"}
          detail={result ? result.rpc_host : "Awaiting a mint"}
        />
        <MetricCard
          label="Alerts"
          value={result ? result.alerts.length : "—"}
          detail={result ? `${result.deduplicated_alert_count} deduplicated` : "No automatic verdict"}
        />
        <MetricCard
          label="Evidence"
          value={result ? coverageLabel(result) : "—"}
          detail={result ? `Holder coverage ${result.evidence.holder_coverage}` : "Rules require evidence"}
        />
      </MetricGrid>

      <section className="space-y-3">
        <SectionHeading
          title="Mint target"
          description="Run deterministic rules over mint, holder and market evidence."
        />
        <form onSubmit={handleSubmit} className="space-y-2">
          <label
            htmlFor="detection-mint-address"
            className="text-[10px] font-medium uppercase tracking-[0.08em] text-[var(--sentinel-text-muted)]"
          >
            Solana mint address
          </label>
          <div className="flex flex-col gap-2 sm:flex-row">
            <input
              id="detection-mint-address"
              type="text"
              value={mintAddress}
              autoComplete="off"
              spellCheck={false}
              placeholder="Enter a Mainnet Beta mint address"
              aria-invalid={fieldError ? true : undefined}
              aria-describedby={fieldError ? "detection-mint-error" : undefined}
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
              {isLoading ? "Running detection…" : "Run detection"}
            </button>
          </div>
          {fieldError ? (
            <p id="detection-mint-error" role="alert" className="text-[10px] text-[var(--sentinel-danger)]">
              {fieldError}
            </p>
          ) : null}
        </form>
      </section>

      {requestError ? (
        <div role="alert" className="ops-notice border-[var(--sentinel-danger)] bg-[var(--sentinel-danger-bg)]">
          <div>
            <p className="font-medium text-[var(--sentinel-text)]">
              Detection failed
            </p>
            <p className="mt-1">{requestError}</p>
          </div>
        </div>
      ) : null}

      <section className="space-y-3">
        <SectionHeading
          title="Latest detection"
          description="Rule outcomes remain separate from third-party context."
        />
        <div className="ops-evidence-layout">
          <div className="ops-data-surface overflow-x-auto">
            <table className="ops-table min-w-[700px]">
              <caption className="sr-only">Deterministic rule outcomes</caption>
              <thead>
                <tr>
                  <th scope="col">Outcome</th>
                  <th scope="col">Rule</th>
                  <th scope="col">Evidence</th>
                  <th scope="col" className="text-right">Observed</th>
                </tr>
              </thead>
              <tbody>
                {isLoading ? (
                  <tr>
                    <td colSpan={4} className="py-10 text-center text-xs text-[var(--sentinel-accent)]">
                      Evaluating deterministic rules…
                    </td>
                  </tr>
                ) : result?.rule_results.length ? (
                  result.rule_results.map((rule) => (
                    <tr key={rule.rule_id}>
                      <td className={`whitespace-nowrap text-[11px] font-semibold uppercase ${statusTone[rule.status]}`}>
                        {rule.status.replaceAll("_", " ")}
                      </td>
                      <td>
                        <p className="font-medium text-[var(--sentinel-text)]">
                          {rule.title}
                        </p>
                        <p className="mt-1 text-[11px] text-[var(--sentinel-text-muted)]">
                          {rule.summary}
                        </p>
                      </td>
                      <td className="text-[11px] text-[var(--sentinel-text-secondary)]">
                        {rule.evidence_completeness}
                      </td>
                      <td className="whitespace-nowrap text-right font-mono text-[11px]">
                        {formatTimestamp(result.observed_at)}
                      </td>
                    </tr>
                  ))
                ) : (
                  <tr>
                    <td colSpan={4} className="py-10 text-center text-xs text-[var(--sentinel-text-muted)]">
                      No detection evaluation has been run.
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
                <dt className="text-xs text-[var(--sentinel-text-secondary)]">Workflow</dt>
                <dd className="mt-1 text-[13px]">Inspect → holders → market → detect</dd>
              </div>
              <div>
                <dt className="text-xs text-[var(--sentinel-text-secondary)]">Last run</dt>
                <dd className="mt-1 text-[13px]">
                  {result ? formatTimestamp(result.observed_at) : "Not run"}
                </dd>
              </div>
              <div>
                <dt className="text-xs text-[var(--sentinel-text-secondary)]">Coverage</dt>
                <dd className="mt-1 text-[13px]">
                  {result ? coverageLabel(result) : "Awaiting evidence"}
                </dd>
              </div>
            </dl>
          </ContextPanel>
        </div>
      </section>

      {result?.alerts.length ? (
        <section className="space-y-3">
          <SectionHeading
            title="Deterministic alerts"
            description="Findings are observations and contextual indicators, not token verdicts."
          />
          <div className="grid gap-2">
            {result.alerts.map((alert) => (
              <article key={alert.alert_id} className="ops-data-surface p-4">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <p className="text-[13px] font-medium text-[var(--sentinel-text)]">
                      {alert.title}
                    </p>
                    <p className="mt-1 text-[11px] text-[var(--sentinel-text-muted)]">
                      {alert.rule_id} · v{alert.rule_version}
                    </p>
                  </div>
                  <span className={`ops-status ${statusTone.alert}`}>
                    {alert.severity}
                  </span>
                </div>
                <p className="mt-2 text-xs leading-5 text-[var(--sentinel-text-secondary)]">
                  {alert.description}
                </p>
              </article>
            ))}
          </div>
        </section>
      ) : null}

      <EvidenceNotice title="No automatic verdict">
        Evidence is not a safety score. Missing, stale or partial evidence
        remains explicit.
      </EvidenceNotice>
    </div>
  );
}
