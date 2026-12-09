"use client";

import { useEffect, useState, type FormEvent } from "react";

import {
  RefreshIcon,
  ShieldAlertIcon,
} from "@/components/dashboard/icons";
import { EmptyState, Panel } from "@/components/dashboard/panel";
import type {
  AlertDetailResponse,
  AlertListResponse,
  AlertRecord,
  AlertSeverity,
  AlertStatus,
  SolanaNetwork,
} from "@/lib/api/alerts-types";
import { solanaNetworkLabel } from "@/lib/solana-networks";

const STATUS_OPTIONS: AlertStatus[] = [
  "NEW",
  "ACKNOWLEDGED",
  "INVESTIGATING",
  "RESOLVED",
];
const NETWORK_OPTIONS: SolanaNetwork[] = [
  "mainnet-beta",
  "devnet",
  "testnet",
  "custom",
];
const RULE_OPTIONS = [
  ["", "All rules"],
  ["ACTIVE_MINT_AUTHORITY", "Active mint authority"],
  ["ACTIVE_FREEZE_AUTHORITY", "Active freeze authority"],
  ["HOLDER_CONCENTRATION", "Holder concentration"],
  ["LIQUIDITY_RISK", "Observed liquidity"],
  ["TRADING_ANOMALY", "Trading activity"],
  ["TOKEN_EXTENSION_REVIEW", "Token extension review"],
] as const;

const statusStyles: Record<AlertStatus, string> = {
  NEW: "border-rose-400/20 bg-rose-400/[0.06] text-rose-200",
  ACKNOWLEDGED: "border-amber-400/20 bg-amber-400/[0.05] text-amber-200",
  INVESTIGATING:
    "border-cyan-400/20 bg-cyan-400/[0.05] text-cyan-200",
  RESOLVED: "border-emerald-400/20 bg-emerald-400/[0.05] text-emerald-200",
};

const severityStyles: Record<AlertSeverity, string> = {
  critical: "text-rose-300",
  high: "text-orange-300",
  medium: "text-amber-300",
  low: "text-cyan-300",
  info: "text-slate-300",
};

function formatTimestamp(value: string) {
  return new Date(value).toLocaleString();
}

function shortIdentifier(value: string) {
  return value.slice(0, 8).toUpperCase();
}

function statusBadge(status: AlertStatus) {
  return (
    <span
      className={`inline-flex rounded-full border px-2 py-1 text-[9px] font-semibold uppercase tracking-wider ${statusStyles[status]}`}
    >
      {status}
    </span>
  );
}

async function parseResponse<T>(response: Response): Promise<T> {
  const payload = (await response.json()) as T & {
    error?: string;
    detail?: string;
  };
  if (!response.ok) {
    throw new Error(
      payload.error ?? payload.detail ?? "Alert request failed.",
    );
  }
  return payload;
}

