import Link from "next/link";
import type { ReactNode } from "react";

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
  ArrowIcon,
  IntelligenceIcon,
  InvestigationIcon,
  ShieldAlertIcon,
  WatchtowerIcon,
} from "./icons";

function WorkspacePage({
  id,
  eyebrow,
  title,
  description,
  children,
}: {
  id: string;
  eyebrow: string;
  title: string;
  description: string;
  children: ReactNode;
}) {
  return (
    <main
      id={id}
      className="mx-auto w-full max-w-[1600px] px-4 py-6 sm:px-6 sm:py-8 xl:px-8"
    >
      <header className="mb-5 rounded-2xl border border-cyan-400/[0.1] bg-[#0a111b] px-5 py-5 sm:px-6">
        <p className="text-[9px] font-semibold uppercase tracking-[0.2em] text-cyan-400">
          {eyebrow}
        </p>
        <h2 className="mt-2 text-2xl font-semibold tracking-[-0.02em] text-white">
          {title}
        </h2>
        <p className="mt-2 max-w-3xl text-sm leading-6 text-slate-500">
          {description}
        </p>
      </header>
      <div className="grid gap-5">{children}</div>
    </main>
  );
}

export function WatchtowerWorkspace() {
  return (
    <WorkspacePage
      id="watchtower"
      eyebrow="Monitoring engine"
      title="Watchtower"
      description="Inspect Solana mints, analyze holder evidence, review token market context and run deterministic detection rules."
    >
      <DetectionConsole />
      <MintInspector />
      <HolderIntelligence />
      <TokenScanner />
    </WorkspacePage>
  );
}

export function AlertsWorkspace() {
  return (
    <WorkspacePage
      id="alerts-workspace"
      eyebrow="Persistent findings"
      title="Alert Management"
      description="Triage evidence-backed Watchtower findings while preserving observations, status history and provenance."
    >
      <AlertManagement />
    </WorkspacePage>
  );
}

export function SentinelWorkspace() {
  return (
    <WorkspacePage
      id="sentinel"
      eyebrow="Investigation engine"
      title="Sentinel"
      description="Launch a token-first due-diligence agent or investigate an existing alert and detection evaluation with evidence-cited analysis."
    >
      <TokenDueDiligence />
      <SentinelInvestigation
        title="Alert and evaluation investigation"
        description="Continue the existing evidence-grounded Sentinel workflow for a persistent alert or historical Watchtower evaluation."
      />
    </WorkspacePage>
  );
}

export function InvestigationsWorkspace() {
  return (
    <WorkspacePage
      id="investigations"
      eyebrow="Investigation workspace"
      title="Investigations"
      description="Select an alert or evaluation, run evidence-grounded analysis and reopen previous reports."
    >
      <SentinelInvestigation
        id="sentinel-investigation"
        title="Investigation reports"
        description="Review prior Sentinel reports or start a new investigation from stored Watchtower evidence."
      />
    </WorkspacePage>
  );
}

export function ThreatIntelligenceWorkspace() {
  return (
    <WorkspacePage
      id="threat-intelligence"
      eyebrow="Intelligence workspace"
      title="Threat Intelligence"
      description="Query provider-attributed external claims while keeping Watchtower evidence and Sentinel analysis separate."
    >
      <ThreatIntelligenceManagement />
    </WorkspacePage>
  );
}

export function WatchlistsWorkspace() {
  return (
    <WorkspacePage
      id="watchlists"
      eyebrow="Monitoring scope"
      title="Watchlists"
      description="Manage addresses and assets that require enhanced monitoring."
    >
      <WatchlistsManagement />
    </WorkspacePage>
  );
}

export function SettingsWorkspace() {
  return (
    <WorkspacePage
      id="settings"
      eyebrow="Workspace configuration"
      title="Settings"
      description="Review the current security workspace and service configuration."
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
      className="group rounded-xl border border-white/[0.07] bg-[#0b111b] p-4 transition hover:border-cyan-400/20 hover:bg-[#0d1521]"
    >
      <span className="grid h-9 w-9 place-items-center rounded-lg border border-white/[0.07] bg-white/[0.025] text-cyan-300">
        <Icon className="h-4 w-4" />
      </span>
      <span className="mt-3 block text-sm font-semibold text-slate-200">
        {label}
      </span>
      <span className="mt-1 block text-xs leading-5 text-slate-500">
        {description}
      </span>
      <span className="mt-3 inline-flex items-center gap-1.5 text-[9px] font-semibold uppercase tracking-wider text-slate-600 group-hover:text-cyan-300">
        Open workspace
        <ArrowIcon className="h-3.5 w-3.5" />
      </span>
    </Link>
  );
}
