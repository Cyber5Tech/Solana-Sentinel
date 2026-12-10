"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import {
  CaseIcon,
  ShieldAlertIcon,
  TokenIcon,
  WatchtowerIcon,
} from "./icons";
import { MetricCard } from "./metric-card";
import { WorkspaceShortcut } from "./workspace-pages";
import type { SystemCapabilitiesResponse } from "@/lib/api/capabilities-types";

const baseMetrics = [
  {
    label: "Watchtower",
    value: "LIVE",
    detail: "Mint, holder and deterministic detection services available",
    tone: "cyan" as const,
    icon: <WatchtowerIcon className="h-[18px] w-[18px]" />,
  },
  {
    label: "Alert persistence",
    value: "SQLITE",
    detail: "Findings survive backend restarts",
    tone: "rose" as const,
    icon: <ShieldAlertIcon className="h-[18px] w-[18px]" />,
  },
  {
    label: "Sentinel",
    value: "EVIDENCE",
    detail: "AI-assisted reports remain citation-bound",
    tone: "amber" as const,
    icon: <CaseIcon className="h-[18px] w-[18px]" />,
  },
];

export function OverviewDashboard() {
  const [marketDataState, setMarketDataState] = useState<
    "checking" | "configured" | "not_configured" | "unavailable"
  >("checking");

  useEffect(() => {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 8_000);
    let active = true;

    async function loadCapabilities() {
      try {
        const response = await fetch("/api/backend/system/capabilities", {
          cache: "no-store",
          headers: { Accept: "application/json" },
          signal: controller.signal,
        });
        if (!response.ok) {
          throw new Error("Capability status is unavailable.");
        }
        const payload =
          (await response.json()) as SystemCapabilitiesResponse;
        if (active) {
          setMarketDataState(
            payload.coingecko.credentials_configured
              ? "configured"
              : "not_configured",
          );
        }
      } catch {
        if (active) setMarketDataState("unavailable");
      } finally {
        clearTimeout(timeout);
      }
    }

    void loadCapabilities();
    return () => {
      active = false;
      clearTimeout(timeout);
      controller.abort();
    };
  }, []);

  const marketMetric = {
    label: "Market data",
    value: {
      checking: "CHECKING",
      configured: "CONFIGURED",
      not_configured: "NOT CONFIGURED",
      unavailable: "UNAVAILABLE",
    }[marketDataState],
    detail: {
      checking: "Reading sanitized CoinGecko capability status",
      configured:
        "CoinGecko credentials are configured; live provider health is not verified",
      not_configured:
        "CoinGecko credentials are not configured; market evidence is unavailable",
      unavailable:
        "Backend capability status is unavailable; market data is not assumed available",
    }[marketDataState],
    tone: {
      checking: "cyan" as const,
      configured: "emerald" as const,
      not_configured: "amber" as const,
      unavailable: "rose" as const,
    }[marketDataState],
    icon: <TokenIcon className="h-[18px] w-[18px]" />,
  };
  const metrics = [...baseMetrics, marketMetric];

  return (
    <main
      id="overview"
      className="mx-auto w-full max-w-[1600px] px-4 py-6 sm:px-6 sm:py-8 xl:px-8"
    >
      <section className="relative overflow-hidden rounded-2xl border border-cyan-400/[0.12] bg-[#0a111b] px-5 py-6 sm:px-7 sm:py-7">
        <div
          aria-hidden="true"
          className="absolute inset-y-0 right-0 w-1/2 bg-[linear-gradient(115deg,transparent_25%,rgba(34,211,238,.045)_50%,transparent_75%)]"
        />
        <div className="relative flex flex-col justify-between gap-6 xl:flex-row xl:items-end">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <span className="inline-flex items-center gap-2 rounded-full border border-white/[0.07] bg-white/[0.025] px-2.5 py-1 text-[9px] font-semibold uppercase tracking-[0.18em] text-slate-400">
                <span className="h-1.5 w-1.5 rounded-full bg-cyan-300" />
                Control plane overview
              </span>
              <span className="rounded-full border border-cyan-400/15 bg-cyan-400/[0.055] px-2.5 py-1 text-[9px] font-semibold uppercase tracking-[0.14em] text-cyan-300">
                Evidence first
              </span>
            </div>
            <h2 className="mt-4 max-w-3xl text-2xl font-semibold tracking-[-0.025em] text-white sm:text-3xl">
              Threat surface at a glance
            </h2>
            <p className="mt-2 max-w-2xl text-sm leading-6 text-slate-500">
              Watchtower collects deterministic Solana evidence while Sentinel
              turns persistent findings into cited, auditable investigations.
              No automatic safe or malicious verdict is produced.
            </p>
          </div>
          <div className="space-y-3">
            <div className="grid grid-cols-2 gap-x-6 gap-y-3 rounded-xl border border-white/[0.06] bg-[#060a11]/65 px-4 py-3 text-xs">
              <div>
                <p className="text-[9px] font-semibold uppercase tracking-[0.16em] text-slate-600">
                  Watchtower
                </p>
                <p className="mt-1 font-medium text-slate-400">
                  Monitoring engine
                </p>
              </div>
              <div>
                <p className="text-[9px] font-semibold uppercase tracking-[0.16em] text-slate-600">
                  Sentinel
                </p>
                <p className="mt-1 font-medium text-slate-400">
                  Investigation engine
                </p>
              </div>
            </div>
            <Link
              href="/demo"
              className="flex items-center justify-between rounded-xl border border-cyan-400/20 bg-cyan-400/[0.07] px-4 py-3 text-[10px] font-semibold uppercase tracking-[0.14em] text-cyan-200 transition hover:bg-cyan-400/[0.11]"
            >
              Start guided demo
              <span aria-hidden="true">→</span>
            </Link>
          </div>
        </div>
      </section>

      <section
        aria-label="Platform capabilities"
        className="mt-5 grid gap-3 sm:grid-cols-2 xl:grid-cols-4"
      >
        {metrics.map((metric) => (
          <MetricCard key={metric.label} {...metric} />
        ))}
      </section>

      <section className="mt-5">
        <div className="mb-3 flex items-end justify-between gap-4">
          <div>
            <p className="text-[9px] font-semibold uppercase tracking-[0.18em] text-cyan-400">
              Security workspaces
            </p>
            <h2 className="mt-1 text-lg font-semibold text-white">
              Open an operational view
            </h2>
          </div>
          <p className="hidden text-[10px] uppercase tracking-wider text-slate-600 sm:block">
            Live backend integration
          </p>
        </div>
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
          <WorkspaceShortcut
            href="/watchtower"
            label="Watchtower"
            description="Run token, mint, holder and deterministic detection workflows."
            icon="watchtower"
          />
          <WorkspaceShortcut
            href="/alerts"
            label="Alert Management"
            description="Review persistent findings, evidence and lifecycle status."
            icon="alerts"
          />
          <WorkspaceShortcut
            href="/sentinel"
            label="Sentinel"
            description="Investigate alerts and evaluations with cited AI analysis."
            icon="sentinel"
          />
          <WorkspaceShortcut
            href="/investigations"
            label="Investigations"
            description="Start or reopen evidence-grounded investigation reports."
            icon="investigations"
          />
        </div>
      </section>
    </main>
  );
}
