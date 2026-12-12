"use client";

import { useEffect, useRef, useState } from "react";

import { CopyIcon } from "@/components/dashboard/icons";

export function EvidenceAddress({
  address,
  label = "Copy address",
  compact = false,
}: {
  address: string | null;
  label?: string;
  compact?: boolean;
}) {
  const [copied, setCopied] = useState(false);
  const resetTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => {
    return () => {
      if (resetTimer.current) clearTimeout(resetTimer.current);
    };
  }, []);

  if (!address) {
    return (
      <span className="text-[10px] text-[var(--sentinel-text-muted)]">
        Unavailable
      </span>
    );
  }

  const value = address;

  async function copyAddress() {
    try {
      await navigator.clipboard.writeText(value);
      setCopied(true);
      if (resetTimer.current) clearTimeout(resetTimer.current);
      resetTimer.current = setTimeout(() => setCopied(false), 1400);
    } catch {
      setCopied(false);
    }
  }

  return (
    <span className="inline-flex min-w-0 max-w-full items-center gap-1.5">
      <span
        className="min-w-0 truncate font-mono text-[10px] text-[var(--sentinel-text-secondary)]"
        title={value}
      >
        {compact && value.length > 18
          ? `${value.slice(0, 8)}…${value.slice(-5)}`
          : value}
      </span>
      <button
        type="button"
        aria-label={`${label}: ${value}`}
        title={copied ? "Copied" : label}
        onClick={() => void copyAddress()}
        className="grid h-6 w-6 shrink-0 place-items-center rounded border border-transparent text-[var(--sentinel-text-muted)] transition hover:border-[var(--sentinel-border)] hover:bg-[var(--sentinel-surface-hover)] hover:text-[var(--sentinel-text-secondary)]"
      >
        <CopyIcon className="h-3 w-3" />
      </button>
      <span className="sr-only" aria-live="polite">
        {copied ? "Address copied" : ""}
      </span>
    </span>
  );
}
