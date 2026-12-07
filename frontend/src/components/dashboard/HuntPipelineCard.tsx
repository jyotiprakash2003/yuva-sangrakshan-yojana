"use client";

import React, { useState } from "react";
import Link from "next/link";
import { parseUtcDate } from "@/lib/format";
import type { HuntRun } from "@/lib/types";
import { useOffice } from "@/lib/office-context";

interface HuntPipelineCardProps {
  latestHunt: HuntRun | null;
  triggering?: boolean;
  onRunHunt: () => Promise<void>;
}

const PIPELINE_STEPS = [
  { key: "scraping", label: "Scraping", desc: "Collector Sahab fetching boards & ATS" },
  { key: "deduplicating", label: "Deduplicating", desc: "Merging duplicates & filtering exclusions" },
  { key: "classifying", label: "Vidhayak Ji Classification", desc: "Scoring fit & escalating edge roles" },
  { key: "ready", label: "Ready", desc: "Ledger & Ask Me inbox updated" },
] as const;

function getStepIndex(step: string | undefined, status: string | undefined): number {
  if (!step) return -1;
  const s = step.toLowerCase();
  if (status === "completed" || status === "partial" || s === "ready" || s === "completed" || s === "done") {
    return 3;
  }
  if (s.includes("classif") || s.includes("vidhayak") || s.includes("scor")) return 2;
  if (s.includes("dedup")) return 1;
  if (s.includes("scrap") || s.includes("fetch") || s.includes("init")) return 0;
  return 0;
}

function formatShortTime(iso: string | null | undefined): string {
  if (!iso) return "—";
  const d = parseUtcDate(iso);
  if (!d) return iso;
  return d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
}

