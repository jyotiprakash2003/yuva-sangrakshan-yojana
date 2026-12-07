"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";

let cached: string | null = null;
let inflight: Promise<string> | null = null;

/** App version straight from the backend (`/api/health`), so the UI can never show a stale hard-coded number. */
export function useAppVersion(): string {
  const [version, setVersion] = useState<string>(cached ?? "");
  useEffect(() => {
    if (cached) return;
    let alive = true;
    inflight ??= api
      .health()
      .then((h) => (cached = h.version || ""))
      .catch(() => {
        inflight = null;
        return "";
      });
    void inflight.then((v) => {
      if (alive && v) setVersion(v);
    });
    return () => {
      alive = false;
    };
  }, []);
  return version;
}

/** "5.0.0" -> "v5.0" for compact badges. */
export function shortVersion(v: string): string {
  const parts = v.split(".");
  return parts.length >= 2 ? `v${parts[0]}.${parts[1]}` : v ? `v${v}` : "";
}
