"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import { api } from "@/lib/api";
import { isSafeHttpUrl, parseUtcDate } from "@/lib/format";
import { useOffice } from "@/lib/office-context";
import { AgentAvatar } from "@/components/agents/AgentAvatar";
import { JobDrawer } from "@/components/drawers/JobDrawer";
import { CheckinList } from "@/components/applications/CheckinList"; // v7 File Movement check-ins
import type { AskMeItem, AskMeResponse } from "@/lib/types";

const STATUS_TABS: { key: "pending" | "resolved" | "all"; label: string }[] = [
  { key: "pending", label: "Pending" },
  { key: "resolved", label: "Resolved" },
  { key: "all", label: "All" },
];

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

function statusBadgeStyle(status: string): React.CSSProperties {
  if (status === "pending") return { backgroundColor: "#FEF3DC", color: "#9A6300" };
  if (status === "approved" || status === "saved")
    return { backgroundColor: "#EAF6EE", color: "#1E7A44" };
  return { backgroundColor: "#F1EFEA", color: "#78716C" };
}

function formatTime(iso: string | null | undefined): string {
  if (!iso) return "";
  const d = parseUtcDate(iso);
  if (!d) return iso;
  return d.toLocaleString([], {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export default function InboxPage() {
  const { summary, refreshSummary } = useOffice();
  const [statusTab, setStatusTab] = useState<"pending" | "resolved" | "all">("pending");
  const [windowFilter, setWindowFilter] = useState<"today" | "24h" | "48h" | "7d" | "all">("all");
  const [data, setData] = useState<AskMeResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [drawerJobId, setDrawerJobId] = useState<string | null>(null);
  const [drawerTab, setDrawerTab] = useState<"overview" | "pa_sir">("pa_sir");

  const reqIdRef = useRef(0);
  const pendingCount = summary?.counts.ask_me_pending ?? 0;

  const load = useCallback(async () => {
    const reqId = ++reqIdRef.current;
    setLoading(true);
    setError(null);
    try {
      const res = await api.getAskMe(windowFilter, statusTab);
      if (reqId !== reqIdRef.current) return;
      setData(res);
    } catch (e) {
      if (reqId !== reqIdRef.current) return;
      setError(e instanceof Error ? e.message : "Failed to load Ask Me inbox");
    } finally {
      if (reqId === reqIdRef.current) {
        setLoading(false);
      }
    }
  }, [windowFilter, statusTab]);

  useEffect(() => {
    load();
  }, [load, pendingCount]);

  async function handleAction(item: AskMeItem, action: "approve" | "save" | "dismiss") {
    setBusyId(item.id);
    setError(null);
    try {
      await api.resolveAskMe(item.id, action);
      await load();
      refreshSummary();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to resolve item");
    } finally {
      setBusyId(null);
    }
  }

  const items = data?.items ?? [];
  const counts = data?.counts ?? { today: 0, h24: 0, h48: 0, d7: 0, all: 0 };

  return (
    <div className="mx-auto max-w-[1160px] space-y-5">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <AgentAvatar
            agentId="vidhayak_ji"
            status={pendingCount > 0 ? "attention" : "sleeping"}
            size="md"
          />
          <div>
            <h1 className="text-[20px] font-semibold tracking-[-0.02em] text-[#1C1917]">
              Inbox · Ask Me
            </h1>
            <p className="text-[12.5px] text-[#6B655D]">
              Borderline or high-signal roles escalated by Vidhayak Ji for your decision.
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={load}
          className="rounded-[8px] border border-[#E3DFD6] bg-[#FFFFFF] px-3 py-1.5 text-[12.5px] font-medium text-[#1C1917] hover:bg-[#EFECE5]"
        >
          Refresh
        </button>
      </div>

      {/* v7 File Movement: "did they reply?" check-ins live here too */}
      <CheckinList onOpenJob={setDrawerJobId} onChanged={refreshSummary} title="Check-ins from PA Sir" />

      {/* Controls bar */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-[10px] border border-[#E3DFD6] bg-[#FFFFFF] px-4 py-3">
        {/* Status tabs */}
        <div className="flex items-center gap-1">
          {STATUS_TABS.map((t) => {
            const active = statusTab === t.key;
            return (
              <button
                key={t.key}
                type="button"
                onClick={() => setStatusTab(t.key)}
                className={`rounded-[8px] px-3 py-1.5 text-[12.5px] font-medium ${
                  active
                    ? "bg-[#1C1917] text-[#FFFFFF]"
                    : "text-[#6B655D] hover:bg-[#EFECE5] hover:text-[#1C1917]"
                }`}
              >
                {t.label}
              </button>
            );
          })}
        </div>

        {/* Window filters */}
        <div className="flex flex-wrap items-center gap-1">
          {WINDOW_TABS.map((w) => {
            const active = windowFilter === w.key;
            const cnt = counts[w.countKey] ?? 0;
            return (
              <button
                key={w.key}
                type="button"
                onClick={() => setWindowFilter(w.key)}
                className={`inline-flex items-center gap-1 rounded-[8px] px-2.5 py-1 text-[12px] font-medium ${
                  active
                    ? "bg-[#FEF3DC] text-[#9A6300] border border-[#E6A82E]"
                    : "bg-[#FAF9F5] text-[#6B655D] border border-transparent hover:bg-[#EFECE5]"
                }`}
              >
                <span>{w.label}</span>
                <span className="font-mono text-[11px] tabular-nums">{cnt}</span>
              </button>
            );
          })}
        </div>
      </div>

      {error && (
        <div className="rounded-[10px] border border-[#F3C6C6] bg-[#FDECEC] px-4 py-2.5 text-[13px] text-[#B42318]">
          {error}
        </div>
      )}

      {/* List */}
      {loading ? (
        <div className="space-y-3">
          <div className="h-32 rounded-[10px] bg-[#EFECE5]" />
          <div className="h-32 rounded-[10px] bg-[#EFECE5]" />
        </div>
      ) : items.length === 0 ? (
        <div className="rounded-[10px] border border-dashed border-[#E3DFD6] bg-[#FFFFFF] px-6 py-16 text-center">
          <p className="text-[14px] font-semibold text-[#1C1917]">
            {statusTab === "pending"
              ? "Nothing is waiting on you."
              : "No escalations match this filter."}
          </p>
          <p className="mt-1 text-[12.5px] text-[#6B655D]">
            Vidhayak Ji will drop borderline or ambiguous roles here after each Morning Hunt.
          </p>
        </div>
      ) : (
        <div className="space-y-3">
          {items.map((item) => {
            const score = item.job?.match_score ?? 0;
            const disabled = busyId === item.id;
            const isPending = item.status === "pending";
            const safeApply = isSafeHttpUrl(item.job?.apply_url);

            return (
              <article
                key={item.id}
                className="rounded-[10px] border border-[#E3DFD6] bg-[#FFFFFF] p-5"
              >
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <button
                        type="button"
                        onClick={() => {
                          setDrawerTab("overview");
                          setDrawerJobId(item.job_id);
                        }}
                        className="text-left text-[15px] font-semibold text-[#1C1917] hover:underline"
                      >
                        {item.job?.title || item.title}
                      </button>
                      <span
                        className="rounded-full px-2 py-0.5 font-mono text-[11.5px] font-semibold tabular-nums"
                        style={
                          score >= 75
                            ? { backgroundColor: "#EAF6EE", color: "#1E7A44" }
                            : score >= 50
                            ? { backgroundColor: "#FEF3DC", color: "#9A6300" }
                            : { backgroundColor: "#F1EFEA", color: "#78716C" }
                        }
                      >
                        {score}% match
                      </span>
                      <span
                        className="rounded-full px-2 py-0.5 text-[11px] font-medium capitalize"
                        style={statusBadgeStyle(item.status)}
                      >
                        {item.status}
                      </span>
                    </div>
                    <p className="mt-0.5 text-[12.5px] text-[#6B655D]">
                      <span className="font-medium text-[#1C1917]">
                        {item.job?.company || "Unknown Company"}
                      </span>
                      {item.job?.location ? ` · ${item.job.location}` : ""}
                      {item.job?.work_mode ? ` · ${item.job.work_mode}` : ""}
                      {item.job?.source ? ` · ${item.job.source}` : ""}
                    </p>
                  </div>
                  <span className="font-mono text-[11px] text-[#9A9389]">
                    {formatTime(item.created_at)}
                  </span>
                </div>

                <p className="mt-3 text-[13.5px] leading-relaxed text-[#1C1917]">
                  {item.question}
                </p>

                {item.recommendation && (
                  <div className="mt-2.5 rounded-[8px] border border-[#ECE8E0] bg-[#FAF9F5] px-3.5 py-2 text-[12.5px] text-[#6B655D]">
                    <span className="font-semibold text-[#9A6300]">Vidhayak Ji recommends: </span>
                    {item.recommendation}
                  </div>
                )}

                <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-[#ECE8E0] pt-3">
                  <div className="flex flex-wrap items-center gap-2">
                    {isPending && (
                      <>
                        <button
                          type="button"
                          disabled={disabled}
                          onClick={() => handleAction(item, "approve")} title="Save the job and have PA Sir prepare the application kit"
                          className="rounded-[8px] bg-[#E6A82E] px-3 py-1.5 text-[12px] font-semibold text-[#1C1917] hover:bg-[#D4961F] disabled:opacity-50"
                        >
                          Prepare application
                        </button>
                        <button
                          type="button"
                          disabled={disabled}
                          onClick={() => handleAction(item, "save")}
                          className="rounded-[8px] border border-[#E3DFD6] bg-[#FFFFFF] px-3 py-1.5 text-[12px] font-medium text-[#1C1917] hover:bg-[#EFECE5] disabled:opacity-50"
                        >
                          Save
                        </button>
                        <button
                          type="button"
                          disabled={disabled}
                          onClick={() => handleAction(item, "dismiss")}
                          className="rounded-[8px] border border-[#E3DFD6] bg-[#FFFFFF] px-3 py-1.5 text-[12px] font-medium text-[#6B655D] hover:bg-[#FDECEC] hover:text-[#B42318] disabled:opacity-50"
                        >
                          Dismiss
                        </button>
                      </>
                    )}
                    {safeApply ? (
                      <a
                        href={item.job!.apply_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="rounded-[8px] border border-[#E3DFD6] bg-[#FFFFFF] px-3 py-1.5 text-[12px] font-medium text-[#1C1917] hover:bg-[#EFECE5]"
                      >
                        Apply ↗
                      </a>
                    ) : item.job?.apply_url ? (
                      <span
                        title="Blocked unsafe URL"
                        className="cursor-not-allowed rounded-[8px] border border-[#E3DFD6] bg-[#F1EFEA] px-3 py-1.5 text-[12px] font-medium text-[#9A9389]"
                      >
                        Apply ↗
                      </span>
                    ) : null}
                  </div>

                  <button
                    type="button"
                    onClick={() => {
                      setDrawerTab("pa_sir");
                      setDrawerJobId(item.job_id);
                    }}
                    className="rounded-[8px] border border-[#C6DAF2] bg-[#EAF2FB] px-3 py-1.5 text-[12px] font-medium text-[#1D4E89] hover:bg-[#DCEAF9]"
                  >
                    Open PA Sir Workspace
                  </button>
                </div>
              </article>
            );
          })}
        </div>
      )}

      <JobDrawer
        jobId={drawerJobId}
        initialTab={drawerTab}
        onClose={() => setDrawerJobId(null)}
        onStatusChanged={() => {
          load();
          refreshSummary();
        }}
      />
    </div>
  );
}
