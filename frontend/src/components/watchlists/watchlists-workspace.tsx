"use client";

import Link from "next/link";
import { useEffect, useState, type FormEvent } from "react";

import {
  CaseIcon,
  RefreshIcon,
  TokenIcon,
  WatchlistIcon,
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
import { solanaNetworkLabel } from "@/lib/solana-networks";
import type { SupportedSolanaNetwork } from "@/lib/solana-networks";
import type {
  WatchEvent,
  WatchlistDetail,
  WatchlistListResponse,
  WatchlistMonitorResponse,
  WatchlistSummary,
  WatchlistTarget,
  WatchScanStatus,
  WatchTargetSnapshot,
  WatchTargetType,
} from "@/lib/api/watchlists-types";

const TARGET_TYPES: Array<{ value: WatchTargetType; label: string }> = [
  { value: "wallet", label: "Wallet" },
  { value: "mint", label: "Token mint" },
  { value: "program", label: "Program" },
];

const scanStyles: Record<WatchScanStatus, string> = {
  complete: "border-emerald-400/20 bg-emerald-400/[0.05] text-emerald-300",
  partial: "border-amber-400/20 bg-amber-400/[0.05] text-amber-300",
  failed: "border-rose-400/20 bg-rose-400/[0.05] text-rose-300",
};

async function responsePayload<T>(response: Response): Promise<T> {
  const payload = (await response.json()) as T & {
    error?: string;
    detail?: string;
  };
  if (!response.ok) {
    throw new Error(
      payload.error ?? payload.detail ?? "Watchlist request failed.",
    );
  }
  return payload;
}

function formatTimestamp(value: string | null) {
  return value ? new Date(value).toLocaleString() : "Never";
}

function shortIdentifier(value: string) {
  return value.slice(0, 8).toUpperCase();
}

function targetIcon(type: WatchTargetType) {
  if (type === "mint") return <TokenIcon className="h-4 w-4" />;
  if (type === "program") return <WatchtowerIcon className="h-4 w-4" />;
  return <CaseIcon className="h-4 w-4" />;
}

function StatusPill({ status }: { status: WatchScanStatus | null }) {
  if (!status) {
    return (
      <span className="rounded-full border border-white/[0.07] px-2 py-1 text-[9px] uppercase tracking-wider text-slate-600">
        Not scanned
      </span>
    );
  }
  return (
    <span
      className={`rounded-full border px-2 py-1 text-[9px] font-semibold uppercase tracking-wider ${scanStyles[status]}`}
    >
      {status}
    </span>
  );
}

function asRecord(value: unknown): Record<string, unknown> {
  return typeof value === "object" && value !== null
    ? (value as Record<string, unknown>)
    : {};
}

function asString(value: unknown): string | null {
  return typeof value === "string" && value ? value : null;
}

function asArray(value: unknown): unknown[] {
  return Array.isArray(value) ? value : [];
}

function EvidenceField({
  label,
  value,
  mono = false,
}: {
  label: string;
  value: string;
  mono?: boolean;
}) {
  return (
    <div className="rounded-lg border border-white/[0.06] bg-black/10 p-3">
      <dt className="text-[9px] uppercase tracking-wider text-slate-600">
        {label}
      </dt>
      <dd
        className={`mt-1 break-all text-[10px] text-slate-300 ${
          mono ? "font-mono" : ""
        }`}
      >
        {value}
      </dd>
    </div>
  );
}

function MintEvidenceDetails({
  snapshot,
  targetAddress,
}: {
  snapshot: WatchTargetSnapshot;
  targetAddress: string;
}) {
  const state = asRecord(snapshot.observed_state);
  const mint = asRecord(state.mint);
  const detection = asRecord(state.detection);
  const provenance = snapshot.evidence_provenance;
  const mintAuthority = asRecord(mint.mint_authority);
  const freezeAuthority = asRecord(mint.freeze_authority);
  const extensions = asArray(mint.extensions).map(asRecord);
  const ruleResults = asArray(detection.rule_results).map(asRecord);
  const snapshotAlerts = asArray(detection.alerts).map(asRecord);
  const methods = asArray(provenance.methods).filter(
    (method): method is string => typeof method === "string",
  );
  const sourceSlots = asRecord(provenance.source_slots);
  const evaluationId = snapshot.detection_evaluation_id;
  const network = snapshot.network ?? asString(provenance.network);

  return (
    <div className="space-y-4 p-3">
      <div className="grid gap-2 sm:grid-cols-2 xl:grid-cols-4">
        <EvidenceField label="Mint address" value={targetAddress} mono />
        <EvidenceField
          label="Network"
          value={network ? solanaNetworkLabel(network) : "Unknown"}
        />
        <EvidenceField
          label="Token program"
          value={asString(mint.token_program) ?? "Unavailable"}
        />
        <EvidenceField
          label="Initialization"
          value={
            typeof mint.is_initialized === "boolean"
              ? mint.is_initialized
                ? "Initialized"
                : "Not initialized"
              : "Unavailable"
          }
        />
        <EvidenceField
          label="Mint authority"
          value={
            asString(mintAuthority.status)
              ? `${asString(mintAuthority.status)}${
                  asString(mintAuthority.address)
                    ? ` · ${asString(mintAuthority.address)}`
                    : ""
                }`
              : "Not recorded in legacy snapshot"
          }
          mono={Boolean(asString(mintAuthority.address))}
        />
        <EvidenceField
          label="Freeze authority"
          value={
            asString(freezeAuthority.status)
              ? `${asString(freezeAuthority.status)}${
                  asString(freezeAuthority.address)
                    ? ` · ${asString(freezeAuthority.address)}`
                    : ""
                }`
              : "Not recorded in legacy snapshot"
          }
          mono={Boolean(asString(freezeAuthority.address))}
        />
        <EvidenceField
          label="Decimals"
          value={
            typeof mint.decimals === "number"
              ? String(mint.decimals)
              : "Unavailable"
          }
        />
        <EvidenceField
          label="Raw supply"
          value={asString(mint.supply_raw) ?? "Unavailable"}
          mono
        />
        <EvidenceField
          label="UI supply"
          value={asString(mint.supply_ui) ?? "Unavailable"}
          mono
        />
        <EvidenceField
          label="Supply semantics"
          value={
            asString(mint.supply_semantics) ??
            "Not recorded in legacy snapshot"
          }
        />
        <div className="sm:col-span-2">
          <EvidenceField
            label="Supply note"
            value={
              asString(mint.supply_note) ??
              "This legacy snapshot predates explicit supply semantics."
            }
          />
        </div>
      </div>

      <section>
        <h5 className="text-[9px] font-semibold uppercase tracking-[0.16em] text-slate-500">
          Token-2022 extensions
        </h5>
        {extensions.length === 0 ? (
          <p className="mt-2 text-[10px] text-slate-600">
            No token extensions were returned.
          </p>
        ) : (
          <div className="mt-2 grid gap-2 sm:grid-cols-2">
            {extensions.map((extension, index) => (
              <div
                key={`${String(extension.name)}-${index}`}
                className="rounded-lg border border-white/[0.06] p-3"
              >
                <p className="text-[10px] font-medium text-slate-300">
                  {asString(extension.name) ?? "Unknown extension"}
                </p>
                <p className="mt-1 break-all font-mono text-[9px] text-slate-600">
                  {JSON.stringify(extension.details ?? {})}
                </p>
              </div>
            ))}
          </div>
        )}
      </section>

      <section
        aria-label="Scan evidence"
        className="grid gap-3 xl:grid-cols-2"
      >
        <div>
          <h5 className="text-[9px] font-semibold uppercase tracking-[0.16em] text-slate-500">
            Detection rules
          </h5>
          <div className="mt-2 space-y-1.5">
            {ruleResults.map((rule, index) => (
              <div
                key={`${String(rule.rule_id)}-${index}`}
                className="flex items-start justify-between gap-3 rounded-lg border border-white/[0.06] px-3 py-2.5"
              >
                <div className="min-w-0">
                  <p className="font-mono text-[9px] text-slate-400">
                    {asString(rule.rule_id) ?? "UNKNOWN_RULE"}
                  </p>
                  <p className="mt-1 text-[9px] leading-4 text-slate-600">
                    {asString(rule.summary) ?? "No summary"}
                  </p>
                </div>
                <span className="shrink-0 text-[9px] uppercase tracking-wider text-slate-500">
                  {asString(rule.status) ?? "unknown"}
                </span>
              </div>
            ))}
          </div>
        </div>
        <div>
          <h5 className="text-[9px] font-semibold uppercase tracking-[0.16em] text-slate-500">
            Watchtower findings in this evaluation
          </h5>
          {snapshotAlerts.length === 0 ? (
            <p className="mt-2 text-[10px] text-slate-600">
              This evaluation produced no deterministic alert.
            </p>
          ) : (
            <div className="mt-2 space-y-1.5">
              {snapshotAlerts.map((alert, index) => (
                <div
                  key={`${String(alert.rule_id)}-${index}`}
                  className="rounded-lg border border-amber-400/10 bg-amber-400/[0.02] p-3"
                >
                  <div className="flex items-center justify-between gap-2">
                    <p className="text-[10px] font-medium text-slate-300">
                      {asString(alert.title) ?? asString(alert.rule_id)}
                    </p>
                    <span className="text-[9px] font-semibold uppercase text-amber-300">
                      {asString(alert.severity) ?? "unknown"}
                    </span>
                  </div>
                  <p className="mt-1 font-mono text-[9px] text-slate-600">
                    {asString(alert.rule_id)}
                  </p>
                  <p className="mt-1 font-mono text-[8px] text-slate-600">
                    Version {asString(alert.rule_version) ?? "unknown"}
                  </p>
                </div>
              ))}
            </div>
          )}
          <h5 className="mt-4 text-[9px] font-semibold uppercase tracking-[0.16em] text-slate-500">
            Correlated persistent alerts
          </h5>
          {snapshot.associated_alerts.length === 0 ? (
            <p className="mt-2 text-[10px] text-slate-600">
              No persistent alert is associated with this evaluation.
            </p>
          ) : (
            <div className="mt-2 space-y-1.5">
              {snapshot.associated_alerts.map((alert) => (
                <article
                  key={alert.alert_id}
                  className="rounded-lg border border-cyan-400/12 bg-cyan-400/[0.025] p-3"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-mono text-[9px] text-cyan-200">
                      {alert.rule_id} v{alert.rule_version}
                    </span>
                    <span className="text-[9px] uppercase tracking-wider text-slate-500">
                      {alert.severity} · {alert.current_status}
                    </span>
                  </div>
                  <p className="mt-1 break-all font-mono text-[8px] text-slate-600">
                    Alert {alert.alert_id}
                  </p>
                  <dl className="mt-2 grid grid-cols-2 gap-2 text-[8px] text-slate-600">
                    <div>
                      <dt className="uppercase tracking-wider">First seen</dt>
                      <dd className="mt-1 text-slate-500">
                        {formatTimestamp(alert.first_seen_at)}
                      </dd>
                    </div>
                    <div>
                      <dt className="uppercase tracking-wider">Last seen</dt>
                      <dd className="mt-1 text-slate-500">
                        {formatTimestamp(alert.last_seen_at)}
                      </dd>
                    </div>
                  </dl>
                  <div className="mt-3 flex flex-wrap gap-2">
                    <Link
                      href={`/alerts?alert_id=${alert.alert_id}`}
                      className="rounded border border-cyan-400/15 px-2 py-1 text-[8px] font-semibold uppercase tracking-wider text-cyan-200 hover:bg-cyan-400/[0.05]"
                    >
                      Open alert
                    </Link>
                    <Link
                      href={`/sentinel?alert_id=${alert.alert_id}`}
                      className="rounded border border-violet-400/15 px-2 py-1 text-[8px] font-semibold uppercase tracking-wider text-violet-200 hover:bg-violet-400/[0.05]"
                    >
                      Investigate in Sentinel
                    </Link>
                  </div>
                </article>
              ))}
            </div>
          )}
        </div>
      </section>

      <section className="rounded-lg border border-white/[0.06] p-3">
        <div className="flex flex-wrap items-center gap-2">
          <h5 className="text-[9px] font-semibold uppercase tracking-[0.16em] text-slate-500">
            Evidence provenance
          </h5>
          <StatusPill status={snapshot.scan_status} />
          <span className="rounded-full border border-white/[0.07] px-2 py-1 text-[9px] uppercase tracking-wider text-slate-500">
            Evidence: {snapshot.evidence_completeness}
          </span>
        </div>
        <dl className="mt-2 grid gap-2 sm:grid-cols-2 xl:grid-cols-3">
          <EvidenceField label="Snapshot ID" value={snapshot.id} mono />
          <EvidenceField
            label="Snapshot hash"
            value={snapshot.snapshot_hash}
            mono
          />
          <EvidenceField
            label="Scan timestamp"
            value={formatTimestamp(snapshot.scanned_at)}
          />
          <EvidenceField
            label="RPC hostname"
            value={asString(provenance.rpc_host) ?? "Unknown"}
            mono
          />
          <EvidenceField
            label="Commitment"
            value={asString(provenance.commitment) ?? "Unknown"}
          />
          <EvidenceField
            label="Mint account slot"
            value={
              typeof sourceSlots.mint_account === "number"
                ? String(sourceSlots.mint_account)
                : "Unavailable"
            }
          />
          <div className="sm:col-span-2">
            <EvidenceField
              label="RPC methods"
              value={methods.length > 0 ? methods.join(", ") : "Unavailable"}
              mono
            />
          </div>
          <EvidenceField
            label="Detection evaluation ID"
            value={evaluationId ?? "No evaluation linked"}
            mono
          />
          <EvidenceField
            label="Evidence network"
            value={network ? solanaNetworkLabel(network) : "Unknown"}
          />
        </dl>
        <div className="mt-3">
          <p className="text-[9px] font-semibold uppercase tracking-wider text-slate-600">
            Scan status vs evidence completeness
          </p>
          <p className="mt-1 text-[9px] leading-4 text-slate-600">
            Scan status reports whether collection completed. Evidence
            completeness reports whether all expected evidence was available.
          </p>
        </div>
        {snapshot.warnings.length > 0 ? (
          <ul className="mt-3 list-disc space-y-1 pl-5 text-[9px] leading-4 text-amber-300/75">
            {snapshot.warnings.map((warning) => (
              <li key={warning}>{warning}</li>
            ))}
          </ul>
        ) : (
          <p className="mt-3 text-[9px] text-emerald-300/70">
            No evidence warnings were recorded.
          </p>
        )}
      </section>

      <details className="rounded-lg border border-white/[0.06]">
        <summary className="cursor-pointer px-3 py-2 text-[9px] uppercase tracking-wider text-slate-600">
          Technical raw evidence JSON
        </summary>
        <pre className="max-h-80 overflow-auto border-t border-white/[0.05] p-3 text-[9px] leading-4 text-slate-500">
          {JSON.stringify(
            {
              observed_state: snapshot.observed_state,
              evidence_provenance: snapshot.evidence_provenance,
            },
            null,
            2,
          )}
        </pre>
      </details>
    </div>
  );
}

function GenericSnapshotEvidence({
  snapshot,
}: {
  snapshot: WatchTargetSnapshot;
}) {
  const provenance = snapshot.evidence_provenance;
  return (
    <div className="space-y-3 p-3">
      <div className="flex flex-wrap items-center gap-2">
        <StatusPill status={snapshot.scan_status} />
        <span className="rounded-full border border-white/[0.07] px-2 py-1 text-[9px] uppercase tracking-wider text-slate-500">
          Evidence: {snapshot.evidence_completeness}
        </span>
        <span className="text-[9px] text-slate-600">
          {formatTimestamp(snapshot.scanned_at)}
        </span>
      </div>
      <dl className="grid gap-2 sm:grid-cols-2">
        <EvidenceField label="Snapshot ID" value={snapshot.id} mono />
        <EvidenceField
          label="Snapshot hash"
          value={snapshot.snapshot_hash}
          mono
        />
        <EvidenceField
          label="RPC hostname"
          value={asString(provenance.rpc_host) ?? "Unknown"}
          mono
        />
        <EvidenceField
          label="Network"
          value={
            snapshot.network ?? asString(provenance.network)
              ? solanaNetworkLabel(
                  snapshot.network ?? asString(provenance.network) ?? "",
                )
              : "Unknown"
          }
        />
        <EvidenceField
          label="Detection evaluation ID"
          value={snapshot.detection_evaluation_id ?? "No evaluation linked"}
          mono
        />
      </dl>
      {snapshot.warnings.length > 0 ? (
        <ul className="list-disc space-y-1 pl-5 text-[9px] leading-4 text-amber-300/75">
          {snapshot.warnings.map((warning) => (
            <li key={warning}>{warning}</li>
          ))}
        </ul>
      ) : null}
      <details className="rounded-lg border border-white/[0.06]">
        <summary className="cursor-pointer px-3 py-2 text-[9px] uppercase tracking-wider text-slate-600">
          Technical raw evidence JSON
        </summary>
        <pre className="max-h-72 overflow-auto border-t border-white/[0.05] p-3 text-[9px] leading-4 text-slate-500">
          {JSON.stringify(
            {
              observed_state: snapshot.observed_state,
              evidence_provenance: snapshot.evidence_provenance,
            },
            null,
            2,
          )}
        </pre>
      </details>
    </div>
  );
}

export function WatchlistsWorkspace() {
  const [capabilities, setCapabilities] =
    useState<SystemCapabilitiesResponse | null>(null);
  const [capabilityError, setCapabilityError] = useState<string | null>(null);
  const [monitor, setMonitor] = useState<WatchlistMonitorResponse | null>(
    null,
  );
  const [monitorLoading, setMonitorLoading] = useState(true);
  const [monitorSaving, setMonitorSaving] = useState(false);
  const [monitorError, setMonitorError] = useState<string | null>(null);
  const [monitorEnabled, setMonitorEnabled] = useState(false);
  const [monitorInterval, setMonitorInterval] = useState(300);
  const [watchlists, setWatchlists] = useState<WatchlistSummary[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [detail, setDetail] = useState<WatchlistDetail | null>(null);
  const [listLoading, setListLoading] = useState(true);
  const [detailLoading, setDetailLoading] = useState(false);
  const [listError, setListError] = useState<string | null>(null);
  const [detailError, setDetailError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [actionBusy, setActionBusy] = useState(false);
  const [refreshToken, setRefreshToken] = useState(0);
  const [typeFilter, setTypeFilter] = useState<WatchTargetType | "">("");
  const [activeFilter, setActiveFilter] = useState("all");
  const [createName, setCreateName] = useState("");
  const [createDescription, setCreateDescription] = useState("");
  const [targetType, setTargetType] = useState<WatchTargetType>("wallet");
  const [targetNetwork] =
    useState<SupportedSolanaNetwork>("mainnet-beta");
  const [targetAddress, setTargetAddress] = useState("");
  const [targetLabel, setTargetLabel] = useState("");
  const [targetDescription, setTargetDescription] = useState("");
  const [busyTargetId, setBusyTargetId] = useState<string | null>(null);
  const [inspectTargetId, setInspectTargetId] = useState<string | null>(null);
  const [targetScans, setTargetScans] = useState<WatchTargetSnapshot[]>([]);
  const [targetEvents, setTargetEvents] = useState<WatchEvent[]>([]);
  const [historyLoading, setHistoryLoading] = useState(false);
  const [historyError, setHistoryError] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    async function loadCapabilities() {
      try {
        const response = await fetch("/api/backend/system/capabilities", {
          cache: "no-store",
          signal: controller.signal,
        });
        const payload = await responsePayload<SystemCapabilitiesResponse>(
          response,
        );
        setCapabilities(payload);
      } catch (error) {
        if (!controller.signal.aborted) {
          setCapabilityError(
            error instanceof Error
              ? error.message
              : "Runtime capabilities are unavailable.",
          );
        }
      }
    }
    void loadCapabilities();
    return () => controller.abort();
  }, []);

  useEffect(() => {
    let cancelled = false;
    async function loadMonitor() {
      setMonitorLoading(true);
      setMonitorError(null);
      try {
        const response = await fetch("/api/backend/watchlists/monitor", {
          cache: "no-store",
        });
        const payload = await responsePayload<WatchlistMonitorResponse>(
          response,
        );
        if (!cancelled) {
          setMonitor(payload);
          setMonitorEnabled(payload.config.enabled);
          setMonitorInterval(payload.config.poll_interval_seconds);
        }
      } catch (error) {
        if (!cancelled) {
          setMonitorError(
            error instanceof Error
              ? error.message
              : "Monitoring configuration is unavailable.",
          );
        }
      } finally {
        if (!cancelled) setMonitorLoading(false);
      }
    }
    void loadMonitor();
    return () => {
      cancelled = true;
    };
  }, [refreshToken]);

  useEffect(() => {
    let cancelled = false;
    async function loadWatchlists() {
      setListLoading(true);
      setListError(null);
      try {
        const response = await fetch("/api/backend/watchlists", {
          cache: "no-store",
        });
        const payload = await responsePayload<WatchlistListResponse>(
          response,
        );
        if (cancelled) return;
        setWatchlists(payload.items);
        setSelectedId((current) => {
          if (current && payload.items.some((item) => item.id === current)) {
            return current;
          }
          return payload.items[0]?.id ?? null;
        });
      } catch (error) {
        if (!cancelled) {
          setListError(
            error instanceof Error
              ? error.message
              : "Watchlists could not be loaded.",
          );
        }
      } finally {
        if (!cancelled) setListLoading(false);
      }
    }
    void loadWatchlists();
    return () => {
      cancelled = true;
    };
  }, [refreshToken]);

  useEffect(() => {
    if (!selectedId) return;
    let cancelled = false;
    async function loadDetail() {
      setDetailLoading(true);
      setDetailError(null);
      try {
        const query = new URLSearchParams();
        if (typeFilter) query.set("target_type", typeFilter);
        if (activeFilter !== "all") {
          query.set("active", activeFilter === "active" ? "true" : "false");
        }
        const response = await fetch(
          `/api/backend/watchlists/${selectedId}?${query.toString()}`,
          { cache: "no-store" },
        );
        const payload = await responsePayload<WatchlistDetail>(response);
        if (!cancelled) setDetail(payload);
      } catch (error) {
        if (!cancelled) {
          setDetailError(
            error instanceof Error
              ? error.message
              : "Watchlist details could not be loaded.",
          );
        }
      } finally {
        if (!cancelled) setDetailLoading(false);
      }
    }
    void loadDetail();
    return () => {
      cancelled = true;
    };
  }, [activeFilter, refreshToken, selectedId, typeFilter]);

  function refresh() {
    setRefreshToken((value) => value + 1);
  }

  async function saveMonitorConfiguration(
    event: FormEvent<HTMLFormElement>,
  ) {
    event.preventDefault();
    if (
      monitorEnabled &&
      !monitor?.config.enabled &&
      !window.confirm(
        `Enable automated monitoring every ${monitorInterval} seconds? This will make new RPC requests for active Mainnet Beta targets.`,
      )
    ) {
      return;
    }
    setMonitorSaving(true);
    setMonitorError(null);
    try {
      const response = await fetch("/api/backend/watchlists/monitor", {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          enabled: monitorEnabled,
          poll_interval_seconds: monitorInterval,
        }),
      });
      const payload = await responsePayload<WatchlistMonitorResponse>(
        response,
      );
      setMonitor(payload);
      setMonitorEnabled(payload.config.enabled);
      setMonitorInterval(payload.config.poll_interval_seconds);
      refresh();
    } catch (error) {
      setMonitorError(
        error instanceof Error
          ? error.message
          : "Monitoring configuration could not be updated.",
      );
    } finally {
      setMonitorSaving(false);
    }
  }

  async function createWatchlist(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setActionError(null);
    setActionBusy(true);
    try {
      const response = await fetch("/api/backend/watchlists", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: createName,
          description: createDescription || undefined,
        }),
      });
      const created = await responsePayload<WatchlistDetail>(response);
      setCreateName("");
      setCreateDescription("");
      setSelectedId(created.id);
      refresh();
    } catch (error) {
      setActionError(
        error instanceof Error ? error.message : "Watchlist creation failed.",
      );
    } finally {
      setActionBusy(false);
    }
  }

  async function renameWatchlist(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedId) return;
    const form = new FormData(event.currentTarget);
    const name = String(form.get("name") ?? "").trim();
    const description = String(form.get("description") ?? "").trim();
    setActionError(null);
    setActionBusy(true);
    try {
      const response = await fetch(
        `/api/backend/watchlists/${selectedId}`,
        {
          method: "PATCH",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            name,
            description: description || null,
          }),
        },
      );
      await responsePayload<WatchlistDetail>(response);
      refresh();
    } catch (error) {
      setActionError(
        error instanceof Error ? error.message : "Watchlist update failed.",
      );
    } finally {
      setActionBusy(false);
    }
  }

  async function deleteWatchlist(watchlist: WatchlistSummary) {
    if (
      !window.confirm(
        `Delete watchlist "${watchlist.name}"? Historical scan records will be preserved.`,
      )
    ) {
      return;
    }
    setActionError(null);
    setActionBusy(true);
    try {
      const response = await fetch(
        `/api/backend/watchlists/${watchlist.id}`,
        { method: "DELETE" },
      );
      if (!response.ok) {
        const payload = (await response.json()) as {
          error?: string;
          detail?: string;
        };
        throw new Error(
          payload.error ?? payload.detail ?? "Watchlist deletion failed.",
        );
      }
      setSelectedId(null);
      setDetail(null);
      refresh();
    } catch (error) {
      setActionError(
        error instanceof Error ? error.message : "Watchlist deletion failed.",
      );
    } finally {
      setActionBusy(false);
    }
  }

  async function addTarget(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedId || !targetNetwork) return;
    setActionError(null);
    setActionBusy(true);
    try {
      const response = await fetch(
        `/api/backend/watchlists/${selectedId}/targets`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            address: targetAddress.trim(),
            target_type: targetType,
            network: targetNetwork,
            label: targetLabel || undefined,
            description: targetDescription || undefined,
          }),
        },
      );
      await responsePayload<WatchlistTarget>(response);
      setTargetAddress("");
      setTargetLabel("");
      setTargetDescription("");
      refresh();
    } catch (error) {
      setActionError(
        error instanceof Error ? error.message : "Target creation failed.",
      );
    } finally {
      setActionBusy(false);
    }
  }

  async function toggleTarget(target: WatchlistTarget) {
    if (!selectedId) return;
    setActionError(null);
    setBusyTargetId(target.id);
    try {
      const response = await fetch(
        `/api/backend/watchlists/${selectedId}/targets/${target.id}`,
        {
          method: "PATCH",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ active: !target.active }),
        },
      );
      await responsePayload<WatchlistTarget>(response);
      refresh();
    } catch (error) {
      setActionError(
        error instanceof Error ? error.message : "Target update failed.",
      );
    } finally {
      setBusyTargetId(null);
    }
  }

  async function deleteTarget(target: WatchlistTarget) {
    if (!selectedId) return;
    if (
      !window.confirm(
        `Remove ${target.label || target.address}? Historical scans will be preserved.`,
      )
    ) {
      return;
    }
    setActionError(null);
    setBusyTargetId(target.id);
    try {
      const response = await fetch(
        `/api/backend/watchlists/${selectedId}/targets/${target.id}`,
        { method: "DELETE" },
      );
      if (!response.ok) {
        const payload = (await response.json()) as {
          error?: string;
          detail?: string;
        };
        throw new Error(
          payload.error ?? payload.detail ?? "Target deletion failed.",
        );
      }
      if (inspectTargetId === target.id) {
        setInspectTargetId(null);
      }
      refresh();
    } catch (error) {
      setActionError(
        error instanceof Error ? error.message : "Target deletion failed.",
      );
    } finally {
      setBusyTargetId(null);
    }
  }

  async function inspectTarget(target: WatchlistTarget) {
    setInspectTargetId(target.id);
    setHistoryLoading(true);
    setHistoryError(null);
    try {
      const [scanResponse, eventResponse] = await Promise.all([
        fetch(`/api/backend/watchlists/targets/${target.id}/scans`, {
          cache: "no-store",
        }),
        fetch(`/api/backend/watchlists/targets/${target.id}/events`, {
          cache: "no-store",
        }),
      ]);
      const scans = await responsePayload<{
        items: WatchTargetSnapshot[];
      }>(scanResponse);
      const events = await responsePayload<{ items: WatchEvent[] }>(
        eventResponse,
      );
      setTargetScans(scans.items);
      setTargetEvents(events.items);
    } catch (error) {
      setHistoryError(
        error instanceof Error
          ? error.message
          : "Target history could not be loaded.",
      );
    } finally {
      setHistoryLoading(false);
    }
  }

  async function scanTarget(target: WatchlistTarget) {
    setActionError(null);
    setBusyTargetId(target.id);
    try {
      const response = await fetch(
        `/api/backend/watchlists/targets/${target.id}/scan`,
        { method: "POST" },
      );
      await responsePayload(response);
      refresh();
      if (inspectTargetId === target.id) {
        await inspectTarget(target);
      }
    } catch (error) {
      setActionError(
        error instanceof Error ? error.message : "Target scan failed.",
      );
    } finally {
      setBusyTargetId(null);
    }
  }

  const selectedTarget = detail?.targets.find(
    (target) => target.id === inspectTargetId,
  );
  const totalTargets = watchlists.reduce(
    (total, watchlist) => total + watchlist.target_count,
    0,
  );

  return (
    <div className="space-y-6">
      <MetricGrid label="Monitoring scope">
        <MetricCard
          label="Watchlists"
          value={watchlists.length}
          detail="Operator inventory"
        />
        <MetricCard
          label="Targets"
          value={totalTargets}
          detail="Mainnet Beta only"
        />
        <MetricCard
          label="Monitoring"
          value={
            monitorLoading
              ? "Checking"
              : monitor?.config.enabled
                ? "Enabled"
                : "Paused"
          }
          detail={monitor?.config.enabled ? "Scheduled scans active" : "Operator choice"}
        />
        <MetricCard
          label="Next scan"
          value={
            monitor?.health.next_run_at
              ? formatTimestamp(monitor.health.next_run_at)
              : "Not scheduled"
          }
          detail={monitor?.config.enabled ? "Scheduler active" : "Disabled"}
        />
      </MetricGrid>

      <Panel
      title="Monitored targets"
      description="Manage wallet, mint and program targets with explicit evidence coverage."
      badge={
        <span className="rounded-full border border-cyan-400/15 bg-cyan-400/[0.05] px-2 py-1 text-[9px] font-semibold uppercase tracking-[0.14em] text-cyan-300">
          On demand
        </span>
      }
      action={
        <button
          type="button"
          onClick={refresh}
          disabled={listLoading || detailLoading}
          className="inline-flex items-center gap-1.5 rounded-lg border border-white/[0.08] px-2.5 py-1.5 text-[9px] font-medium uppercase tracking-wider text-slate-500 transition hover:border-white/[0.14] hover:text-slate-300 disabled:opacity-40"
        >
          <RefreshIcon className="h-3.5 w-3.5" />
          Refresh
        </button>
      }
    >
      <div className="border-b border-white/[0.07] p-4 sm:p-5">
        <form onSubmit={createWatchlist} className="grid gap-2 sm:grid-cols-[minmax(0,1fr)_minmax(0,1.5fr)_auto]">
          <label className="text-[9px] font-semibold uppercase tracking-wider text-slate-600">
            New watchlist
            <input
              value={createName}
              maxLength={80}
              required
              onChange={(event) => setCreateName(event.target.value)}
              placeholder="Watchlist name"
              className="mt-1.5 w-full rounded-lg border border-white/[0.08] bg-[#060a11] px-3 py-2.5 text-xs font-normal tracking-normal text-slate-200 placeholder:text-slate-700 focus:border-cyan-400/40 focus:outline-none"
            />
          </label>
          <label className="text-[9px] font-semibold uppercase tracking-wider text-slate-600">
            Description
            <input
              value={createDescription}
              maxLength={500}
              onChange={(event) => setCreateDescription(event.target.value)}
              placeholder="Optional purpose"
              className="mt-1.5 w-full rounded-lg border border-white/[0.08] bg-[#060a11] px-3 py-2.5 text-xs font-normal tracking-normal text-slate-200 placeholder:text-slate-700 focus:border-cyan-400/40 focus:outline-none"
            />
          </label>
          <button
            type="submit"
            disabled={actionBusy || !createName.trim()}
            className="self-end rounded-lg border border-cyan-300/20 bg-cyan-300 px-4 py-2.5 text-xs font-semibold text-slate-950 transition hover:bg-cyan-200 disabled:opacity-50"
          >
            Create list
          </button>
        </form>
      </div>

      {actionError ? (
        <div role="alert" className="border-b border-rose-400/10 bg-rose-400/[0.03] px-5 py-3 text-[10px] text-rose-300">
          {actionError}
        </div>
      ) : null}

      <div className="border-b border-white/[0.07] bg-white/[0.012] p-4 sm:p-5">
        <div className="flex flex-col gap-4 xl:flex-row xl:items-start xl:justify-between">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h3 className="text-xs font-semibold text-slate-200">
                Automated monitoring
              </h3>
              <span
                className={`rounded-full border px-2 py-1 text-[9px] font-semibold uppercase tracking-wider ${
                  monitor?.config.enabled
                    ? "border-emerald-400/20 bg-emerald-400/[0.05] text-emerald-300"
                    : "border-slate-500/15 bg-slate-500/[0.04] text-slate-500"
                }`}
              >
                {monitorLoading
                  ? "Checking"
                  : monitor?.config.enabled
                    ? "Enabled"
                    : "Disabled"}
              </span>
              {monitor?.health.cycle_running ? (
                <span className="rounded-full border border-cyan-400/15 bg-cyan-400/[0.05] px-2 py-1 text-[9px] uppercase tracking-wider text-cyan-300">
                  Cycle running
                </span>
              ) : null}
            </div>
            <p className="mt-1 text-[10px] leading-4 text-slate-600">
              Active targets are checked by the in-process FastAPI scheduler.
              Manual scans and scheduled scans share a per-target lock.
            </p>
          </div>
          <form
            onSubmit={saveMonitorConfiguration}
            className="flex flex-wrap items-end gap-2"
          >
            <label className="flex min-h-10 items-center gap-2 rounded-lg border border-white/[0.08] bg-[#060a11] px-3 text-[10px] text-slate-400">
              <input
                type="checkbox"
                checked={monitorEnabled}
                disabled={monitorLoading || monitorSaving || !monitor}
                onChange={(event) => setMonitorEnabled(event.target.checked)}
                className="accent-cyan-400"
              />
              Enabled
            </label>
            <label className="text-[9px] font-semibold uppercase tracking-wider text-slate-600">
              Interval
              <div className="mt-1.5 flex items-center gap-1">
                <input
                  type="number"
                  min={monitor?.config.min_poll_interval_seconds ?? 30}
                  max={monitor?.config.max_poll_interval_seconds ?? 3600}
                  value={monitorInterval}
                  disabled={monitorLoading || monitorSaving || !monitor}
                  onChange={(event) =>
                    setMonitorInterval(Number(event.target.value))
                  }
                  className="w-24 rounded-lg border border-white/[0.08] bg-[#060a11] px-3 py-2 text-xs font-normal tracking-normal text-slate-300 focus:border-cyan-400/40 focus:outline-none"
                />
                <span className="text-[9px] normal-case tracking-normal text-slate-600">
                  seconds
                </span>
              </div>
            </label>
            <button
              type="submit"
              disabled={monitorLoading || monitorSaving || !monitor}
              className="min-h-10 rounded-lg border border-cyan-300/20 bg-cyan-300 px-3 py-2 text-[9px] font-semibold uppercase tracking-wider text-slate-950 hover:bg-cyan-200 disabled:opacity-40"
            >
              {monitorSaving ? "Saving…" : "Save monitor"}
            </button>
          </form>
        </div>
        {monitorError ? (
          <p role="alert" className="mt-3 text-[10px] text-rose-300">
            {monitorError}
          </p>
        ) : null}
        {monitor ? (
          <dl className="mt-3 grid gap-2 sm:grid-cols-2 xl:grid-cols-6">
            <EvidenceField
              label="Scheduler"
              value={
                monitor.health.scheduler_started ? "Running" : "Stopped"
              }
            />
            <EvidenceField
              label="Active targets"
              value={String(monitor.health.active_target_count)}
            />
            <EvidenceField
              label="Due now"
              value={String(monitor.health.due_target_count)}
            />
            <EvidenceField
              label="Active scans"
              value={String(monitor.health.active_scan_count)}
            />
            <EvidenceField
              label="Next run"
              value={formatTimestamp(monitor.health.next_run_at)}
            />
            <EvidenceField
              label="Last cycle"
              value={formatTimestamp(
                monitor.health.last_cycle_completed_at,
              )}
            />
          </dl>
        ) : null}
        {monitor?.health.last_error ? (
          <p className="mt-2 text-[9px] uppercase tracking-wider text-amber-300/75">
            Monitor warning: {monitor.health.last_error}
          </p>
        ) : null}
      </div>

      <div className="grid min-h-[540px] xl:grid-cols-[280px_minmax(0,1fr)]">
        <aside className="border-b border-white/[0.07] p-3 xl:border-b-0 xl:border-r">
          <p className="px-2 pb-2 text-[9px] font-semibold uppercase tracking-[0.16em] text-slate-600">
            Lists · {watchlists.length}
          </p>
          {listLoading ? (
            <div className="px-3 py-8 text-center text-xs text-cyan-300">
              Loading watchlists…
            </div>
          ) : listError ? (
            <div role="alert" className="px-3 py-6 text-center text-xs text-rose-300">
              {listError}
            </div>
          ) : watchlists.length === 0 ? (
            <EmptyState
              icon={<WatchlistIcon className="h-5 w-5" />}
              title="No watchlists"
              description="Create a list to begin managing monitored addresses."
            />
          ) : (
            <div className="space-y-1">
              {watchlists.map((watchlist) => (
                <button
                  key={watchlist.id}
                  type="button"
                  onClick={() => {
                    setSelectedId(watchlist.id);
                    setInspectTargetId(null);
                    setDetail(null);
                  }}
                  className={`w-full rounded-lg border px-3 py-3 text-left transition ${
                    selectedId === watchlist.id
                      ? "border-cyan-400/20 bg-cyan-400/[0.06]"
                      : "border-transparent hover:bg-white/[0.025]"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="truncate text-xs font-semibold text-slate-200">
                      {watchlist.name}
                    </span>
                    <span className="font-mono text-[9px] text-slate-600">
                      {watchlist.target_count}
                    </span>
                  </div>
                  <p className="mt-1 truncate text-[9px] text-slate-600">
                    {watchlist.description || "No description"}
                  </p>
                  <p className="mt-2 text-[9px] text-slate-600">
                    Last scan: {formatTimestamp(watchlist.last_scan_at)}
                  </p>
                </button>
              ))}
            </div>
          )}
        </aside>

        <section className="min-w-0">
          {!selectedId ? (
            <EmptyState
              icon={<WatchlistIcon className="h-5 w-5" />}
              title="Select a watchlist"
              description="Choose an existing list or create a new one."
            />
          ) : detailLoading && !detail ? (
            <div className="flex min-h-96 items-center justify-center text-xs text-cyan-300">
              Loading watchlist details…
            </div>
          ) : detailError ? (
            <div role="alert" className="flex min-h-96 items-center justify-center px-6 text-xs text-rose-300">
              {detailError}
            </div>
          ) : detail ? (
            <>
              <div className="border-b border-white/[0.07] p-4 sm:p-5">
                <div className="flex flex-col gap-3 lg:flex-row lg:items-start lg:justify-between">
                  <div>
                    <h3 className="text-base font-semibold text-slate-100">
                      {detail.name}
                    </h3>
                    <p className="mt-1 text-xs text-slate-500">
                      {detail.description || "No description"}
                    </p>
                    <p className="mt-2 text-[9px] uppercase tracking-wider text-slate-600">
                      {detail.active_target_count} active /{" "}
                      {detail.target_count} targets
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => void deleteWatchlist(detail)}
                    disabled={actionBusy}
                    className="self-start rounded-lg border border-rose-400/15 px-3 py-2 text-[9px] font-semibold uppercase tracking-wider text-rose-300 hover:bg-rose-400/[0.05] disabled:opacity-40"
                  >
                    Delete list
                  </button>
                </div>
                <form key={detail.updated_at} onSubmit={renameWatchlist} className="mt-3 grid gap-2 sm:grid-cols-[minmax(0,1fr)_minmax(0,1.5fr)_auto]">
                  <input
                    name="name"
                    defaultValue={detail.name}
                    required
                    maxLength={80}
                    className="rounded-lg border border-white/[0.08] bg-[#060a11] px-3 py-2 text-xs text-slate-200 focus:border-cyan-400/40 focus:outline-none"
                  />
                  <input
                    name="description"
                    defaultValue={detail.description ?? ""}
                    maxLength={500}
                    placeholder="Description"
                    className="rounded-lg border border-white/[0.08] bg-[#060a11] px-3 py-2 text-xs text-slate-200 placeholder:text-slate-700 focus:border-cyan-400/40 focus:outline-none"
                  />
                  <button
                    type="submit"
                    disabled={actionBusy}
                    className="rounded-lg border border-white/[0.08] px-3 py-2 text-[9px] font-semibold uppercase tracking-wider text-slate-400 hover:text-white disabled:opacity-40"
                  >
                    Save list
                  </button>
                </form>
              </div>

              <form onSubmit={addTarget} className="grid gap-2 border-b border-white/[0.07] p-4 sm:p-5 lg:grid-cols-6">
                <label className="text-[9px] font-semibold uppercase tracking-wider text-slate-600">
                  Type
                  <select
                    value={targetType}
                    onChange={(event) =>
                      setTargetType(event.target.value as WatchTargetType)
                    }
                    className="mt-1.5 w-full rounded-lg border border-white/[0.08] bg-[#060a11] px-2.5 py-2.5 text-xs font-normal tracking-normal text-slate-300 focus:border-cyan-400/40 focus:outline-none"
                  >
                    {TARGET_TYPES.map((type) => (
                      <option key={type.value} value={type.value}>
                        {type.label}
                      </option>
                    ))}
                  </select>
                </label>
                <div className="text-[9px] font-semibold uppercase tracking-wider text-slate-600">
                  Network
                  <div className="mt-1.5 rounded-lg border border-white/[0.08] bg-[#060a11] px-2.5 py-2.5">
                    <p className="text-xs font-normal tracking-normal text-slate-300">
                      {capabilities
                        ? solanaNetworkLabel(capabilities.rpc.network)
                        : capabilityError
                          ? "Unavailable"
                          : "Loading..."}
                    </p>
                    <p className="mt-1 text-[9px] normal-case tracking-normal text-slate-600">
                      Mainnet Beta only
                    </p>
                  </div>
                </div>
                <label className="text-[9px] font-semibold uppercase tracking-wider text-slate-600 lg:col-span-2">
                  Address
                  <input
                    value={targetAddress}
                    required
                    minLength={32}
                    maxLength={44}
                    spellCheck={false}
                    onChange={(event) => setTargetAddress(event.target.value)}
                    placeholder="Base58 Solana public key"
                    className="mt-1.5 w-full rounded-lg border border-white/[0.08] bg-[#060a11] px-3 py-2.5 font-mono text-xs font-normal tracking-normal text-slate-200 placeholder:text-slate-700 focus:border-cyan-400/40 focus:outline-none"
                  />
                </label>
                <label className="text-[9px] font-semibold uppercase tracking-wider text-slate-600">
                  Label
                  <input
                    value={targetLabel}
                    maxLength={100}
                    onChange={(event) => setTargetLabel(event.target.value)}
                    placeholder="Optional"
                    className="mt-1.5 w-full rounded-lg border border-white/[0.08] bg-[#060a11] px-3 py-2.5 text-xs font-normal tracking-normal text-slate-200 placeholder:text-slate-700 focus:border-cyan-400/40 focus:outline-none"
                  />
                </label>
                <button
                  type="submit"
                  disabled={
                    actionBusy ||
                    !capabilities ||
                    !targetAddress.trim()
                  }
                  className="self-end rounded-lg border border-cyan-300/20 bg-cyan-300 px-3 py-2.5 text-[10px] font-semibold text-slate-950 hover:bg-cyan-200 disabled:opacity-40"
                >
                  Add target
                </button>
                <label className="text-[9px] font-semibold uppercase tracking-wider text-slate-600 lg:col-span-6">
                  Description
                  <input
                    value={targetDescription}
                    maxLength={500}
                    onChange={(event) =>
                      setTargetDescription(event.target.value)
                    }
                    placeholder="Optional target context"
                    className="mt-1.5 w-full rounded-lg border border-white/[0.08] bg-[#060a11] px-3 py-2.5 text-xs font-normal tracking-normal text-slate-200 placeholder:text-slate-700 focus:border-cyan-400/40 focus:outline-none"
                  />
                </label>
                {capabilityError ? (
                  <p role="alert" className="text-[10px] text-rose-300 lg:col-span-6">
                    {capabilityError}
                  </p>
                ) : null}
              </form>

              <div className="grid gap-2 border-b border-white/[0.07] px-4 py-3 sm:grid-cols-2 sm:px-5">
                <select
                  aria-label="Filter target type"
                  value={typeFilter}
                  onChange={(event) =>
                    setTypeFilter(event.target.value as WatchTargetType | "")
                  }
                  className="rounded-lg border border-white/[0.08] bg-[#060a11] px-2.5 py-2 text-[10px] text-slate-400 focus:border-cyan-400/40 focus:outline-none"
                >
                  <option value="">All target types</option>
                  {TARGET_TYPES.map((type) => (
                    <option key={type.value} value={type.value}>
                      {type.label}
                    </option>
                  ))}
                </select>
                <select
                  aria-label="Filter target status"
                  value={activeFilter}
                  onChange={(event) => setActiveFilter(event.target.value)}
                  className="rounded-lg border border-white/[0.08] bg-[#060a11] px-2.5 py-2 text-[10px] text-slate-400 focus:border-cyan-400/40 focus:outline-none"
                >
                  <option value="all">All statuses</option>
                  <option value="active">Active</option>
                  <option value="paused">Paused</option>
                </select>
              </div>

              {detail.targets.length === 0 ? (
                <EmptyState
                  icon={<WatchlistIcon className="h-5 w-5" />}
                  title="No matching targets"
                  description="Add a wallet, token mint or program address, or adjust the filters."
                />
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full min-w-[1120px] text-left text-[10px]">
                    <caption className="sr-only">
                      Watchlist targets
                    </caption>
                    <thead className="border-b border-white/[0.07] bg-white/[0.015] text-[9px] uppercase tracking-wider text-slate-600">
                      <tr>
                        <th scope="col" className="px-4 py-3">Target</th>
                        <th scope="col" className="px-3 py-3">Type</th>
                        <th scope="col" className="px-3 py-3">Network</th>
                        <th scope="col" className="px-3 py-3">Status</th>
                        <th scope="col" className="px-3 py-3">Monitoring</th>
                        <th scope="col" className="px-3 py-3">Latest scan</th>
                        <th scope="col" className="px-4 py-3 text-right">Actions</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-white/[0.05]">
                      {detail.targets.map((target) => (
                        <tr key={target.id}>
                          <td className="max-w-[300px] px-4 py-3">
                            <div className="flex items-center gap-2">
                              <span className="text-cyan-300">
                                {targetIcon(target.target_type)}
                              </span>
                              <div className="min-w-0">
                                <p className="truncate text-slate-300">
                                  {target.label || target.address}
                                </p>
                                <p className="mt-1 truncate font-mono text-[9px] text-slate-600">
                                  {target.address}
                                </p>
                              </div>
                            </div>
                          </td>
                          <td className="px-3 py-3 uppercase text-slate-400">
                            {target.target_type}
                          </td>
                          <td className="px-3 py-3 text-slate-400">
                            {solanaNetworkLabel(target.network)}
                          </td>
                          <td className="px-3 py-3">
                            <span
                              className={`rounded-full border px-2 py-1 text-[9px] uppercase tracking-wider ${
                                target.active
                                  ? "border-emerald-400/15 text-emerald-300"
                                  : "border-slate-500/15 text-slate-500"
                              }`}
                            >
                              {target.active ? "Active" : "Paused"}
                            </span>
                          </td>
                          <td className="px-3 py-3">
                            <span
                              className={`rounded-full border px-2 py-1 text-[9px] uppercase tracking-wider ${
                                target.monitoring_state === "active"
                                  ? "border-emerald-400/15 text-emerald-300"
                                  : target.monitoring_state === "stale" ||
                                      target.monitoring_state ===
                                        "network_mismatch"
                                    ? "border-amber-400/20 text-amber-300"
                                    : target.monitoring_state ===
                                        "scan_in_progress"
                                      ? "border-cyan-400/20 text-cyan-300"
                                      : "border-slate-500/15 text-slate-500"
                              }`}
                            >
                              {target.monitoring_state.replaceAll("_", " ")}
                            </span>
                            <p className="mt-1 text-[9px] text-slate-600">
                              Success:{" "}
                              {formatTimestamp(
                                target.last_successful_scan_at,
                              )}
                            </p>
                            <p className="text-[9px] text-slate-600">
                              Next:{" "}
                              {formatTimestamp(
                                target.next_scheduled_scan_at,
                              )}
                            </p>
                            {target.last_failure_at ? (
                              <p
                                className="text-[9px] text-rose-300/70"
                                title={target.last_failure_code ?? undefined}
                              >
                                Failure:{" "}
                                {formatTimestamp(target.last_failure_at)}
                              </p>
                            ) : null}
                          </td>
                          <td className="px-3 py-3">
                            <StatusPill status={target.latest_scan_status} />
                            <p className="mt-1 text-[9px] text-slate-600">
                              {formatTimestamp(target.latest_scan_at)}
                            </p>
                          </td>
                          <td className="px-4 py-3">
                            <div className="flex justify-end gap-1.5">
                              <button
                                type="button"
                                onClick={() => void scanTarget(target)}
                                disabled={busyTargetId === target.id}
                                className="rounded border border-cyan-400/15 px-2 py-1 text-[9px] font-semibold uppercase tracking-wider text-cyan-300 hover:bg-cyan-400/[0.05] disabled:opacity-40"
                              >
                                {busyTargetId === target.id ? "Scanning…" : "Scan now"}
                              </button>
                              <button
                                type="button"
                                onClick={() => void inspectTarget(target)}
                                className="rounded border border-white/[0.07] px-2 py-1 text-[9px] uppercase tracking-wider text-slate-500 hover:text-slate-300"
                              >
                                Details
                              </button>
                              <button
                                type="button"
                                onClick={() => void toggleTarget(target)}
                                disabled={busyTargetId === target.id}
                                className="rounded border border-white/[0.07] px-2 py-1 text-[9px] uppercase tracking-wider text-slate-500 hover:text-slate-300 disabled:opacity-40"
                              >
                                {target.active ? "Pause" : "Resume"}
                              </button>
                              <button
                                type="button"
                                onClick={() => void deleteTarget(target)}
                                disabled={busyTargetId === target.id}
                                className="rounded border border-rose-400/10 px-2 py-1 text-[9px] uppercase tracking-wider text-rose-300 hover:bg-rose-400/[0.04] disabled:opacity-40"
                              >
                                Remove
                              </button>
                            </div>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}

              {inspectTargetId ? (
                <div className="border-t border-white/[0.07] p-4 sm:p-5">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <p className="text-[9px] font-semibold uppercase tracking-wider text-slate-600">
                        Target history
                      </p>
                      <p className="mt-1 font-mono text-[10px] text-slate-400">
                        {selectedTarget?.address ?? inspectTargetId}
                      </p>
                    </div>
                    <button
                      type="button"
                      onClick={() => setInspectTargetId(null)}
                      className="text-[9px] uppercase tracking-wider text-slate-600 hover:text-slate-300"
                    >
                      Close
                    </button>
                  </div>
                  {historyLoading ? (
                    <p className="mt-4 text-xs text-cyan-300">Loading history…</p>
                  ) : historyError ? (
                    <p role="alert" className="mt-4 text-xs text-rose-300">
                      {historyError}
                    </p>
                  ) : (
                    <div className="mt-3 grid gap-3 xl:grid-cols-2">
                      <section>
                        <h4 className="text-[9px] font-semibold uppercase tracking-wider text-slate-500">
                          Scans · {targetScans.length}
                        </h4>
                        {targetScans.length === 0 ? (
                          <p className="mt-2 text-xs text-slate-600">
                            No historical scans.
                          </p>
                        ) : (
                          <div className="mt-2 space-y-2">
                            {targetScans.slice(0, 10).map((snapshot, index) => (
                              <details
                                key={snapshot.id}
                                open={index === 0}
                                className="rounded-lg border border-white/[0.06] bg-white/[0.015]"
                              >
                                <summary className="flex cursor-pointer flex-wrap items-center justify-between gap-2 px-3 py-2.5">
                                  <span>
                                    <span className="block text-[10px] text-slate-400">
                                      {formatTimestamp(snapshot.scanned_at)}
                                    </span>
                                    <span className="mt-1 block font-mono text-[8px] text-slate-600">
                                      {snapshot.network
                                        ? solanaNetworkLabel(snapshot.network)
                                        : "Unknown network"}{" "}
                                      /{" "}
                                      {snapshot.detection_evaluation_id
                                        ? `evaluation ${shortIdentifier(snapshot.detection_evaluation_id)}`
                                        : "no evaluation linked"}
                                    </span>
                                  </span>
                                  <StatusPill status={snapshot.scan_status} />
                                  <span className="text-[9px] uppercase tracking-wider text-slate-600">
                                    {snapshot.evidence_completeness}
                                  </span>
                                </summary>
                                <div className="border-t border-white/[0.05]">
                                  {selectedTarget?.target_type === "mint" ? (
                                    <MintEvidenceDetails
                                      snapshot={snapshot}
                                      targetAddress={
                                        selectedTarget.address ??
                                        inspectTargetId
                                      }
                                    />
                                  ) : (
                                    <GenericSnapshotEvidence
                                      snapshot={snapshot}
                                    />
                                  )}
                                </div>
                              </details>
                            ))}
                          </div>
                        )}
                      </section>
                      <section>
                        <h4 className="text-[9px] font-semibold uppercase tracking-wider text-slate-500">
                          Change events · {targetEvents.length}
                        </h4>
                        {targetEvents.length === 0 ? (
                          <p className="mt-2 text-xs text-slate-600">
                            No state changes recorded.
                          </p>
                        ) : (
                          <div className="mt-2 space-y-2">
                            {targetEvents.slice(0, 10).map((event) => (
                              <details
                                key={event.id}
                                className="rounded-lg border border-white/[0.06] bg-white/[0.015]"
                              >
                                <summary className="flex cursor-pointer items-center justify-between gap-2 px-3 py-2.5">
                                  <span className="text-[10px] font-medium text-slate-300">
                                    {event.event_type.replaceAll("_", " ")}
                                  </span>
                                  <span className="text-[9px] text-slate-600">
                                    {formatTimestamp(event.observed_at)}
                                  </span>
                                </summary>
                                <div className="grid gap-2 border-t border-white/[0.05] p-3 xl:grid-cols-2">
                                  <div>
                                    <p className="text-[9px] uppercase tracking-wider text-slate-600">
                                      Previous state
                                    </p>
                                    <pre className="mt-1 max-h-52 overflow-auto text-[9px] leading-4 text-slate-500">
                                      {JSON.stringify(event.previous_state, null, 2)}
                                    </pre>
                                  </div>
                                  <div>
                                    <p className="text-[9px] uppercase tracking-wider text-slate-600">
                                      Current state
                                    </p>
                                    <pre className="mt-1 max-h-52 overflow-auto text-[9px] leading-4 text-slate-500">
                                      {JSON.stringify(event.current_state, null, 2)}
                                    </pre>
                                  </div>
                                  <div className="xl:col-span-2">
                                    <p className="text-[9px] uppercase tracking-wider text-slate-600">
                                      Event provenance
                                    </p>
                                    <pre className="mt-1 max-h-40 overflow-auto text-[9px] leading-4 text-slate-600">
                                      {JSON.stringify(event.evidence_provenance, null, 2)}
                                    </pre>
                                  </div>
                                </div>
                              </details>
                            ))}
                          </div>
                        )}
                      </section>
                    </div>
                  )}
                </div>
              ) : null}
            </>
          ) : null}
        </section>
      </div>
      </Panel>

      <EvidenceNotice title="Automation is opt-in">
        Enabling monitoring changes external RPC activity and requires explicit
        operator review.
      </EvidenceNotice>
    </div>
  );
}
