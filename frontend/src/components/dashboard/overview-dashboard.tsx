"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import type {
  AlertListResponse,
  AlertRecord,
  DetectionEvaluationListResponse,
} from "@/lib/api/alerts-types";
import type { SystemCapabilitiesResponse } from "@/lib/api/capabilities-types";
import type {
  InvestigationListResponse,
  InvestigationSummary,
} from "@/lib/api/sentinel-types";
import { solanaNetworkLabel } from "@/lib/solana-networks";

import {
  ContextPanel,
  EvidenceNotice,
  MetricCard,
  MetricGrid,
  PageHeader,
  SectionHeading,
} from "./panel";

type OverviewData = {
  capabilities: SystemCapabilitiesResponse | null;
  alerts: AlertListResponse | null;
  evaluations: DetectionEvaluationListResponse | null;
  investigations: InvestigationListResponse | null;
};

const emptyData: OverviewData = {
  capabilities: null,
  alerts: null,
  evaluations: null,
  investigations: null,
};

const dateTime = new Intl.DateTimeFormat("en-US", {
  dateStyle: "medium",
  timeStyle: "short",
});

function formatTimestamp(value: string): string {
  const parsed = new Date(value);
  return Number.isNaN(parsed.getTime()) ? value : dateTime.format(parsed);
}

function shortAddress(value: string): string {
  return value.length > 12
    ? `${value.slice(0, 6)}…${value.slice(-4)}`
    : value;
}

function statusTone(value: string): string {
  const normalized = value.toLowerCase();
  if (normalized.includes("critical") || normalized.includes("high")) {
    return "text-[var(--sentinel-danger)]";
  }
  if (
    normalized.includes("medium") ||
    normalized.includes("warning") ||
    normalized.includes("new") ||
    normalized.includes("investigating")
  ) {
    return "text-[var(--sentinel-warning)]";
  }
  if (normalized.includes("info") || normalized.includes("confirmed")) {
    return "text-[var(--sentinel-info)]";
  }
  return "text-[var(--sentinel-text-secondary)]";
}

function ActivityRow({
  severity,
  activity,
  token,
  status,
  observed,
  href,
}: {
  severity: string;
  activity: string;
  token: string;
  status: string;
  observed: string;
  href: string;
}) {
  return (
    <tr className="hover:bg-[var(--sentinel-surface-hover)]">
      <td className={`whitespace-nowrap text-[11px] font-semibold uppercase ${statusTone(severity)}`}>
        {severity}
      </td>
      <td>
        <Link
          href={href}
          className="ops-link font-normal text-[var(--sentinel-text)] hover:text-[var(--sentinel-accent)]"
        >
          {activity}
        </Link>
      </td>
      <td className="font-mono text-[11px] text-[var(--sentinel-text-secondary)]">
        {shortAddress(token)}
      </td>
      <td className={`text-[11px] font-medium ${statusTone(status)}`}>
        {status.replaceAll("_", " ")}
      </td>
      <td className="whitespace-nowrap text-right font-mono text-[11px] text-[var(--sentinel-text-secondary)]">
        {observed}
      </td>
    </tr>
  );
}

function alertActivity(alert: AlertRecord) {
  return (
    <ActivityRow
      key={alert.id}
      severity={alert.severity}
      activity={alert.title}
      token={alert.mint_address}
      status={alert.current_status}
      observed={formatTimestamp(alert.last_seen_at)}
      href={`/alerts?alert_id=${alert.id}`}
    />
  );
}

function investigationActivity(investigation: InvestigationSummary) {
  return (
    <ActivityRow
      key={investigation.investigation_id}
      severity={investigation.confidence_level}
      activity={investigation.investigation_summary}
      token={investigation.mint_address}
      status="confirmed"
      observed={formatTimestamp(investigation.created_at)}
      href={`/investigations?investigation_id=${investigation.investigation_id}`}
    />
  );
}

