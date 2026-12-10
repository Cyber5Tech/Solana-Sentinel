"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";

import { BackendStatus } from "./backend-status";
import { useOperatorAuth } from "@/components/auth/operator-gate";
import {
  ActivityIcon,
  CloseIcon,
  IntelligenceIcon,
  InvestigationIcon,
  MenuIcon,
  OverviewIcon,
  SentinelMark,
  SettingsIcon,
  ShieldAlertIcon,
  WatchlistIcon,
  WatchtowerIcon,
} from "./icons";

const navigation = [
  {
    label: "Overview",
    href: "/",
    icon: OverviewIcon,
  },
  {
    label: "Demo Mode",
    href: "/demo",
    icon: SentinelMark,
  },
  {
    label: "Watchtower",
    href: "/watchtower",
    icon: WatchtowerIcon,
  },
  {
    label: "Alert Management",
    href: "/alerts",
    icon: ShieldAlertIcon,
  },
  {
    label: "Sentinel",
    href: "/sentinel",
    icon: InvestigationIcon,
  },
  {
    label: "Investigations",
    href: "/investigations",
    icon: InvestigationIcon,
  },
  {
    label: "Threat Intelligence",
    href: "/threat-intelligence",
    icon: IntelligenceIcon,
  },
  {
    label: "Watchlists",
    href: "/watchlists",
    icon: WatchlistIcon,
  },
  {
    label: "Settings",
    href: "/settings",
    icon: SettingsIcon,
  },
];

