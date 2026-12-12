"use client";

import { useEffect, useState } from "react";

import type { BackendHealthResponse } from "@/lib/api/types";

import { RefreshIcon } from "./icons";

type ConnectionState = "checking" | "connected" | "disconnected";

interface ConnectionSnapshot {
  state: ConnectionState;
  version?: string;
}

const STATUS_LABELS: Record<ConnectionState, string> = {
  checking: "Checking",
  connected: "Connected",
  disconnected: "Disconnected",
};

export function BackendStatus({ compact = false }: { compact?: boolean }) {
  const [refreshToken, setRefreshToken] = useState(0);
  const [connection, setConnection] = useState<ConnectionSnapshot>({
    state: "checking",
  });

  useEffect(() => {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 8_000);
    let active = true;

    async function checkHealth() {
      setConnection({ state: "checking" });

      try {
        const response = await fetch("/api/backend/health", {
          cache: "no-store",
          headers: { Accept: "application/json" },
          signal: controller.signal,
        });

        if (!response.ok) {
          throw new Error("Backend health check failed.");
        }

        const payload = (await response.json()) as Partial<BackendHealthResponse>;

        if (payload.status !== "ok") {
          throw new Error("Backend health response was invalid.");
        }

        setConnection({
          state: "connected",
          version: payload.version,
        });
      } catch {
        if (active) {
          setConnection({ state: "disconnected" });
        }
      } finally {
        clearTimeout(timeout);
      }
    }

    void checkHealth();

    return () => {
      active = false;
      clearTimeout(timeout);
      controller.abort();
    };
  }, [refreshToken]);

  const statusStyles = {
    checking: {
      dot: "bg-[var(--sentinel-warning)]",
      text: "text-[var(--sentinel-warning)]",
      border: "border-[var(--sentinel-border)] bg-[var(--sentinel-surface)]",
    },
    connected: {
      dot: "bg-[var(--sentinel-success)]",
      text: "text-[var(--sentinel-success)]",
      border: "border-[var(--sentinel-border)] bg-[var(--sentinel-surface)]",
    },
    disconnected: {
      dot: "bg-[var(--sentinel-danger)]",
      text: "text-[var(--sentinel-danger)]",
      border: "border-[var(--sentinel-border)] bg-[var(--sentinel-surface)]",
    },
  }[connection.state];

  if (compact) {
    return (
      <button
        type="button"
        aria-label={`Backend ${STATUS_LABELS[connection.state].toLowerCase()}. Refresh status.`}
        title={`Backend ${STATUS_LABELS[connection.state]}`}
        className="grid h-9 w-9 place-items-center rounded-md border border-[var(--sentinel-border-subtle)] bg-[var(--sentinel-surface)]"
        disabled={connection.state === "checking"}
        onClick={() => setRefreshToken((value) => value + 1)}
      >
        <span
          aria-hidden="true"
          className={`h-2.5 w-2.5 rounded-full ${statusStyles.dot}`}
        />
      </button>
    );
  }

  return (
    <div className="flex items-center gap-2">
      <div
        aria-live="polite"
        className={`flex min-w-0 items-center gap-2 rounded-md border px-3 py-2 ${statusStyles.border}`}
      >
        <span
          aria-hidden="true"
          className={`h-2 w-2 shrink-0 rounded-full ${statusStyles.dot}`}
        />
        <div className="min-w-0 leading-none">
          <p className="text-[9px] font-semibold uppercase tracking-[0.16em] text-[var(--sentinel-text-muted)]">
            Backend
          </p>
          <p className={`mt-1 text-xs font-semibold ${statusStyles.text}`}>
            {STATUS_LABELS[connection.state]}
            {connection.version ? (
              <span className="ml-1.5 font-mono text-[10px] font-normal text-[var(--sentinel-text-muted)]">
                v{connection.version}
              </span>
            ) : null}
          </p>
        </div>
      </div>
      <button
        type="button"
        aria-label="Refresh backend connection status"
        title="Refresh backend status"
        className="grid h-9 w-9 shrink-0 place-items-center rounded-md border border-[var(--sentinel-border)] bg-[var(--sentinel-surface)] text-[var(--sentinel-text-muted)] transition hover:border-[var(--sentinel-border-strong)] hover:text-[var(--sentinel-text-secondary)] disabled:pointer-events-none disabled:opacity-50"
        disabled={connection.state === "checking"}
        onClick={() => setRefreshToken((value) => value + 1)}
      >
        <RefreshIcon
          className={`h-4 w-4 ${connection.state === "checking" ? "animate-spin" : ""}`}
        />
      </button>
    </div>
  );
}
