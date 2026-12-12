"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";

import { useOperatorAuth } from "@/components/auth/operator-gate";

import { BackendStatus } from "./backend-status";
import {
  CloseIcon,
  IntelligenceIcon,
  InvestigationIcon,
  MenuIcon,
  OverviewIcon,
  SentinelMark,
  SettingsIcon,
  ShieldAlertIcon,
  TokenIcon,
  WatchlistIcon,
  WatchtowerIcon,
} from "./icons";

const navigationGroups = [
  {
    label: "Workspace",
    items: [
      { label: "Overview", href: "/", icon: OverviewIcon },
      { label: "Watchtower", href: "/watchtower", icon: WatchtowerIcon },
      { label: "Sentinel", href: "/sentinel", icon: InvestigationIcon },
    ],
  },
  {
    label: "Intelligence",
    items: [
      {
        label: "Onchain Scanner",
        href: "/onchain-scanner",
        icon: ActivityRailIcon,
      },
      { label: "Mint Inspector", href: "/mint-inspector", icon: TokenIcon },
      {
        label: "Holder Intelligence",
        href: "/holder-intelligence",
        icon: WatchlistIcon,
      },
      {
        label: "Threat Intelligence",
        href: "/threat-intelligence",
        icon: IntelligenceIcon,
      },
    ],
  },
  {
    label: "Operations",
    items: [
      { label: "Alerts", href: "/alerts", icon: ShieldAlertIcon },
      {
        label: "Investigations",
        href: "/investigations",
        icon: InvestigationIcon,
      },
      { label: "Watchlists", href: "/watchlists", icon: WatchlistIcon },
    ],
  },
  {
    label: "Configuration",
    items: [{ label: "Settings", href: "/settings", icon: SettingsIcon }],
  },
] as const;

function ActivityRailIcon(props: { className?: string }) {
  return <WatchtowerIcon {...props} />;
}