function AlertDetail({
  detail,
  onStatusUpdated,
}: {
  detail: AlertDetailResponse;
  onStatusUpdated: (detail: AlertDetailResponse) => void;
}) {
  const { alert } = detail;
  const [status, setStatus] = useState<AlertStatus>(alert.current_status);
  const [note, setNote] = useState("");
  const [isUpdating, setIsUpdating] = useState(false);
  const [updateError, setUpdateError] = useState<string | null>(null);

  async function handleStatusUpdate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setUpdateError(null);
    setIsUpdating(true);
    try {
      const response = await fetch(
        `/api/backend/watchtower/alerts/${alert.id}/status`,
        {
          method: "PATCH",
          headers: {
            Accept: "application/json",
            "Content-Type": "application/json",
          },
          body: JSON.stringify({ status, note: note.trim() || undefined }),
          cache: "no-store",
        },
      );
      const payload = await parseResponse<AlertDetailResponse>(response);
      setStatus(payload.alert.current_status);
      setNote("");
      onStatusUpdated(payload);
    } catch (error) {
      setUpdateError(
        error instanceof Error ? error.message : "Status update failed.",
      );
    } finally {
      setIsUpdating(false);
    }
  }

  return (
    <section
      aria-labelledby="selected-alert-heading"
      className="border-t border-white/[0.07] p-4 sm:p-5"
    >
      <div className="flex flex-col gap-4 xl:flex-row xl:items-start xl:justify-between">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-mono text-[10px] uppercase tracking-wider text-slate-500">
              ALERT-{shortIdentifier(alert.id)}
            </span>
            {statusBadge(alert.current_status)}
            <span
              className={`text-[10px] font-semibold uppercase tracking-wider ${severityStyles[alert.severity]}`}
            >
              {alert.severity}
            </span>
          </div>
          <h3
            id="selected-alert-heading"
            className="mt-2 text-base font-semibold text-slate-100"
          >
            {alert.title}
          </h3>
          <p className="mt-1 max-w-3xl text-xs leading-5 text-slate-400">
            {alert.description}
          </p>
          <p className="mt-2 break-all font-mono text-[10px] text-slate-600">
            {alert.mint_address}
          </p>
        </div>

        <dl className="grid shrink-0 grid-cols-2 gap-x-5 gap-y-2 rounded-lg border border-white/[0.06] bg-[#080d16]/70 px-4 py-3 text-[10px]">
          <div>
            <dt className="text-slate-600">Rule</dt>
            <dd className="mt-1 font-mono text-slate-300">
              {alert.rule_id} · v{alert.rule_version}
            </dd>
          </div>
          <div>
            <dt className="text-slate-600">Network</dt>
              <dd className="mt-1 text-slate-300">
                {solanaNetworkLabel(alert.network)}
              </dd>
          </div>
          <div>
            <dt className="text-slate-600">Evidence</dt>
            <dd className="mt-1 text-slate-300">
              {alert.evidence_completeness}
            </dd>
          </div>
          <div>
            <dt className="text-slate-600">Last seen</dt>
            <dd className="mt-1 text-slate-300">
              {formatTimestamp(alert.last_seen_at)}
            </dd>
          </div>
        </dl>
      </div>

      <div className="mt-5 grid gap-4 xl:grid-cols-[minmax(0,1.25fr)_minmax(300px,.75fr)]">
        <div>
          <h4 className="text-[10px] font-semibold uppercase tracking-[0.16em] text-slate-500">
            Observed evidence
          </h4>
          <dl className="mt-2 grid gap-2 sm:grid-cols-2">
            {Object.entries(alert.observed_facts).map(([key, value]) => (
              <div
                key={key}
                className="rounded-lg border border-white/[0.06] bg-black/10 p-3"
              >
                <dt className="text-[9px] uppercase tracking-wider text-slate-600">
                  {key.replaceAll("_", " ")}
                </dt>
                <dd className="mt-1 break-all font-mono text-[10px] text-slate-400">
                  {typeof value === "string"
                    ? value
                    : JSON.stringify(value)}
                </dd>
              </div>
            ))}
          </dl>

          {alert.contextual_indicators.length > 0 ? (
            <div className="mt-3 rounded-lg border border-amber-400/10 bg-amber-400/[0.025] p-3">
              <p className="text-[9px] font-semibold uppercase tracking-wider text-amber-300">
                Context, not a verdict
              </p>
              <ul className="mt-2 list-disc space-y-1 pl-4 text-[10px] leading-5 text-slate-500">
                {alert.contextual_indicators.map((indicator) => (
                  <li key={indicator}>{indicator}</li>
                ))}
              </ul>
            </div>
          ) : null}

          <details className="mt-3 rounded-lg border border-white/[0.06]">
            <summary className="cursor-pointer px-3 py-2.5 text-[10px] font-medium text-slate-400">
              Observation history ({detail.observations.length})
            </summary>
            <ul className="divide-y divide-white/[0.05] border-t border-white/[0.05]">
              {detail.observations.slice(0, 10).map((observation) => (
                <li
                  key={observation.id}
                  className="flex flex-wrap items-center justify-between gap-2 px-3 py-2.5 text-[9px] text-slate-500"
                >
                  <span>{formatTimestamp(observation.observed_at)}</span>
                  <span className="font-mono">
                    {observation.evidence_fingerprint}
                  </span>
                  <span className="uppercase">
                    {observation.evidence_completeness}
                  </span>
                </li>
              ))}
            </ul>
          </details>
        </div>

        <div>
          <h4 className="text-[10px] font-semibold uppercase tracking-[0.16em] text-slate-500">
            Lifecycle
          </h4>
          <form
            className="mt-2 rounded-lg border border-white/[0.07] bg-[#080d16]/70 p-3"
            onSubmit={handleStatusUpdate}
          >
            <label
              htmlFor="alert-status"
              className="text-[9px] font-semibold uppercase tracking-wider text-slate-600"
            >
              New status
            </label>
            <select
              id="alert-status"
              value={status}
              onChange={(event) =>
                setStatus(event.target.value as AlertStatus)
              }
              className="mt-1.5 w-full rounded-lg border border-white/[0.08] bg-[#060a11] px-3 py-2 text-xs text-slate-200 focus:border-cyan-400/40 focus:outline-none"
            >
              {STATUS_OPTIONS.map((option) => (
                <option key={option} value={option}>
                  {option}
                </option>
              ))}
            </select>
            <label
              htmlFor="alert-status-note"
              className="mt-3 block text-[9px] font-semibold uppercase tracking-wider text-slate-600"
            >
              Analyst note
            </label>
            <textarea
              id="alert-status-note"
              value={note}
              maxLength={500}
              rows={3}
              onChange={(event) => setNote(event.target.value)}
              placeholder="Optional status context"
              className="mt-1.5 w-full resize-none rounded-lg border border-white/[0.08] bg-[#060a11] px-3 py-2 text-xs text-slate-200 placeholder:text-slate-700 focus:border-cyan-400/40 focus:outline-none"
            />
            <button
              type="submit"
              disabled={isUpdating || status === alert.current_status}
              className="mt-3 w-full rounded-lg border border-cyan-300/20 bg-cyan-300 px-3 py-2 text-[10px] font-semibold text-slate-950 transition hover:bg-cyan-200 disabled:cursor-not-allowed disabled:opacity-40"
            >
              {isUpdating ? "Updating…" : "Update status"}
            </button>
            {updateError ? (
              <p role="alert" className="mt-2 text-[10px] leading-4 text-rose-300">
                {updateError}
              </p>
            ) : null}
          </form>

          <ol className="mt-3 space-y-2">
            {detail.status_history.map((change) => (
              <li
                key={change.id}
                className="rounded-lg border border-white/[0.06] px-3 py-2.5"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-[10px] font-medium text-slate-400">
                    {change.to_status}
                  </span>
                  <time className="text-[9px] text-slate-600">
                    {formatTimestamp(change.changed_at)}
                  </time>
                </div>
                {change.note ? (
                  <p className="mt-1 text-[9px] leading-4 text-slate-600">
                    {change.note}
                  </p>
                ) : null}
              </li>
            ))}
          </ol>
        </div>
      </div>
    </section>
  );
}

