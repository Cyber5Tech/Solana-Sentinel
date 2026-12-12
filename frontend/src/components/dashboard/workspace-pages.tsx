import Link from "next/link";
import type { ReactNode } from "react";

import { PageHeader } from "@/components/dashboard/panel";
import { SentinelInvestigation } from "@/components/sentinel/sentinel-investigation";
import { TokenDueDiligence } from "@/components/sentinel/token-due-diligence";
import { SystemCapabilities } from "@/components/settings/system-capabilities";
import { ThreatIntelligenceWorkspace as ThreatIntelligenceManagement } from "@/components/threat-intelligence/threat-intelligence-workspace";
import { AlertManagement } from "@/components/watchtower/alert-management";
import { DetectionConsole } from "@/components/watchtower/detection-console";
import { HolderIntelligence } from "@/components/watchtower/holder-intelligence";
import { MintInspector } from "@/components/watchtower/mint-inspector";
import { TokenScanner } from "@/components/watchtower/token-scanner";
import { WatchlistsWorkspace as WatchlistsManagement } from "@/components/watchlists/watchlists-workspace";

import {
  IntelligenceIcon,
  InvestigationIcon,
  ShieldAlertIcon,
  WatchtowerIcon,
} from "./icons";

function WorkspacePage({
  title,
  description,
  children,
  actions,
}: {
  title: string;
  description: string;
  children: ReactNode;
  actions?: ReactNode;
}) {
  return (
    <div className="ops-page">
      <PageHeader title={title} description={description} actions={actions} />
      <div className="grid min-w-0 gap-4">{children}</div>
    </div>
  );
}

export function WatchtowerWorkspace() {
  return (
    <WorkspacePage
      title="Watchtower"
      description="Inspect a mint across evidence workflows and run deterministic detection."
    >
      <DetectionConsole />
    </WorkspacePage>
  );
}

export function OnchainScannerWorkspace() {
  return (
    <WorkspacePage
      title="Onchain Scanner"
      description="Inspect CoinGecko market, liquidity, turnover and pool context."
    >
      <TokenScanner />
    </WorkspacePage>
  );
}

export function MintInspectorWorkspace() {
  return (
    <WorkspacePage
      title="Mint Inspector"
      description="Inspect SPL Token or Token-2022 account state and RPC provenance."
    >
      <MintInspector />
    </WorkspacePage>
  );
}

export function HolderIntelligenceWorkspace() {
  return (
    <WorkspacePage
      title="Holder Intelligence"
      description="Analyze the largest token accounts with explicit sample coverage."
    >
      <HolderIntelligence />
    </WorkspacePage>
  );
}

export function AlertsWorkspace() {
  return (
    <WorkspacePage
      title="Alert Management"
      description="Triage persistent findings and related investigations."
    >
      <AlertManagement />
    </WorkspacePage>
  );
}

export function SentinelWorkspace() {
  return (
    <WorkspacePage
      title="Sentinel"
      description="Investigate stored evidence with confidence and uncertainty."
    >
      <details open className="ops-data-surface">
        <summary className="cursor-pointer border-b border-[var(--sentinel-border-subtle)] px-4 py-3 text-xs font-medium text-[var(--sentinel-text)]">
          Token due diligence
        </summary>
        <div className="p-4">
          <TokenDueDiligence />
        </div>
      </details>
      <details className="ops-data-surface">
        <summary className="cursor-pointer px-4 py-3 text-xs font-medium text-[var(--sentinel-text)]">
          Alert and evaluation investigation
        </summary>
        <div className="p-4">
          <SentinelInvestigation
            title="Alert and evaluation investigation"
            description="Select stored Watchtower evidence, run an explicit investigation and review the citation-bound report."
          />
        </div>
      </details>
    </WorkspacePage>
  );
}

export function InvestigationsWorkspace() {
  return (
    <WorkspacePage
      title="Investigations"
      description="Review immutable reports and reopen evidence-grounded analyses."
    >
      <SentinelInvestigation
        id="sentinel-investigation"
        title="Investigation reports"
        description="Review previous reports or start a new investigation from persistent Watchtower evidence."
      />
    </WorkspacePage>
  );
}

export function ThreatIntelligenceWorkspace() {
  return (
    <WorkspacePage
      title="Threat Intelligence"
      description="Browse historical third-party observations separately from direct evidence."
    >
      <ThreatIntelligenceManagement />
    </WorkspacePage>
  );
}

export function WatchlistsWorkspace() {
  return (
    <WorkspacePage
      title="Watchlists"
      description="Manage mints and programs with explicit monitoring state."
    >
      <WatchlistsManagement />
    </WorkspacePage>
  );
}

export function SettingsWorkspace() {
  return (
    <WorkspacePage
      title="Settings"
      description="Review sanitized environment capabilities without exposing secrets."
    >
      <SystemCapabilities />
    </WorkspacePage>
  );
}

export function WorkspaceShortcut({
  href,
  label,
  description,
  icon,
}: {
  href: string;
  label: string;
  description: string;
  icon: "watchtower" | "alerts" | "sentinel" | "investigations";
}) {
  const icons = {
    watchtower: WatchtowerIcon,
    alerts: ShieldAlertIcon,
    sentinel: IntelligenceIcon,
    investigations: InvestigationIcon,
  };
  const Icon = icons[icon];

  return (
    <Link
      href={href}
      className="group flex min-h-14 items-center gap-3 rounded-md border border-[var(--sentinel-border)] bg-[var(--sentinel-surface)] px-4 py-3 transition hover:border-[var(--sentinel-border-strong)] hover:bg-[var(--sentinel-surface-hover)]"
    >
      <span className="grid h-8 w-8 place-items-center rounded-md border border-[var(--sentinel-border)] text-[var(--sentinel-text-secondary)]">
        <Icon className="h-4 w-4" />
      </span>
      <span className="min-w-0">
        <span className="block text-xs font-semibold text-[var(--sentinel-text)]">
          {label}
        </span>
        <span className="mt-0.5 block text-[10px] leading-4 text-[var(--sentinel-text-muted)]">
          {description}
        </span>
      </span>
    </Link>
  );
}