export function DashboardShell({ children }: { children: ReactNode }) {
  const { authMode, logout } = useOperatorAuth();
  const pathname = usePathname();
  const [navigationOpen, setNavigationOpen] = useState(false);
  const publicDemo = authMode === "public_demo";
  const moreActive = !["/", "/watchtower", "/alerts"].includes(pathname);
  const visibleGroups = navigationGroups
    .map((group) => ({
      ...group,
      items: publicDemo
        ? group.items.filter(
            (item) => item.href !== "/settings" && item.href !== "/watchlists",
          )
        : group.items,
    }))
    .filter((group) => group.items.length > 0);
  const demoActive = pathname === "/demo";

  useEffect(() => {
    if (!navigationOpen) return;

    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") setNavigationOpen(false);
    }

    document.addEventListener("keydown", handleKeyDown);
    return () => document.removeEventListener("keydown", handleKeyDown);
  }, [navigationOpen]);

  function renderNavigation() {
    return (
      <>
        {visibleGroups.map((group) => (
          <div key={group.label} className="sentinel-nav-group">
            <p className="sentinel-nav-label">{group.label}</p>
            <div className="space-y-0.5">
              {group.items.map((item) => {
                const Icon = item.icon;
                const active = item.href === pathname;

                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    aria-current={active ? "page" : undefined}
                    aria-label={item.label}
                    title={item.label}
                    className="sentinel-nav-item"
                    onClick={() => setNavigationOpen(false)}
                  >
                    <Icon className="h-[18px] w-[18px] shrink-0 text-current" />
                    <span className="sentinel-nav-item-label truncate">
                      {item.label}
                    </span>
                  </Link>
                );
              })}
            </div>
          </div>
        ))}

        <div className="sentinel-nav-group">
          <p className="sentinel-nav-label">Explore</p>
          <Link
            href="/demo"
            aria-current={demoActive ? "page" : undefined}
            aria-label="Public Demo"
            title="Public Demo"
            className="sentinel-nav-item"
            onClick={() => setNavigationOpen(false)}
          >
            <SentinelMark className="h-[18px] w-[18px] shrink-0" />
            <span className="sentinel-nav-item-label truncate">Public Demo</span>
          </Link>
        </div>
      </>
    );
  }

  return (
    <div className="sentinel-app-shell bg-[var(--sentinel-bg)]">
      <a
        href="#workspace-content"
        className="sr-only z-[100] rounded-md bg-[var(--sentinel-accent-strong)] px-4 py-2 font-semibold text-[var(--sentinel-bg)] focus:not-sr-only focus:fixed focus:left-4 focus:top-4"
      >
        Skip to workspace content
      </a>

      {navigationOpen ? (
        <button
          type="button"
          aria-label="Close navigation"
          className="sentinel-mobile-scrim"
          onClick={() => setNavigationOpen(false)}
        />
      ) : null}

      <aside
        id="dashboard-sidebar"
        data-open={navigationOpen}
        aria-label="Application navigation"
        className="sentinel-sidebar"
      >
        <div className="sentinel-sidebar-brand">
          <Link
            href="/"
            className="flex min-w-0 items-center gap-3"
            aria-label="Solana Sentinel overview"
            onClick={() => setNavigationOpen(false)}
          >
            <span className="grid h-8 w-8 shrink-0 place-items-center text-[var(--sentinel-text-secondary)]">
              <SentinelMark className="h-5 w-5" />
            </span>
            <span className="sentinel-sidebar-brand-copy min-w-0">
              <span className="block text-[10px] font-medium leading-[13px] text-[var(--sentinel-text-muted)]">
                SECURITY OPERATIONS
              </span>
              <span className="block text-xs font-medium leading-4 text-[var(--sentinel-text)]">
                SOLANA SENTINEL
              </span>
            </span>
          </Link>
          <button
            type="button"
            aria-label="Close navigation"
            className="ml-auto grid h-9 w-9 place-items-center rounded-md border border-[var(--sentinel-border-subtle)] text-[var(--sentinel-text-secondary)] min-[768px]:hidden"
            onClick={() => setNavigationOpen(false)}
          >
            <CloseIcon className="h-4 w-4" />
          </button>
        </div>

        <nav aria-label="Primary" className="sentinel-sidebar-nav">
          {renderNavigation()}
        </nav>

        <div className="sentinel-sidebar-footer">
          <div className="sentinel-sidebar-footer-full">
            <p className="text-[10px] font-medium leading-[13px] text-[var(--sentinel-text-muted)]">
              MAINNET BETA · READ-ONLY
            </p>
            <div className="mt-3">
              <BackendStatus />
            </div>
            <p className="mt-3 text-[10px] leading-4 text-[var(--sentinel-text-muted)]">
              {publicDemo ? "Public demo principal" : "Operator workspace"}
            </p>
            {authMode === "required" ? (
              <button
                type="button"
                onClick={() => void logout()}
                className="mt-3 w-full rounded-md border border-[var(--sentinel-border-default)] px-3 py-2 text-[11px] font-medium text-[var(--sentinel-text-secondary)] hover:bg-[var(--sentinel-surface)] hover:text-[var(--sentinel-text)]"
              >
                Lock workspace
              </button>
            ) : null}
          </div>
          <div className="sentinel-compact-status">
            <BackendStatus compact />
          </div>
        </div>
      </aside>

      <div className="sentinel-workspace">
        <header className="sentinel-mobile-bar">
          <Link href="/" className="flex items-center gap-2.5">
            <SentinelMark className="h-5 w-5 text-[var(--sentinel-text-secondary)]" />
            <span className="text-xs font-medium text-[var(--sentinel-text)]">
              SOLANA SENTINEL
            </span>
          </Link>
          <button
            type="button"
            aria-controls="dashboard-sidebar"
            aria-expanded={navigationOpen}
            aria-label="Open navigation"
            className="grid h-9 w-9 place-items-center rounded-md border border-transparent bg-[var(--sentinel-accent-strong)] text-[var(--sentinel-bg)]"
            onClick={() => setNavigationOpen(true)}
          >
            <MenuIcon className="h-4 w-4" />
          </button>
        </header>

        <main id="workspace-content" className="min-w-0">
          {children}
        </main>

        <nav aria-label="Mobile primary" className="sentinel-mobile-bottom">
          <Link
            href="/"
            aria-current={pathname === "/" ? "page" : undefined}
            className="sentinel-mobile-bottom-item"
          >
            <OverviewIcon className="h-[18px] w-[18px]" />
            Overview
          </Link>
          <Link
            href="/watchtower"
            aria-current={pathname === "/watchtower" ? "page" : undefined}
            className="sentinel-mobile-bottom-item"
          >
            <WatchtowerIcon className="h-[18px] w-[18px]" />
            Watchtower
          </Link>
          <Link
            href="/alerts"
            aria-current={pathname === "/alerts" ? "page" : undefined}
            className="sentinel-mobile-bottom-item"
          >
            <ShieldAlertIcon className="h-[18px] w-[18px]" />
            Alerts
          </Link>
          <button
            type="button"
            aria-controls="dashboard-sidebar"
            aria-expanded={navigationOpen}
            aria-current={moreActive ? "page" : undefined}
            className="sentinel-mobile-bottom-item"
            onClick={() => setNavigationOpen(true)}
          >
            <MenuIcon className="h-[18px] w-[18px]" />
            More
          </button>
        </nav>
      </div>
    </div>
  );
}
