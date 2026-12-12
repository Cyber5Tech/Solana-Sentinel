"use client";

import { useState, useSyncExternalStore } from "react";

const STORAGE_KEY = "sentinel:last-mint";
const listeners = new Set<() => void>();

function subscribe(listener: () => void) {
  listeners.add(listener);
  window.addEventListener("storage", listener);
  return () => {
    listeners.delete(listener);
    window.removeEventListener("storage", listener);
  };
}

function getSnapshot() {
  const queryMint = new URLSearchParams(window.location.search)
    .get("mint")
    ?.trim();
  return queryMint || window.sessionStorage.getItem(STORAGE_KEY) || "";
}

function getServerSnapshot() {
  return "";
}

export function useSentinelMint() {
  const externalMint = useSyncExternalStore(
    subscribe,
    getSnapshot,
    getServerSnapshot,
  );
  const [draftMint, setDraftMint] = useState<string | null>(null);
  const mintAddress = draftMint ?? externalMint;

  function setMintAddress(value: string) {
    setDraftMint(value);
    window.sessionStorage.setItem(STORAGE_KEY, value.trim());
    for (const listener of listeners) listener();
  }

  return [mintAddress, setMintAddress] as const;
}