export function DashboardShell({ children }: { children: ReactNode }) {
  const { authMode, logout } = useOperatorAuth();
  const pathname = usePathname();
  const [mobileNavigationOpen, setMobileNavigationOpen] = useState(false);
  const publicDemo = authMode === "public_demo";
  const visibleNavigation = publicDemo
    ? navigation.filter(
        (item) => item.href !== "/settings" && item.href !== "/watchlists",
      )
    : navigation;
  const activeItem =
    visibleNavigation.find((item) => item.href === pathname) ??
    visibleNavigation[0];

  useEffect(() => {
    if (!mobileNavigationOpen) {
      return;
    }

    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") {
        setMobileNavigationOpen(false);
      }
    }

    document.addEventListener("keydown", handleKeyDown);
    return () => document.removeEventListener("keydown", handleKeyDown);
  }, [mobileNavigationOpen]);

  function closeMobileNavigation() {
    setMobileNavigationOpen(false);
  }

  return (
    <div className="min-h-screen bg-[#060a11]">
      <a
        href="#workspace-content"
        className="sr-only z-[100] rounded-md bg-cyan-300 px-4 py-2 font-semibold text-slate-950 focus:not-sr-only focus:fixed focus:left-4 focus:top-4"
      >
        Skip to dashboard content
      </a>

      <button
        type="button"
        aria-label="Close navigation"
        className={`fixed inset-0 z-40 bg-slate-950/80 backdrop-blur-sm transition-opacity lg:hidden ${
          mobileNavigationOpen
            ? "visible opacity-100"
            : "invisible opacity-0"
        }`}
        onClick={closeMobileNavigation}
      />

      <aside
        id="dashboard-sidebar"
        aria-label="Dashboard navigation"
        className={`fixed inset-y-0 left-0 z-50 flex w-[17rem] flex-col border-r border-white/[0.07] bg-[#080d16] transition-transform duration-200 lg:visible lg:translate-x-0 ${
          mobileNavigationOpen
            ? "visible translate-x-0"
            : "invisible -translate-x-full"
        }`}
      >
        <div className="flex h-20 items-center justify-between border-b border-white/[0.07] px-5">
          <Link
            href="/"
            className="flex min-w-0 items-center gap-3 rounded-lg focus-visible:outline-none"
            onClick={closeMobileNavigation}
          >
            <span className="grid h-10 w-10 shrink-0 place-items-center rounded-xl border border-cyan-300/20 bg-cyan-300/[0.06] text-cyan-300 shadow-[0_0_28px_rgba(34,211,238,.08)]">
              <SentinelMark className="h-7 w-7" />
            </span>
            <span className="min-w-0">
              <span className="block text-[10px] font-semibold uppercase tracking-[0.24em] text-cyan-400">
                Solana
              </span>
              <span className="block text-[17px] font-semibold tracking-tight text-white">
                Sentinel
              </span>
            </span>
          </Link>
          <button
            type="button"
            aria-label="Close navigation"
            className="grid h-9 w-9 place-items-center rounded-lg text-slate-500 hover:bg-white/[0.05] hover:text-white lg:hidden"
            onClick={closeMobileNavigation}
          >
            <CloseIcon className="h-5 w-5" />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto px-3 py-5">
          <p className="px-3 text-[9px] font-semibold uppercase tracking-[0.24em] text-slate-600">
            Security workspace
          </p>
          <nav aria-label="Primary" className="mt-3 space-y-1">
            {visibleNavigation.map((item) => {
              const Icon = item.icon;
              const isActive = item.href === pathname;

              return (
                <Link
                  key={item.label}
                  href={item.href}
                  aria-current={isActive ? "page" : undefined}
                  className={`group flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition ${
                    isActive
                      ? "border border-cyan-400/15 bg-cyan-400/[0.075] text-cyan-100 shadow-[inset_3px_0_0_0_#22d3ee]"
                      : "border border-transparent text-slate-400 hover:bg-white/[0.035] hover:text-slate-100"
                  }`}
                  onClick={closeMobileNavigation}
                >
                  <Icon
                    className={`h-[18px] w-[18px] ${
                      isActive
                        ? "text-cyan-300"
                        : "text-slate-600 group-hover:text-slate-400"
                    }`}
                  />
                  <span>{item.label}</span>
                </Link>
              );
            })}
          </nav>

          <div className="mt-8 rounded-xl border border-white/[0.06] bg-white/[0.018] p-3.5">
            <div className="flex items-center gap-2 text-[10px] font-semibold uppercase tracking-[0.18em] text-slate-500">
              <ActivityIcon className="h-3.5 w-3.5 text-slate-600" />
              Engine status
            </div>
            <div className="mt-3 space-y-3">
              <div className="flex items-center justify-between gap-3">
                <div>
                  <p className="text-xs font-medium text-slate-300">Watchtower</p>
                  <p className="mt-0.5 text-[10px] text-slate-600">Monitoring</p>
                </div>
                <span className="rounded-full border border-white/[0.07] px-2 py-1 text-[9px] font-semibold uppercase tracking-wider text-slate-500">
                  Standby
                </span>
              </div>
              <div className="flex items-center justify-between gap-3">
                <div>
                  <p className="text-xs font-medium text-slate-300">Sentinel</p>
                  <p className="mt-0.5 text-[10px] text-slate-600">
                    Investigation
                  </p>
                </div>
                <span className="rounded-full border border-white/[0.07] px-2 py-1 text-[9px] font-semibold uppercase tracking-wider text-slate-500">
                  Standby
                </span>
              </div>
            </div>
          </div>
        </div>

        <div className="border-t border-white/[0.07] p-4">
          <div className="rounded-xl border border-white/[0.06] bg-[#060a11]/80 p-3">
            <p className="text-[9px] font-semibold uppercase tracking-[0.2em] text-slate-600">
              Telemetry mode
            </p>
            <p className="mt-1.5 text-xs font-medium text-slate-300">
              {publicDemo ? "Public demo" : "Interface preview"}
            </p>
            <p className="mt-1 text-[10px] leading-4 text-slate-600">
              {publicDemo
                ? "Anonymous provider and AI actions use stricter limits."
                : "Security data connections are not configured."}
            </p>
          </div>
        </div>
      </aside>

      <div className="min-h-screen lg:pl-[17rem]">
        <header className="sticky top-0 z-30 border-b border-white/[0.07] bg-[#080d16]/90 backdrop-blur-xl">
          <div className="flex min-h-[72px] items-center justify-between gap-4 px-4 sm:px-6 xl:px-8">
            <div className="flex min-w-0 items-center gap-3">
              <button
                type="button"
                aria-controls="dashboard-sidebar"
                aria-expanded={mobileNavigationOpen}
                aria-label="Open navigation"
                className="grid h-10 w-10 shrink-0 place-items-center rounded-lg border border-white/[0.08] bg-white/[0.025] text-slate-400 hover:text-white lg:hidden"
                onClick={() => setMobileNavigationOpen(true)}
              >
                <MenuIcon className="h-5 w-5" />
              </button>
              <div className="min-w-0">
                <p className="truncate text-[10px] font-semibold uppercase tracking-[0.2em] text-slate-500">
                  Solana Sentinel · Security operations
                </p>
                <h1 className="mt-1 truncate text-base font-semibold tracking-tight text-white">
                  {activeItem.label}
                </h1>
              </div>
            </div>
            <div className="flex items-center gap-2">
              {publicDemo ? (
                <span className="hidden rounded-full border border-amber-400/15 bg-amber-400/[0.055] px-3 py-2 text-[9px] font-semibold uppercase tracking-[0.14em] text-amber-200 sm:inline-flex">
                  Public demo
                </span>
              ) : null}
              <Link
                href="/demo"
                className="hidden items-center gap-2 rounded-full border border-cyan-400/15 bg-cyan-400/[0.055] px-3 py-2 text-[9px] font-semibold uppercase tracking-[0.14em] text-cyan-200 transition hover:border-cyan-300/30 hover:bg-cyan-400/[0.09] sm:inline-flex"
              >
                <span className="h-1.5 w-1.5 rounded-full bg-cyan-300" />
                Demo Mode
              </Link>
              <BackendStatus />
              {authMode === "required" ? (
                <button
                  type="button"
                  onClick={() => void logout()}
                  className="rounded-full border border-white/[0.08] bg-white/[0.025] px-3 py-2 text-[9px] font-semibold uppercase tracking-[0.14em] text-slate-400 transition hover:border-white/[0.15] hover:text-white"
                >
                  Lock
                </button>
              ) : null}
            </div>
          </div>
        </header>

        <div id="workspace-content" className="relative isolate">
          <div
            aria-hidden="true"
            className="pointer-events-none absolute inset-0 -z-10 bg-[radial-gradient(circle_at_18%_-10%,rgba(34,211,238,.06),transparent_30%),radial-gradient(circle_at_92%_12%,rgba(16,185,129,.04),transparent_24%)]"
          />
          {children}
        </div>
      </div>
    </div>
  );
}