export function AlertManagement() {
  const [statusFilter, setStatusFilter] = useState<AlertStatus | "">("");
  const [networkFilter, setNetworkFilter] = useState<SolanaNetwork | "">("");
  const [ruleFilter, setRuleFilter] = useState("");
  const [alerts, setAlerts] = useState<AlertListResponse | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [listError, setListError] = useState<string | null>(null);
  const [refreshToken, setRefreshToken] = useState(0);
  const [selectedAlertId, setSelectedAlertId] = useState<string | null>(null);
  const [detail, setDetail] = useState<AlertDetailResponse | null>(null);
  const [isDetailLoading, setIsDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    const query = new URLSearchParams();
    if (statusFilter) query.set("status", statusFilter);
    if (networkFilter) query.set("network", networkFilter);
    if (ruleFilter) query.set("rule_id", ruleFilter);

    async function loadAlerts() {
      setIsLoading(true);
      setListError(null);
      try {
        const response = await fetch(
          `/api/backend/watchtower/alerts?${query.toString()}`,
          { cache: "no-store" },
        );
        const payload = await parseResponse<AlertListResponse>(response);
        if (!cancelled) setAlerts(payload);
      } catch (error) {
        if (!cancelled) {
          setListError(
            error instanceof Error ? error.message : "Unable to load alerts.",
          );
        }
      } finally {
        if (!cancelled) setIsLoading(false);
      }
    }

    void loadAlerts();
    return () => {
      cancelled = true;
    };
  }, [networkFilter, refreshToken, ruleFilter, statusFilter]);

  async function openAlert(item: AlertRecord) {
    setSelectedAlertId(item.id);
    setDetail(null);
    setDetailError(null);
    setIsDetailLoading(true);
    try {
      const response = await fetch(
        `/api/backend/watchtower/alerts/${item.id}`,
        { cache: "no-store" },
      );
      const payload = await parseResponse<AlertDetailResponse>(response);
      setDetail(payload);
    } catch (error) {
      setDetailError(
        error instanceof Error ? error.message : "Unable to load alert.",
      );
    } finally {
      setIsDetailLoading(false);
    }
  }

  useEffect(() => {
    const requestedAlertId = new URLSearchParams(
      window.location.search,
    ).get("alert_id");
    if (!requestedAlertId || selectedAlertId === requestedAlertId) {
      return;
    }
    const alertId = requestedAlertId;

    let cancelled = false;
    async function openLinkedAlert() {
      setDetail(null);
      setDetailError(null);
      setIsDetailLoading(true);
      try {
        const response = await fetch(
          `/api/backend/watchtower/alerts/${encodeURIComponent(alertId)}`,
          { cache: "no-store" },
        );
        const payload = await parseResponse<AlertDetailResponse>(response);
        if (!cancelled) {
          setDetail(payload);
          setSelectedAlertId(alertId);
        }
      } catch (error) {
        if (!cancelled) {
          setDetailError(
            error instanceof Error
              ? error.message
              : "Unable to load the linked alert.",
          );
        }
      } finally {
        if (!cancelled) setIsDetailLoading(false);
      }
    }

    void openLinkedAlert();
    return () => {
      cancelled = true;
    };
  }, [selectedAlertId]);

  return (
    <Panel
      id="alert-management"
      title="Alert management"
      description="Persistent findings with evidence observations and an auditable lifecycle. Status changes never alter the underlying detection evidence."
      badge={
        <span className="rounded-full border border-emerald-400/15 bg-emerald-400/[0.05] px-2 py-1 text-[9px] font-semibold uppercase tracking-[0.14em] text-emerald-300">
          Persistent
        </span>
      }
      action={
        <button
          type="button"
          onClick={() => setRefreshToken((value) => value + 1)}
          className="inline-flex items-center gap-1.5 rounded-lg border border-white/[0.08] px-2.5 py-1.5 text-[9px] font-medium uppercase tracking-wider text-slate-500 transition hover:border-white/[0.14] hover:text-slate-300"
        >
          <RefreshIcon className="h-3.5 w-3.5" />
          Refresh
        </button>
      }
    >
      <div className="grid gap-2 border-b border-white/[0.07] px-4 py-3 sm:grid-cols-3 sm:px-5">
        <label className="text-[9px] font-semibold uppercase tracking-wider text-slate-600">
          Status
          <select
            value={statusFilter}
            onChange={(event) =>
              setStatusFilter(event.target.value as AlertStatus | "")
            }
            className="mt-1.5 w-full rounded-lg border border-white/[0.08] bg-[#060a11] px-3 py-2 text-xs font-normal tracking-normal text-slate-300 focus:border-cyan-400/40 focus:outline-none"
          >
            <option value="">All statuses</option>
            {STATUS_OPTIONS.map((option) => (
              <option key={option} value={option}>
                {option}
              </option>
            ))}
          </select>
        </label>
        <label className="text-[9px] font-semibold uppercase tracking-wider text-slate-600">
          Network
          <select
            value={networkFilter}
            onChange={(event) =>
              setNetworkFilter(event.target.value as SolanaNetwork | "")
            }
            className="mt-1.5 w-full rounded-lg border border-white/[0.08] bg-[#060a11] px-3 py-2 text-xs font-normal tracking-normal text-slate-300 focus:border-cyan-400/40 focus:outline-none"
          >
            <option value="">All networks</option>
            {NETWORK_OPTIONS.map((option) => (
              <option key={option} value={option}>
                {solanaNetworkLabel(option)}
              </option>
            ))}
          </select>
        </label>
        <label className="text-[9px] font-semibold uppercase tracking-wider text-slate-600">
          Rule
          <select
            value={ruleFilter}
            onChange={(event) => setRuleFilter(event.target.value)}
            className="mt-1.5 w-full rounded-lg border border-white/[0.08] bg-[#060a11] px-3 py-2 text-xs font-normal tracking-normal text-slate-300 focus:border-cyan-400/40 focus:outline-none"
          >
            {RULE_OPTIONS.map(([value, label]) => (
              <option key={value || "all"} value={value}>
                {label}
              </option>
            ))}
          </select>
        </label>
      </div>

      <div aria-live="polite" aria-busy={isLoading}>
        {isLoading ? (
          <div className="flex min-h-44 items-center justify-center gap-3 px-6 py-10 text-xs font-medium text-cyan-300">
            <span className="h-4 w-4 animate-spin rounded-full border-2 border-cyan-300/20 border-t-cyan-300" />
            Loading persistent alerts
          </div>
        ) : listError ? (
          <div
            role="alert"
            className="flex min-h-44 flex-col items-center justify-center px-6 py-10 text-center"
          >
            <ShieldAlertIcon className="h-5 w-5 text-rose-300" />
            <p className="mt-3 text-sm font-medium text-rose-200">
              Alert service unavailable
            </p>
            <p className="mt-1 text-xs text-slate-500">{listError}</p>
          </div>
        ) : alerts && alerts.items.length > 0 ? (
          <>
            <div className="flex items-center justify-between border-b border-white/[0.06] px-4 py-2.5 text-[9px] uppercase tracking-wider text-slate-600 sm:px-5">
              <span>{alerts.total} persistent finding{alerts.total === 1 ? "" : "s"}</span>
              <span>Newest evidence first</span>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full min-w-[1050px] text-left text-[10px]">
                <caption className="sr-only">
                  Persistent Watchtower security alerts
                </caption>
                <thead className="border-b border-white/[0.07] bg-white/[0.015] text-[9px] uppercase tracking-wider text-slate-600">
                  <tr>
                    <th scope="col" className="px-4 py-3">Alert</th>
                    <th scope="col" className="px-3 py-3">Token mint</th>
                    <th scope="col" className="px-3 py-3">Rule</th>
                    <th scope="col" className="px-3 py-3">Severity</th>
                    <th scope="col" className="px-3 py-3">Network</th>
                    <th scope="col" className="px-3 py-3">First seen</th>
                    <th scope="col" className="px-3 py-3">Last seen</th>
                    <th scope="col" className="px-3 py-3">Status</th>
                    <th scope="col" className="px-4 py-3 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-white/[0.05]">
                  {alerts.items.map((item) => (
                    <tr
                      key={item.id}
                      className="align-top transition hover:bg-white/[0.015]"
                    >
                      <td className="px-4 py-3">
                        <p className="font-mono text-slate-300">
                          ALERT-{shortIdentifier(item.id)}
                        </p>
                        <p
                          className="mt-1 max-w-[250px] truncate text-slate-500"
                          title={item.description}
                        >
                          {item.description}
                        </p>
                      </td>
                      <td className="max-w-[150px] px-3 py-3">
                        <span
                          className="block truncate font-mono text-slate-500"
                          title={item.mint_address}
                        >
                          {item.mint_address}
                        </span>
                      </td>
                      <td className="px-3 py-3">
                        <p className="text-slate-300">{item.title}</p>
                        <p className="mt-1 font-mono text-[9px] text-slate-600">
                          {item.rule_id} · v{item.rule_version}
                        </p>
                      </td>
                      <td className={`px-3 py-3 font-semibold uppercase tracking-wider ${severityStyles[item.severity]}`}>
                        {item.severity}
                      </td>
                      <td className="px-3 py-3 uppercase text-slate-400">
                        {solanaNetworkLabel(item.network)}
                      </td>
                      <td className="px-3 py-3 text-slate-500">
                        {formatTimestamp(item.first_seen_at)}
                      </td>
                      <td className="px-3 py-3 text-slate-500">
                        {formatTimestamp(item.last_seen_at)}
                      </td>
                      <td className="px-3 py-3">
                        {statusBadge(item.current_status)}
                      </td>
                      <td className="px-4 py-3 text-right">
                        <button
                          type="button"
                          onClick={() => void openAlert(item)}
                          className="rounded-lg border border-cyan-400/15 bg-cyan-400/[0.04] px-2.5 py-1.5 text-[9px] font-semibold uppercase tracking-wider text-cyan-200 transition hover:border-cyan-400/30 hover:bg-cyan-400/[0.08]"
                        >
                          Open
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        ) : (
          <EmptyState
            icon={<ShieldAlertIcon className="h-5 w-5" />}
            title="No persistent alerts"
            description="Run the Detection Engine or adjust the filters. Insufficient-evidence evaluations remain available in detection history but never create or resolve an alert."
          />
        )}
      </div>

      {selectedAlertId ? (
        isDetailLoading ? (
          <div className="border-t border-white/[0.07] px-5 py-10 text-center text-xs text-cyan-300">
            Loading alert evidence…
          </div>
        ) : detailError ? (
          <div
            role="alert"
            className="border-t border-white/[0.07] px-5 py-8 text-center text-xs text-rose-300"
          >
            {detailError}
          </div>
        ) : detail ? (
          <AlertDetail
            key={detail.alert.id}
            detail={detail}
            onStatusUpdated={(updated) => {
              setDetail(updated);
              setRefreshToken((value) => value + 1);
            }}
          />
        ) : null
      ) : null}
    </Panel>
  );
}
