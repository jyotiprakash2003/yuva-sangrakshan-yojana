"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { api } from "@/lib/api";
import type { AskMeItem, AskMeResponse } from "@/lib/types";

interface AskMePanelProps {
  onOpenJob: (jobId: string, tab?: "overview" | "pa_sir") => void;
  onResolved?: () => void;
  refreshSignal?: number;
  pendingCount?: number;
}

const WINDOW_TABS: {
  key: "today" | "24h" | "48h" | "7d" | "all";
  label: string;
  countKey: keyof AskMeResponse["counts"];
}[] = [
  { key: "today", label: "Today", countKey: "today" },
  { key: "24h", label: "24h", countKey: "h24" },
  { key: "48h", label: "48h", countKey: "h48" },
  { key: "7d", label: "7d", countKey: "d7" },
  { key: "all", label: "All", countKey: "all" },
];

export function AskMePanel({
  onOpenJob,
  onResolved,
  refreshSignal = 0,
  pendingCount = 0,
}: AskMePanelProps) {
  const [windowFilter, setWindowFilter] = useState<"today" | "24h" | "48h" | "7d" | "all">("all");
  const [data, setData] = useState<AskMeResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const reqIdRef = useRef(0);

  const loadItems = useCallback(async (win: string, showSpinner = false) => {
    const reqId = ++reqIdRef.current;
    if (showSpinner) setLoading(true);
    setError(null);
    try {
      const res = await api.getAskMe(win, "pending");
      if (reqId !== reqIdRef.current) return;
      setData(res);
    } catch (e) {
      if (reqId !== reqIdRef.current) return;
      setError(e instanceof Error ? e.message : "Could not load Ask Me items");
    } finally {
      if (reqId === reqIdRef.current) {
        setLoading(false);
      }
    }
  }, []);

  useEffect(() => {
    loadItems(windowFilter, data === null);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [windowFilter, refreshSignal, pendingCount, loadItems]);

  async function handleAction(item: AskMeItem, action: "approve" | "save" | "dismiss") {
    setBusyId(item.id);
    setError(null);
    try {
      await api.resolveAskMe(item.id, action);
      await loadItems(windowFilter, false);
      onResolved?.();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Action failed");
    } finally {
      setBusyId(null);
    }
  }

  const items = data?.items ?? [];
  const counts = data?.counts ?? { today: 0, h24: 0, h48: 0, d7: 0, all: 0 };

  return (
    <aside
      className="flex h-full flex-col rounded-[10px] border border-[#E3DFD6] bg-[#FFFFFF] p-5"
      aria-label="Ask me escalations"
    >
      {/* Header */}
      <div className="flex items-center justify-between border-b border-[#ECE8E0] pb-3">
        <div className="flex items-center gap-2">
          <h2 className="text-[15px] font-semibold tracking-[-0.01em] text-[#1C1917]">
            Ask me
          </h2>
          <span
            className="rounded-full px-2 py-0.5 font-mono text-[11px] font-semibold tabular-nums"
            style={
              counts.all > 0
                ? { backgroundColor: "#FEF3DC", color: "#9A6300" }
                : { backgroundColor: "#F1EFEA", color: "#78716C" }
            }
          >
            {counts.all}
          </span>
        </div>
        <Link
          href="/inbox"
          className="text-[12px] font-medium text-[#6B655D] hover:text-[#1C1917]"
        >
          Full inbox →
        </Link>
      </div>

      {/* Window filter tabs */}
      <div className="mt-3 flex flex-wrap gap-1 border-b border-[#ECE8E0] pb-3">
        {WINDOW_TABS.map((tab) => {
          const active = windowFilter === tab.key;
          const cnt = counts[tab.countKey] ?? 0;
          return (
            <button
              key={tab.key}
              type="button"
              onClick={() => setWindowFilter(tab.key)}
              className={`inline-flex items-center gap-1 rounded-[8px] px-2.5 py-1 text-[12px] font-medium transition-colors ${
                active
                  ? "bg-[#1C1917] text-[#FFFFFF]"
                  : "bg-[#FAF9F5] text-[#6B655D] hover:bg-[#EFECE5] hover:text-[#1C1917]"
              }`}
            >
              <span>{tab.label}</span>
              <span
                className={`font-mono text-[10.5px] tabular-nums ${
                  active ? "text-[#E6A82E]" : "text-[#9A9389]"
                }`}
              >
                {cnt}
              </span>
            </button>
          );
        })}
      </div>

      {error && (
        <div className="mt-3 rounded-[8px] border border-[#F3C6C6] bg-[#FDECEC] px-3 py-2 text-[12px] text-[#B42318]">
          {error}
        </div>
      )}

      {/* List or Empty State */}
      <div className="mt-3 flex-1 space-y-3 overflow-y-auto pr-0.5">
        {loading ? (
          <div className="space-y-2.5 py-2">
            <div className="h-24 rounded-[8px] bg-[#EFECE5]" />
            <div className="h-24 rounded-[8px] bg-[#EFECE5]" />
          </div>
        ) : items.length === 0 ? (
          <div className="flex h-full min-h-[240px] flex-col items-center justify-center rounded-[8px] border border-dashed border-[#E3DFD6] bg-[#FAF9F5] px-5 py-10 text-center">
            <div className="flex h-9 w-9 items-center justify-center rounded-full border border-[#E3DFD6] bg-[#FFFFFF] text-[#9A9389]">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round">
                <polyline points="20 6 9 17 4 12" />
              </svg>
            </div>
            <p className="mt-3 text-[13.5px] font-semibold text-[#1C1917]">
              Nothing is waiting on you.
            </p>
            <p className="mt-1 text-[12px] text-[#6B655D]">
              When Vidhayak Ji flags an edge-case role during a hunt, it will appear here for your call.
            </p>
          </div>
        ) : (
          items.map((item) => {
            const score = item.job?.match_score ?? 0;
            const disabled = busyId === item.id;
            return (
              <article
                key={item.id}
                className="rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] p-3.5"
              >
                <div className="flex items-start justify-between gap-2">
                  <div className="min-w-0">
                    <button
                      type="button"
                      onClick={() => onOpenJob(item.job_id, "overview")}
                      className="block max-w-full truncate text-left text-[13.5px] font-semibold text-[#1C1917] hover:underline"
                    >
                      {item.job?.title || item.title}
                    </button>
                    <p className="truncate text-[12px] text-[#6B655D]">
                      {item.job?.company || "Company"}
                      {item.job?.location ? ` · ${item.job.location}` : ""}
                    </p>
                  </div>
                  <span
                    className="shrink-0 rounded-full px-2 py-0.5 font-mono text-[11.5px] font-semibold tabular-nums"
                    style={
                      score >= 75
                        ? { backgroundColor: "#EAF6EE", color: "#1E7A44" }
                        : score >= 50
                        ? { backgroundColor: "#FEF3DC", color: "#9A6300" }
                        : { backgroundColor: "#F1EFEA", color: "#78716C" }
                    }
                  >
                    {score}%
                  </span>
                </div>

                <p className="mt-2 text-[12.5px] leading-snug text-[#1C1917]">
                  {item.question}
                </p>

                {item.recommendation && (
                  <p className="mt-1.5 rounded-[6px] border border-[#ECE8E0] bg-[#FFFFFF] px-2.5 py-1.5 text-[11.5px] text-[#6B655D]">
                    <span className="font-semibold text-[#9A6300]">Vidhayak Ji: </span>
                    {item.recommendation}
                  </p>
                )}

                <div className="mt-3 flex flex-wrap items-center gap-1.5">
                  <button
                    type="button"
                    disabled={disabled}
                    onClick={() => handleAction(item, "approve")} title="Save the job and have PA Sir prepare the application kit"
                    className="rounded-[7px] bg-[#E6A82E] px-2.5 py-1 text-[11.5px] font-semibold text-[#1C1917] hover:bg-[#D4961F] disabled:opacity-50"
                  >
                    Prepare application
                  </button>
                  <button
                    type="button"
                    disabled={disabled}
                    onClick={() => handleAction(item, "save")}
                    className="rounded-[7px] border border-[#E3DFD6] bg-[#FFFFFF] px-2.5 py-1 text-[11.5px] font-medium text-[#1C1917] hover:bg-[#EFECE5] disabled:opacity-50"
                  >
                    Save
                  </button>
                  <button
                    type="button"
                    disabled={disabled}
                    onClick={() => handleAction(item, "dismiss")}
                    className="rounded-[7px] border border-[#E3DFD6] bg-[#FFFFFF] px-2.5 py-1 text-[11.5px] font-medium text-[#6B655D] hover:bg-[#FDECEC] hover:text-[#B42318] disabled:opacity-50"
                  >
                    Dismiss
                  </button>
                  <button
                    type="button"
                    onClick={() => onOpenJob(item.job_id, "pa_sir")}
                    className="ml-auto rounded-[7px] border border-[#C6DAF2] bg-[#EAF2FB] px-2.5 py-1 text-[11.5px] font-medium text-[#1D4E89] hover:bg-[#DCEAF9]"
                  >
                    Ask PA Sir
                  </button>
                </div>
              </article>
            );
          })
        )}
      </div>
    </aside>
  );
}
