"use client";

import { useEffect, useState } from "react";

import { CaseIcon, IntelligenceIcon, RefreshIcon, SettingsIcon, ShieldAlertIcon, WatchtowerIcon } from "@/components/dashboard/icons";
import { Panel } from "@/components/dashboard/panel";
import type { SystemCapabilitiesResponse } from "@/lib/api/capabilities-types";
import {
  solanaNetworkLabel,
  solanaNetworkRole,
} from "@/lib/solana-networks";

type LoadState = "loading" | "connected" | "unavailable";

function formatSeconds(value: number) {
  return Number.isInteger(value) ? `${value}s` : `${value.toFixed(1)}s`;
}

function StatusBadge({
  active,
  activeLabel = "Configured",
  inactiveLabel = "Not configured",
}: {
  active: boolean;
  activeLabel?: string;
  inactiveLabel?: string;
}) {
  return (
    <span
      className={`rounded-full border px-2 py-1 text-[9px] font-semibold uppercase tracking-wider ${
        active
          ? "border-emerald-400/20 bg-emerald-400/[0.05] text-emerald-300"
          : "border-amber-400/20 bg-amber-400/[0.05] text-amber-300"
      }`}
    >
      {active ? activeLabel : inactiveLabel}
    </span>
  );
}

function InfoCard({
  label,
  value,
  detail,
}: {
  label: string;
  value: string;
  detail?: string;
}) {
  return (
    <div className="rounded-lg border border-white/[0.06] bg-white/[0.015] p-3">
      <dt className="text-[9px] font-semibold uppercase tracking-wider text-slate-600">
        {label}
      </dt>
      <dd className="mt-1.5 break-all text-xs font-medium text-slate-300">
        {value}
      </dd>
      {detail ? (
        <dd className="mt-1 text-[9px] leading-4 text-slate-600">{detail}</dd>
      ) : null}
    </div>
  );
}

