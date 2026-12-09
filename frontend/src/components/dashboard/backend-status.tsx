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

export function BackendStatus() {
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
      dot: "bg-amber-400 shadow-[0_0_10px_rgba(251,191,36,.7)]",
      text: "text-amber-300",
      border: "border-amber-400/20 bg-amber-400/[0.06]",
    },
    connected: {
      dot: "bg-emerald-400 shadow-[0_0_10px_rgba(52,211,153,.75)]",
      text: "text-emerald-300",
      border: "border-emerald-400/20 bg-emerald-400/[0.06]",
    },
    disconnected: {
      dot: "bg-rose-400 shadow-[0_0_10px_rgba(251,113,133,.7)]",
      text: "text-rose-300",
      border: "border-rose-400/20 bg-rose-400/[0.06]",
    },
  }[connection.state];

  return (
    <div className="flex items-center gap-2">
      <div
        aria-live="polite"
        className={`flex min-w-0 items-center gap-2 rounded-full border px-3 py-2 ${statusStyles.border}`}
      >
        <span
          aria-hidden="true"
          className={`h-2 w-2 shrink-0 rounded-full ${statusStyles.dot}`}
        />
        <div className="min-w-0 leading-none">
          <p className="text-[9px] font-semibold uppercase tracking-[0.18em] text-slate-500">
            Backend
          </p>
          <p className={`mt-1 text-xs font-semibold ${statusStyles.text}`}>
            {STATUS_LABELS[connection.state]}
            {connection.version ? (
              <span className="ml-1.5 font-mono text-[10px] font-normal text-slate-500">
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
        className="grid h-9 w-9 shrink-0 place-items-center rounded-full border border-white/[0.08] bg-white/[0.025] text-slate-500 transition hover:border-cyan-400/30 hover:bg-cyan-400/[0.06] hover:text-cyan-300 disabled:pointer-events-none disabled:opacity-50"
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
