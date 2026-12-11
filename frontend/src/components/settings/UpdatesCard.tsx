"use client";

// v6.1.0 in-app updates: Settings card (current version, check now, automatic checks).
import React, { useCallback, useEffect, useState } from "react";
import { updateApi, type UpdateStatus } from "@/lib/api";

function when(ts: number): string {
  if (!ts) return "never";
  return new Date(ts * 1000).toLocaleString();
}

export function UpdatesCard() {
  const [status, setStatusRaw] = useState<UpdateStatus | null>(null);
  // v7.0.1: the card points to the banner, so make sure the banner has the same news.
  const setStatus = (st: UpdateStatus | null) => {
    setStatusRaw(st);
    if (st?.available && typeof window !== "undefined") window.dispatchEvent(new Event("ysy-update-refresh"));
  };
  const [checking, setChecking] = useState(false);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      setStatus(await updateApi.status());
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const checkNow = async () => {
    setChecking(true);
    setError("");
    try {
      setStatus(await updateApi.check());
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setChecking(false);
    }
  };

  const toggle = async (enabled: boolean) => {
    try {
      setStatus(await updateApi.setCheckEnabled(enabled));
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  };

  let line = "";
  if (status) {
    if (status.available) {
      line =
        status.install_mode === "in_app"
          ? `Version ${status.latest} is available. Use the banner at the top to update.`
          : `Version ${status.latest} is available. Use the banner at the top to download it.`;
    } else if (status.check_error) {
      line = "Couldn't reach the update server last time. Check your internet connection and try again.";
    } else if (status.latest) {
      line = "You're on the latest version.";
    }
  }

  return (
    <section className="rounded-[10px] border border-[#E3DFD6] bg-[#FFFFFF] p-5 space-y-3" data-testid="updates-card">
      <div className="flex items-start justify-between gap-4">
        <div>
          <h2 className="text-[15px] font-semibold text-[#1C1917]">Updates</h2>
          <p className="mt-0.5 text-[12.5px] text-[#6B655D]">
            {status?.platform === "windows" && status.install_mode === "in_app"
              ? "YSY downloads updates, checks them, and installs them when you click Restart & update."
              : "YSY tells you when a new version is out and links you to the download."}
          </p>
        </div>
        <button
          type="button"
          onClick={() => void checkNow()}
          disabled={checking}
          className="shrink-0 rounded-[8px] border border-[#E3DFD6] bg-[#FFFFFF] px-3 py-1.5 text-[12.5px] font-medium text-[#1C1917] hover:bg-[#EFECE5] disabled:opacity-50 cursor-pointer"
        >
          {checking ? "Checking…" : "Check now"}
        </button>
      </div>

      <div className="grid grid-cols-1 gap-2 text-[12.5px] sm:grid-cols-2">
        <div>
          <span className="text-[#6B655D]">Installed version: </span>
          <span className="font-medium tabular-nums text-[#1C1917]">v{status?.current ?? "…"}</span>
        </div>
        <div>
          <span className="text-[#6B655D]">Last checked: </span>
          <span className="text-[#1C1917]">{status ? when(status.last_checked_at) : "…"}</span>
        </div>
      </div>

      {line && <p className="text-[12.5px] text-[#3D3833]">{line}</p>}
      {error && <p className="text-[12px] text-[#B42318]">{error}</p>}

      <label className="flex items-center gap-2 text-[12.5px] text-[#1C1917] cursor-pointer">
        <input
          type="checkbox"
          checked={status?.check_enabled ?? true}
          onChange={(e) => void toggle(e.target.checked)}
          className="h-3.5 w-3.5 accent-[#E6A82E]"
        />
        Check for updates automatically (twice a day)
      </label>
    </section>
  );
}