export function SystemCapabilities() {
  const [state, setState] = useState<LoadState>("loading");
  const [capabilities, setCapabilities] =
    useState<SystemCapabilitiesResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [refreshToken, setRefreshToken] = useState(0);

  useEffect(() => {
    let cancelled = false;
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 12_000);

    async function loadCapabilities() {
      setState("loading");
      setError(null);
      try {
        const response = await fetch("/api/backend/system/capabilities", {
          cache: "no-store",
          headers: { Accept: "application/json" },
          signal: controller.signal,
        });
        const payload = (await response.json()) as
          | SystemCapabilitiesResponse
          | { error?: string };
        if (!response.ok) {
          throw new Error(
            "error" in payload && payload.error
              ? payload.error
              : "System capabilities are unavailable.",
          );
        }
        if (!cancelled) {
          setCapabilities(payload as SystemCapabilitiesResponse);
          setState("connected");
        }
      } catch (loadError) {
        if (!cancelled) {
          setState("unavailable");
          setError(
            controller.signal.aborted
              ? "The backend capability request timed out."
              : loadError instanceof Error
                ? loadError.message
                : "System capabilities are unavailable.",
          );
        }
      } finally {
        clearTimeout(timeout);
      }
    }

    void loadCapabilities();
    return () => {
      cancelled = true;
      clearTimeout(timeout);
      controller.abort();
    };
  }, [refreshToken]);

  const statusStyles = {
    loading: "border-amber-400/20 bg-amber-400/[0.05] text-amber-300",
    connected:
      "border-emerald-400/20 bg-emerald-400/[0.05] text-emerald-300",
    unavailable: "border-rose-400/20 bg-rose-400/[0.05] text-rose-300",
  }[state];

  const capabilityItems = capabilities
    ? [
        [
          "Mint inspection",
          capabilities.capabilities.mint_inspection,
          "Available",
          "Unavailable",
        ],
        [
          "Holder analysis",
          capabilities.capabilities.holder_analysis,
          "Available",
          "Unavailable",
        ],
        [
          "Deterministic detection",
          capabilities.capabilities.deterministic_detection,
          "Available",
          "Unavailable",
        ],
        [
          "Token market scanning",
          capabilities.capabilities.token_market_scanning,
          "Available",
          "Credentials required",
        ],
        [
          "Persistent alerts",
          capabilities.capabilities.persistent_alerts,
          "Available",
          "Unavailable",
        ],
        [
          "Sentinel investigation",
          capabilities.capabilities.sentinel_investigation,
          "Available",
          "Credentials required",
        ],
        [
          "Token due diligence",
          capabilities.capabilities.token_due_diligence,
          "Available",
          "Credentials required",
        ],
        [
          "Investigation history",
          capabilities.capabilities.investigation_history,
          "Available",
          "Unavailable",
        ],
        [
          "Watchlists",
          capabilities.capabilities.watchlist_management,
          "Available",
          "Not implemented",
        ],
        [
          "External threat intelligence",
          capabilities.capabilities.external_threat_intelligence,
          "Available",
          "Not implemented",
        ],
      ] as const
    : [];

  return (
    <Panel
      title="Runtime capabilities"
      description="Read-only configuration reported by the backend. Credentials and infrastructure paths are never returned to the browser."
      badge={<span className={`rounded-full border px-2 py-1 text-[9px] font-semibold uppercase tracking-[0.14em] ${statusStyles}`}>
        {state === "loading"
          ? "Checking"
          : state === "connected"
            ? "Connected"
            : "Unavailable"}
      </span>}
      action={
        <button
          type="button"
          onClick={() => setRefreshToken((value) => value + 1)}
          disabled={state === "loading"}
          className="inline-flex items-center gap-1.5 rounded-lg border border-white/[0.08] px-2.5 py-1.5 text-[9px] font-medium uppercase tracking-wider text-slate-500 transition hover:border-white/[0.14] hover:text-slate-300 disabled:opacity-40"
        >
          <RefreshIcon className={`h-3.5 w-3.5 ${state === "loading" ? "animate-spin" : ""}`} />
          Refresh
        </button>
      }
    >
      <div aria-live="polite" aria-busy={state === "loading"}>
        {state === "loading" ? (
          <div className="flex min-h-56 items-center justify-center gap-3 px-6 py-10 text-xs font-medium text-cyan-300">
            <span className="h-4 w-4 animate-spin rounded-full border-2 border-cyan-300/20 border-t-cyan-300" />
            Reading backend capabilities
          </div>
        ) : state === "unavailable" || !capabilities ? (
          <div
            role="alert"
            className="flex min-h-56 flex-col items-center justify-center px-6 py-10 text-center"
          >
            <ShieldAlertIcon className="h-5 w-5 text-rose-300" />
            <p className="mt-3 text-sm font-medium text-rose-200">
              Configuration unavailable
            </p>
            <p className="mt-1 max-w-md text-xs leading-5 text-slate-500">
              {error ?? "The backend did not return capability information."}
            </p>
          </div>
        ) : (
          <div className="space-y-5 p-4 sm:p-5">
            <section>
              <div className="mb-2 flex items-center gap-2">
                <SettingsIcon className="h-4 w-4 text-cyan-300" />
                <h3 className="text-[10px] font-semibold uppercase tracking-[0.16em] text-slate-500">
                  Application
                </h3>
              </div>
              <dl className="grid gap-3 sm:grid-cols-3">
                <InfoCard
                  label="Service"
                  value={capabilities.application.service}
                />
                <InfoCard
                  label="Version"
                  value={capabilities.application.version}
                />
                <InfoCard
                  label="Environment"
                  value={capabilities.application.environment}
                />
              </dl>
            </section>

            <section>
              <div className="mb-2 flex items-center gap-2">
                <WatchtowerIcon className="h-4 w-4 text-cyan-300" />
                <h3 className="text-[10px] font-semibold uppercase tracking-[0.16em] text-slate-500">
                  Solana RPC
                </h3>
              </div>
              <dl className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
                <InfoCard
                  label="Network"
                  value={solanaNetworkLabel(capabilities.rpc.network)}
                  detail={solanaNetworkRole(capabilities.rpc.network)}
                />
                <InfoCard
                  label="Sanitized host"
                  value={capabilities.rpc.host}
                />
                <InfoCard
                  label="Request timeout"
                  value={formatSeconds(capabilities.rpc.timeout_seconds)}
                />
                <InfoCard
                  label="Maximum attempts"
                  value={String(capabilities.rpc.max_attempts)}
                />
                <InfoCard
                  label="Retry base"
                  value={formatSeconds(capabilities.rpc.retry_base_seconds)}
                />
                <InfoCard
                  label="Maximum retry delay"
                  value={formatSeconds(capabilities.rpc.retry_max_seconds)}
                />
              </dl>
            </section>

            <div className="grid gap-5 xl:grid-cols-2">
              <section>
                <div className="mb-2 flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <IntelligenceIcon className="h-4 w-4 text-violet-300" />
                    <h3 className="text-[10px] font-semibold uppercase tracking-[0.16em] text-slate-500">
                      AI provider
                    </h3>
                  </div>
                  <StatusBadge
                    active={capabilities.ai.credentials_configured}
                    activeLabel="Key configured"
                    inactiveLabel="Key missing"
                  />
                </div>
                <dl className="grid gap-3 sm:grid-cols-2">
                  <InfoCard
                    label="Provider"
                    value={capabilities.ai.provider}
                  />
                  <InfoCard label="Model" value={capabilities.ai.model} />
                  <InfoCard
                    label="Request timeout"
                    value={formatSeconds(capabilities.ai.timeout_seconds)}
                  />
                  <InfoCard
                    label="Maximum output"
                    value={`${capabilities.ai.max_output_tokens} tokens`}
                  />
                </dl>
              </section>

              <section>
                <div className="mb-2 flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <CaseIcon className="h-4 w-4 text-emerald-300" />
                    <h3 className="text-[10px] font-semibold uppercase tracking-[0.16em] text-slate-500">
                      Data services
                    </h3>
                  </div>
                  <StatusBadge
                    active={capabilities.coingecko.credentials_configured}
                    activeLabel="CoinGecko configured"
                    inactiveLabel="CoinGecko missing"
                  />
                </div>
                <dl className="grid gap-3 sm:grid-cols-2">
                  <InfoCard
                    label="CoinGecko timeout"
                    value={formatSeconds(
                      capabilities.coingecko.timeout_seconds,
                    )}
                  />
                  <InfoCard
                    label="Database"
                    value={capabilities.database.type}
                  />
                  <InfoCard
                    label="Database status"
                    value={capabilities.database.status}
                  />
                  <InfoCard
                    label="Schema version"
                    value={String(capabilities.database.schema_version)}
                  />
                </dl>
              </section>
            </div>

            <section>
              <div className="mb-2 flex items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <IntelligenceIcon className="h-4 w-4 text-amber-300" />
                  <h3 className="text-[10px] font-semibold uppercase tracking-[0.16em] text-slate-500">
                    External threat intelligence
                  </h3>
                </div>
                <StatusBadge
                  active={
                    capabilities.goplus.enabled &&
                    capabilities.goplus.credentials_configured
                  }
                  activeLabel="GoPlus ready"
                  inactiveLabel="GoPlus unavailable"
                />
              </div>
              <dl className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
                <InfoCard label="Provider" value="GoPlus Security" />
                <InfoCard
                  label="Authentication"
                  value={capabilities.goplus.authentication_mode.replaceAll(
                    "_",
                    " ",
                  )}
                />
                <InfoCard
                  label="Sanitized host"
                  value={capabilities.goplus.host}
                />
                <InfoCard
                  label="Subject types"
                  value={capabilities.goplus.supported_subject_types.join(
                    ", ",
                  )}
                />
                <InfoCard
                  label="Request timeout"
                  value={formatSeconds(
                    capabilities.goplus.timeout_seconds,
                  )}
                />
              </dl>
              <p className="mt-2 text-[9px] leading-4 text-slate-600">
                GoPlus findings are third-party claims. External evidence
                currently supports Mainnet Beta only and does not create an
                automatic security verdict.
              </p>
            </section>

            <section>
              <h3 className="text-[10px] font-semibold uppercase tracking-[0.16em] text-slate-500">
                Service capabilities
              </h3>
              <div className="mt-2 grid gap-2 sm:grid-cols-2 xl:grid-cols-3">
                {capabilityItems.map(
                  ([label, active, activeLabel, inactiveLabel]) => (
                    <div
                      key={label}
                      className="flex items-center justify-between gap-3 rounded-lg border border-white/[0.06] bg-white/[0.015] px-3 py-2.5"
                    >
                      <span className="text-[10px] font-medium text-slate-400">
                        {label}
                      </span>
                      <StatusBadge
                        active={active}
                        activeLabel={activeLabel}
                        inactiveLabel={inactiveLabel}
                      />
                    </div>
                  ),
                )}
              </div>
            </section>

            <p className="border-t border-white/[0.06] pt-3 text-[10px] leading-4 text-slate-600">
              Configuration is environment-managed and read-only in the
              browser. API keys, RPC paths, query parameters, keypair paths and
              database filesystem paths are intentionally excluded.
            </p>
          </div>
        )}
      </div>
    </Panel>
  );
}
