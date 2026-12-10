"use client";

import {
  createContext,
  useContext,
  useEffect,
  useState,
  type FormEvent,
  type ReactNode,
} from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";

import { ShieldAlertIcon, SentinelMark } from "@/components/dashboard/icons";

type AuthMode = "local" | "required" | "public_demo";

type OperatorAuthContextValue = {
  authMode: AuthMode;
  logout: () => Promise<void>;
};

const OperatorAuthContext = createContext<OperatorAuthContextValue | null>(
  null,
);

export function useOperatorAuth() {
  const value = useContext(OperatorAuthContext);
  if (!value) {
    throw new Error("Operator authentication context is unavailable.");
  }
  return value;
}

export function OperatorGate({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const [authMode, setAuthMode] = useState<AuthMode | null>(null);
  const [checking, setChecking] = useState(true);
  const [accessKey, setAccessKey] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    async function checkSession() {
      try {
        const response = await fetch("/api/auth/session", {
          cache: "no-store",
          credentials: "same-origin",
        });
        if (!response.ok) {
          if (!cancelled) {
            setAuthMode(null);
            if (response.status !== 401) {
              setError("Session service is unavailable.");
            }
          }
          return;
        }
        const payload = (await response.json()) as {
          auth_mode?: unknown;
        };
        if (!cancelled) {
          setAuthMode(
            payload.auth_mode === "required"
              ? "required"
              : payload.auth_mode === "public_demo"
                ? "public_demo"
                : "local",
          );
        }
      } catch {
        if (!cancelled) setError("Unable to reach the session service.");
      } finally {
        if (!cancelled) setChecking(false);
      }
    }
    void checkSession();
    return () => {
      cancelled = true;
    };
  }, []);

  async function handleLogin(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!accessKey.trim()) {
      setError("Enter the operator access key.");
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      const response = await fetch("/api/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ access_key: accessKey }),
        cache: "no-store",
        credentials: "same-origin",
      });
      if (!response.ok) {
        const payload = (await response.json().catch(() => null)) as {
          error?: unknown;
        } | null;
        setError(
          typeof payload?.error === "string"
            ? payload.error
            : "Access denied.",
        );
        return;
      }
      setAccessKey("");
      window.location.reload();
    } catch {
      setError("Authentication service is unavailable.");
    } finally {
      setSubmitting(false);
    }
  }

  async function logout() {
    const response = await fetch("/api/auth/logout", {
      method: "POST",
      cache: "no-store",
      credentials: "same-origin",
    });
    if (!response.ok) {
      throw new Error("Session revocation failed.");
    }
    window.location.reload();
  }

  if (checking) {
    return (
      <main className="grid min-h-screen place-items-center bg-[#060a11] px-6 text-slate-300">
        <p className="text-xs font-semibold uppercase tracking-[0.2em] text-cyan-300">
          Verifying secure workspace
        </p>
      </main>
    );
  }

  if (authMode === null) {
    return (
      <main className="grid min-h-screen place-items-center bg-[#060a11] px-4 py-10">
        <section className="w-full max-w-md rounded-2xl border border-cyan-300/15 bg-[#080d16] p-6 shadow-2xl shadow-cyan-950/30 sm:p-8">
          <div className="flex items-center gap-3">
            <span className="grid h-11 w-11 place-items-center rounded-xl border border-cyan-300/20 bg-cyan-300/[0.06] text-cyan-300">
              <SentinelMark className="h-7 w-7" />
            </span>
            <div>
              <p className="text-[10px] font-semibold uppercase tracking-[0.22em] text-cyan-300">
                Solana Sentinel
              </p>
              <h1 className="mt-1 text-xl font-semibold text-white">
                Secure operator access
              </h1>
            </div>
          </div>
          <p className="mt-5 text-sm leading-6 text-slate-400">
            Enter the hackathon operator key. The browser receives a
            revocable session cookie; provider credentials remain server-side.
          </p>
          <form onSubmit={handleLogin} className="mt-6">
            <label
              htmlFor="operator-access-key"
              className="text-[10px] font-semibold uppercase tracking-[0.16em] text-slate-500"
            >
              Operator access key
            </label>
            <input
              id="operator-access-key"
              type="password"
              autoComplete="current-password"
              value={accessKey}
              onChange={(event) => setAccessKey(event.target.value)}
              className="mt-2 w-full rounded-lg border border-white/[0.1] bg-[#050912] px-3 py-2.5 font-mono text-sm text-slate-200 outline-none transition focus:border-cyan-300/50"
              disabled={submitting}
            />
            {error ? (
              <div className="mt-3 flex gap-2 rounded-lg border border-rose-400/15 bg-rose-400/[0.04] p-3 text-xs leading-5 text-rose-200">
                <ShieldAlertIcon className="mt-0.5 h-4 w-4 shrink-0" />
                <span>{error}</span>
              </div>
            ) : null}
            <button
              type="submit"
              disabled={submitting}
              className="mt-4 w-full rounded-lg bg-cyan-300 px-4 py-2.5 text-xs font-bold uppercase tracking-[0.12em] text-slate-950 transition hover:bg-cyan-200 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {submitting ? "Verifying..." : "Unlock workspace"}
            </button>
          </form>
        </section>
      </main>
    );
  }

  if (
    authMode === "public_demo" &&
    (pathname.startsWith("/settings") || pathname.startsWith("/watchlists"))
  ) {
    return (
      <main className="grid min-h-screen place-items-center bg-[#060a11] px-4 py-10">
        <section className="w-full max-w-lg rounded-2xl border border-amber-400/15 bg-[#080d16] p-6 text-center">
          <ShieldAlertIcon className="mx-auto h-7 w-7 text-amber-300" />
          <h1 className="mt-4 text-xl font-semibold text-white">
            Operator-only workspace
          </h1>
          <p className="mt-2 text-sm leading-6 text-slate-400">
            Public demo access excludes watchlist management and runtime
            configuration. Use an operator session for administrative work.
          </p>
          <Link
            href="/"
            className="mt-5 inline-flex rounded-lg bg-cyan-300 px-4 py-2.5 text-xs font-bold uppercase tracking-[0.12em] text-slate-950"
          >
            Return to overview
          </Link>
        </section>
      </main>
    );
  }

  return (
    <OperatorAuthContext.Provider value={{ authMode, logout }}>
      {children}
    </OperatorAuthContext.Provider>
  );
}