export function OverviewDashboard() {
  const [data, setData] = useState<OverviewData>(emptyData);
  const [isLoading, setIsLoading] = useState(true);
  const [hasLoadError, setHasLoadError] = useState(false);
  const [refreshToken, setRefreshToken] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 10_000);
    let active = true;

    async function loadOverview() {
      setIsLoading(true);
      setHasLoadError(false);
      const endpoints = [
        "/api/backend/system/capabilities",
        "/api/backend/watchtower/alerts?limit=5",
        "/api/backend/watchtower/evaluations?limit=5",
        "/api/backend/sentinel/investigations?limit=4",
      ] as const;
      const results = await Promise.allSettled(
        endpoints.map(async (endpoint) => {
          const response = await fetch(endpoint, {
            cache: "no-store",
            headers: { Accept: "application/json" },
            signal: controller.signal,
          });
          if (!response.ok) {
            throw new Error(`Request failed: ${response.status}`);
          }
          return response.json() as Promise<unknown>;
        }),
      );

      if (!active) return;
      const [capabilities, alerts, evaluations, investigations] = results;
      setData({
        capabilities:
          capabilities.status === "fulfilled"
            ? (capabilities.value as SystemCapabilitiesResponse)
            : null,
        alerts:
          alerts.status === "fulfilled"
            ? (alerts.value as AlertListResponse)
            : null,
        evaluations:
          evaluations.status === "fulfilled"
            ? (evaluations.value as DetectionEvaluationListResponse)
            : null,
        investigations:
          investigations.status === "fulfilled"
            ? (investigations.value as InvestigationListResponse)
            : null,
      });
      setHasLoadError(results.every((result) => result.status === "rejected"));
      setIsLoading(false);
    }

    void loadOverview().finally(() => clearTimeout(timeout));
    return () => {
      active = false;
      clearTimeout(timeout);
      controller.abort();
    };
  }, [refreshToken]);

  const capabilities = data.capabilities;
  const alerts = data.alerts?.items ?? [];
  const investigations = data.investigations?.items ?? [];
  const activityRows = [
    ...alerts.map(alertActivity),
    ...investigations.map(investigationActivity),
  ].slice(0, 4);
  const latestEvaluation = data.evaluations?.items[0] ?? null;
  const latestInvestigation = investigations[0] ?? null;

  return (
    <div className="ops-page">
      <PageHeader
        title="Operational overview"
        description="Monitor system posture, investigations, alerts and evidence coverage."
        actions={
          <>
            <Link href="/investigations" className="ops-button">
              View history
            </Link>
            <button
              type="button"
              onClick={() => setRefreshToken((value) => value + 1)}
              disabled={isLoading}
              className="ops-button ops-button-primary"
            >
              {isLoading ? "Refreshing…" : "Refresh status"}
            </button>
          </>
        }
      />

      <div className="grid min-w-0 gap-6">
        <MetricGrid label="System posture">
          <MetricCard
            label="Network"
            value={
              capabilities
                ? solanaNetworkLabel(capabilities.rpc.network)
                : "Unavailable"
            }
            detail={
              capabilities
                ? capabilities.rpc.host
                : "Capability status unavailable"
            }
          />
          <MetricCard
            label="RPC"
            value={capabilities ? "Configured" : "Unavailable"}
            detail={
              capabilities
                ? `Runtime config · ${capabilities.rpc.timeout_seconds}s · ${capabilities.rpc.max_attempts} attempts`
                : "No sanitized runtime response"
            }
          />
          <MetricCard
            label="AI provider"
            value={
              capabilities
                ? capabilities.ai.credentials_configured
                  ? "Configured"
                  : "Not configured"
                : "Unavailable"
            }
            detail={
              capabilities
                ? `${capabilities.ai.provider} · ${capabilities.ai.model}`
                : "Explicit action only"
            }
          />
          <MetricCard
            label="Market data"
            value={
              capabilities
                ? capabilities.coingecko.credentials_configured
                  ? "Configured"
                  : "Not configured"
                : "Unavailable"
            }
            detail="Health unverified"
          />
        </MetricGrid>

        <section className="space-y-3">
          <SectionHeading
            title="Recent operational activity"
            description="Persistent alerts and investigations ordered by latest observation."
            action={
              <Link
                href="/alerts"
                className="text-[11px] font-medium text-[var(--sentinel-accent)]"
              >
                View all
              </Link>
            }
          />
          {hasLoadError ? (
            <div role="alert" className="rounded-md border border-[var(--sentinel-danger)] px-4 py-3 text-xs text-[var(--sentinel-danger)]">
              The backend could not be reached. No service state is inferred.
            </div>
          ) : null}
          <div className="ops-evidence-layout">
            <div className="ops-data-surface overflow-x-auto">
              <table className="ops-table min-w-[720px]">
                <caption className="sr-only">
                  Recent security alerts and investigations
                </caption>
                <thead>
                  <tr>
                    <th scope="col">Severity</th>
                    <th scope="col">Activity</th>
                    <th scope="col">Token</th>
                    <th scope="col">Status</th>
                    <th scope="col" className="text-right">Observed</th>
                  </tr>
                </thead>
                <tbody>
                  {activityRows.length > 0 ? (
                    activityRows
                  ) : (
                    <tr>
                      <td colSpan={5} className="py-10 text-center text-xs text-[var(--sentinel-text-muted)]">
                        {isLoading
                          ? "Loading operational activity…"
                          : "No persistent alerts or investigations are available."}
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
                  <dt className="text-xs text-[var(--sentinel-text-secondary)]">
                    Latest evaluation
                  </dt>
                  <dd className="mt-1 text-[13px] text-[var(--sentinel-text)]">
                    {latestEvaluation
                      ? `${latestEvaluation.alert_count} alerts · ${latestEvaluation.insufficient_rule_count} insufficient`
                      : isLoading
                        ? "Loading…"
                        : "No evaluation stored"}
                  </dd>
                </div>
                <div>
                  <dt className="text-xs text-[var(--sentinel-text-secondary)]">
                    Latest investigation
                  </dt>
                  <dd className="mt-1 text-[13px] text-[var(--sentinel-text)]">
                    {latestInvestigation
                      ? `${latestInvestigation.investigation_id.slice(0, 8)} · ${latestInvestigation.confidence_level} confidence`
                      : "No investigation stored"}
                  </dd>
                </div>
                <div>
                  <dt className="text-xs text-[var(--sentinel-text-secondary)]">
                    Operational note
                  </dt>
                  <dd className="mt-1 text-[13px] text-[var(--sentinel-text)]">
                    Provider health is not assumed
                  </dd>
                </div>
              </dl>
            </ContextPanel>
          </div>
        </section>

        <EvidenceNotice title="Evidence first">
          Observations, analytical claims and limitations remain distinct
          throughout the product.
        </EvidenceNotice>
      </div>
    </div>
  );
}