export function HuntPipelineCard({
  latestHunt,
  triggering = false,
  onRunHunt,
}: HuntPipelineCardProps) {
  const [starting, setStarting] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const { stopMorningHunt, huntStopping } = useOffice();
  const isRunning = latestHunt?.status === "running";
  const wasStopped = latestHunt?.current_step === "stopped";
  const isBusy = isRunning || starting || triggering;
  const currentStepIdx = latestHunt
    ? getStepIndex(latestHunt.current_step, latestHunt.status)
    : -1;

  const extHunt = latestHunt as (HuntRun & { error_message?: string }) | null;
  const failedError =
    latestHunt?.status === "failed"
      ? extHunt?.error_message || latestHunt.error || ""
      : "";

  async function handleTrigger() {
    setErr(null);
    setStarting(true);
    try {
      await onRunHunt();
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Failed to start morning hunt");
    } finally {
      setStarting(false);
    }
  }

  return (
    <section
      className="flex flex-col justify-between rounded-[10px] border border-[#E3DFD6] bg-[#FFFFFF] p-5"
      aria-label="Tasks and Hunt Pipeline"
    >
      <div>
        <div className="flex items-center justify-between border-b border-[#ECE8E0] pb-3">
          <div>
            <h2 className="text-[15px] font-semibold tracking-[-0.01em] text-[#1C1917]">
              Tasks · Hunt Pipeline
            </h2>
          </div>
          {latestHunt ? (
            <span
              className="rounded-full px-2 py-0.5 font-mono text-[10.5px] font-medium uppercase"
              style={
                wasStopped
                  ? { backgroundColor: "#F1EFEA", color: "#6B655D" }
                  : latestHunt.status === "running"
                  ? { backgroundColor: "#EAF6EE", color: "#1E7A44" }
                  : latestHunt.status === "failed"
                  ? { backgroundColor: "#FDECEC", color: "#B42318" }
                  : latestHunt.status === "partial"
                  ? { backgroundColor: "#FEF3DC", color: "#9A6300" }
                  : { backgroundColor: "#F1EFEA", color: "#6B655D" }
              }
            >
              {wasStopped ? "stopped" : latestHunt.status}
            </span>
          ) : (
            <span className="font-mono text-[11px] text-[#9A9389]">No runs yet</span>
          )}
        </div>

        {/* Stepper */}
        <ol className="mt-3.5 space-y-2">
          {PIPELINE_STEPS.map((step, idx) => {
            const isCompleted =
              latestHunt &&
              (latestHunt.status === "completed" ||
                latestHunt.status === "partial" ||
                idx < currentStepIdx);
            const isCurrent = isRunning && idx === currentStepIdx;
            const isFailed = latestHunt?.status === "failed" && !wasStopped && idx === currentStepIdx;

            return (
              <li key={step.key} className="flex items-start gap-2.5">
                <span
                  className="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full border font-mono text-[10.5px] font-semibold"
                  style={
                    isFailed
                      ? { backgroundColor: "#FDECEC", borderColor: "#D92D20", color: "#B42318" }
                      : isCurrent
                      ? { backgroundColor: "#FEF3DC", borderColor: "#E6A82E", color: "#9A6300" }
                      : isCompleted
                      ? { backgroundColor: "#EAF6EE", borderColor: "#22A055", color: "#1E7A44" }
                      : { backgroundColor: "#FAF9F5", borderColor: "#E3DFD6", color: "#9A9389" }
                  }
                >
                  {isCompleted ? "✓" : isFailed ? "!" : idx + 1}
                </span>
                <div className="min-w-0 flex-1">
                  <div className="flex items-center justify-between gap-2">
                    <span
                      className={`text-[13px] ${
                        isCurrent || isCompleted
                          ? "font-semibold text-[#1C1917]"
                          : "font-medium text-[#6B655D]"
                      }`}
                    >
                      {step.label}
                    </span>
                    {isCurrent && (
                      <span className="font-mono text-[10.5px] text-[#9A6300]">running…</span>
                    )}
                  </div>
                  <p className="text-[11.5px] text-[#9A9389]">{step.desc}</p>
                </div>
              </li>
            );
          })}
        </ol>

        {/* Job counts */}
        <div className="mt-4 grid grid-cols-3 gap-2 rounded-[8px] border border-[#ECE8E0] bg-[#FAF9F5] p-2.5">
          <div>
            <div className="text-[10.5px] uppercase tracking-[0.05em] text-[#9A9389]">Found</div>
            <div className="font-mono text-[15px] font-semibold text-[#1C1917] tabular-nums">
              {latestHunt?.jobs_found ?? 0}
            </div>
          </div>
          <div>
            <div className="text-[10.5px] uppercase tracking-[0.05em] text-[#9A9389]">New</div>
            <div className="font-mono text-[15px] font-semibold text-[#1E7A44] tabular-nums">
              {latestHunt?.jobs_new ?? 0}
            </div>
          </div>
          <div>
            <div className="text-[10.5px] uppercase tracking-[0.05em] text-[#9A9389]">Dupes</div>
            <div className="font-mono text-[15px] font-semibold text-[#6B655D] tabular-nums">
              {latestHunt?.duplicates_skipped ?? 0}
            </div>
          </div>
        </div>

        {(err || failedError) && (
          <p className="mt-2 rounded-[6px] border border-[#F3C6C6] bg-[#FDECEC] px-2.5 py-1.5 text-[12px] text-[#B42318]">
            {err || failedError}
          </p>
        )}
      </div>

      {/* Footer actions */}
      <div className="mt-4 flex items-center justify-between gap-2 border-t border-[#ECE8E0] pt-3">
        <span className="font-mono text-[11px] text-[#9A9389]">
          {latestHunt
            ? `Last: ${formatShortTime(latestHunt.started_at || latestHunt.created_at)}`
            : "Ready to hunt"}
        </span>
        <div className="flex items-center gap-2">
          <Link
            href="/automations"
            className="rounded-[8px] border border-[#E3DFD6] bg-[#FFFFFF] px-2.5 py-1.5 text-[12px] font-medium text-[#6B655D] hover:bg-[#EFECE5] hover:text-[#1C1917]"
          >
            History
          </Link>
          {isRunning && (
            <button
              type="button"
              onClick={() => void stopMorningHunt()}
              disabled={huntStopping}
              title="Stop this hunt (jobs found so far are kept)"
              className="rounded-[8px] border border-[#F3C6C6] bg-[#FDECEC] px-3 py-1.5 text-[12.5px] font-semibold text-[#B42318] hover:bg-[#F9DADA] disabled:opacity-60"
            >
              {huntStopping ? "Stopping…" : "Stop Hunt"}
            </button>
          )}
          <button
            type="button"
            onClick={handleTrigger}
            disabled={isBusy}
            className="rounded-[8px] bg-[#E6A82E] px-3 py-1.5 text-[12.5px] font-semibold text-[#1C1917] hover:bg-[#D4961F] disabled:cursor-not-allowed disabled:opacity-50"
          >
            {isBusy ? "Hunt Running…" : "Run Morning Hunt"}
          </button>
        </div>
      </div>
    </section>
  );
}
