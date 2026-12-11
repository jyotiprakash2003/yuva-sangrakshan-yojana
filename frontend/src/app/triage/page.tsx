"use client";

// v7 Daftar UI: Triage mode. One job file at a time, keyboard first, every decision lands as a stamp.

import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowLeft, ArrowRight, ChevronDown, ChevronUp, FolderOpen } from "lucide-react";
import { api } from "@/lib/api";
import { useOffice } from "@/lib/office-context";
import type { JobOut } from "@/lib/types";
import { Stamp, type StampKind } from "@/components/daftar/Stamp";
import { ScamBadge } from "@/components/jobs/ScamShield";
import { GhostBadge } from "@/components/jobs/GhostSignal";
import { AgentAvatar } from "@/components/agents/AgentAvatar";
import { JobDrawer } from "@/components/drawers/JobDrawer";

type Decision = "prepare" | "save" | "dismiss";
type JobStatus = "new" | "saved" | "applied" | "dismissed";

const DECISION: Record<Decision, { stamp: StampKind; status: JobStatus; label: string; key: string }> = {
  prepare: { stamp: "prepare", status: "saved", label: "Prepare application", key: "A" },
  save: { stamp: "saved", status: "saved", label: "Save", key: "S" },
  dismiss: { stamp: "filed", status: "dismissed", label: "Dismiss", key: "D" },
};

interface HistoryItem {
  index: number;
  jobId: string;
  decision: Decision;
  previous: JobStatus;
}

function reducedMotion(): boolean {
  return typeof window !== "undefined" && window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
}

function fileNo(i: number): string {
  const d = new Date();
  const p = (n: number, w = 2) => String(n).padStart(w, "0");
  return `YSY/${d.getFullYear()}/${p(d.getMonth() + 1)}${p(d.getDate())}/${p(i + 1, 3)}`;
}

function scoreTone(score: number): string {
  if (score >= 78) return "border-[#C9E8D4] bg-[#EAF6EE] text-[#1E7A44]";
  if (score >= 50) return "border-[#EED9A4] bg-[#FDF6E3] text-[#9A6300]";
  return "border-[#E3DFD6] bg-[#F1EFEA] text-[#78716C]";
}

export default function TriagePage() {
  const router = useRouter();
  const { refreshSummary } = useOffice();
  const [scope, setScope] = useState<"today" | "all">("today");
  const [jobs, setJobs] = useState<JobOut[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [index, setIndex] = useState(0);
  const [decided, setDecided] = useState<Record<string, Decision>>({});
  const [history, setHistory] = useState<HistoryItem[]>([]);
  const [stamping, setStamping] = useState<StampKind | null>(null);
  const [expanded, setExpanded] = useState(false);
  const [drawerJobId, setDrawerJobId] = useState<string | null>(null);
  const [announce, setAnnounce] = useState("");
  const busyRef = useRef(false);

  const load = useCallback(async (which: "today" | "all") => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.getJobs({
        window: which === "today" ? "today" : undefined,
        status: "new",
        scam: "hide_high",
        ghost: "hide_likely",
        limit: 100,
      });
      setJobs(res.items ?? []);
      setIndex(0);
      setDecided({});
      setHistory([]);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not load jobs");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load(scope);
  }, [load, scope]);

  const job = jobs[index] ?? null;
  const done = !loading && jobs.length > 0 && index >= jobs.length;
  const counts = useMemo(() => {
    const c = { prepare: 0, save: 0, dismiss: 0 };
    Object.values(decided).forEach((d) => (c[d] += 1));
    return c;
  }, [decided]);

  const decide = useCallback(
    async (decision: Decision) => {
      if (!job || busyRef.current) return;
      busyRef.current = true;
      const d = DECISION[decision];
      const previous = (job.status as JobStatus) || "new";
      setStamping(d.stamp);
      try {
        await api.updateJobStatus(job.id, d.status);
        if (decision === "prepare") {
          // PA Sir drafts the application kit in the background; the drawer shows it when ready.
          void api.askPaSirForJob(job.id).catch(() => undefined);
        }
        setDecided((prev) => ({ ...prev, [job.id]: decision }));
        setHistory((h) => [...h, { index, jobId: job.id, decision, previous }]);
        setAnnounce(`${d.label}: ${job.title}. Press Z to undo.`);
        await new Promise((r) => window.setTimeout(r, reducedMotion() ? 0 : 280));
        setExpanded(false);
        setIndex((i) => i + 1);
      } catch (e) {
        setError(e instanceof Error ? e.message : "Could not save that decision");
      } finally {
        setStamping(null);
        busyRef.current = false;
      }
    },
    [job, index]
  );

  const undo = useCallback(async () => {
    const last = history[history.length - 1];
    if (!last || busyRef.current) return;
    busyRef.current = true;
    try {
      await api.updateJobStatus(last.jobId, last.previous);
      setHistory((h) => h.slice(0, -1));
      setDecided((prev) => {
        const next = { ...prev };
        delete next[last.jobId];
        return next;
      });
      setIndex(last.index);
      setAnnounce("Undone.");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not undo");
    } finally {
      busyRef.current = false;
    }
  }, [history]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (drawerJobId) return;
      const t = e.target as HTMLElement | null;
      if (t && (t.tagName === "INPUT" || t.tagName === "TEXTAREA" || t.tagName === "SELECT" || t.isContentEditable)) return;
      if (e.ctrlKey || e.metaKey || e.altKey) return;
      const k = e.key.toLowerCase();
      if (k === "a") void decide("prepare");
      else if (k === "s") void decide("save");
      else if (k === "d") void decide("dismiss");
      else if (k === "z") void undo();
      else if (k === "arrowright" || k === "j") setIndex((i) => Math.min(i + 1, jobs.length));
      else if (k === "arrowleft" || k === "k") setIndex((i) => Math.max(i - 1, 0));
      else if (k === "enter" && job) setDrawerJobId(job.id);
      else if (k === "escape") router.push("/");
      else return;
      e.preventDefault();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [decide, undo, jobs.length, job, drawerJobId, router]);

  useEffect(() => {
    if (done) refreshSummary();
  }, [done, refreshSummary]);

  return (
    <div className="mx-auto max-w-[860px] space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-[20px] font-semibold tracking-[-0.02em] text-[#1C1917]">Triage</h1>
          <p className="text-[12.5px] text-[#6B655D]">
            One file at a time. Scams and likely ghost jobs are already set aside by Lokpal.
          </p>
        </div>
        <div className="flex items-center gap-2 text-[12px]">
          <div className="inline-flex rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] p-0.5" role="group" aria-label="Which jobs">
            {(["today", "all"] as const).map((s) => (
              <button
                key={s}
                type="button"
                onClick={() => setScope(s)}
                aria-pressed={scope === s}
                className={`rounded-[6px] px-2.5 py-1 font-medium ${
                  scope === s ? "bg-[#FFFFFF] text-[#1C1917]" : "text-[#6B655D] hover:text-[#1C1917]"
                }`}
              >
                {s === "today" ? "New today" : "All new"}
              </button>
            ))}
          </div>
          <Link
            href="/jobs"
            className="rounded-[8px] border border-[#E3DFD6] bg-[#FFFFFF] px-3 py-1.5 font-medium text-[#1C1917] hover:bg-[#EFECE5]"
          >
            Jobs Ledger
          </Link>
        </div>
      </div>

      {error && (
        <div className="rounded-[8px] border border-[#F3C6C6] bg-[#FDECEC] px-3.5 py-2 text-[12.5px] text-[#B42318]">{error}</div>
      )}

      {loading ? (
        <div className="h-[360px] rounded-[10px] bg-[#EFECE5]" />
      ) : jobs.length === 0 ? (
        <section className="flex flex-col items-center gap-3 rounded-[10px] border border-[#E3DFD6] bg-[#FFFFFF] px-6 py-12 text-center">
          <AgentAvatar agentId="vidhayak_ji" status="sleeping" size="lg" />
          <h2 className="font-serif text-[20px] font-bold text-[#1C1917]">The in-tray is empty</h2>
          <p className="max-w-[420px] text-[12.5px] text-[#6B655D]">
            {scope === "today"
              ? "No new files from today's hunt are waiting. Try all new jobs, or run a hunt from Home."
              : "Every job has a decision. Vidhayak Ji is having his tea."}
          </p>
          {scope === "today" && (
            <button
              type="button"
              onClick={() => setScope("all")}
              className="rounded-[8px] bg-[#E6A82E] px-3 py-1.5 text-[12px] font-semibold text-[#1C1917] hover:bg-[#D4961F]"
            >
              Show all new jobs
            </button>
          )}
        </section>
      ) : done ? (
        <section className="flex flex-col items-center gap-3 rounded-[10px] border border-[#E3DFD6] bg-[#FFFFFF] px-6 py-12 text-center">
          <Stamp kind="sanctioned" size="md" press />
          <h2 className="mt-2 font-serif text-[22px] font-bold text-[#1C1917]">
            {jobs.length} {jobs.length === 1 ? "file" : "files"} cleared
          </h2>
          <p className="text-[13px] text-[#6B655D]">
            {counts.prepare > 0 && (
              <>
                PA Sir is preparing {counts.prepare} {counts.prepare === 1 ? "application" : "applications"}.{" "}
              </>
            )}
            {counts.save} saved · {counts.dismiss} dismissed
          </p>
          <div className="mt-1 flex gap-2">
            <Link
              href="/jobs?status=saved"
              className="rounded-[8px] bg-[#E6A82E] px-3 py-1.5 text-[12px] font-semibold text-[#1C1917] hover:bg-[#D4961F]"
            >
              Open saved jobs
            </Link>
            <button
              type="button"
              onClick={() => void undo()}
              disabled={history.length === 0}
              className="rounded-[8px] border border-[#E3DFD6] bg-[#FFFFFF] px-3 py-1.5 text-[12px] font-medium text-[#1C1917] hover:bg-[#EFECE5] disabled:opacity-40"
            >
              Undo last (Z)
            </button>
          </div>
        </section>
      ) : job ? (
        <>
          <div className="flex items-center justify-between text-[12px] text-[#6B655D]">
            <span>
              File <span className="font-mono font-semibold text-[#1C1917]">{index + 1}</span> of {jobs.length}
            </span>
            <span className="font-mono">{fileNo(index)}</span>
          </div>
          <div className="h-1 overflow-hidden rounded-full bg-[#EFECE5]" aria-hidden="true">
            <div className="h-full bg-[#E6A82E]" style={{ width: `${(index / jobs.length) * 100}%` }} />
          </div>

          <article
            key={job.id}
            className="ysy-file-in relative rounded-[10px] border border-[#E3DFD6] bg-[#FFFFFF] p-5"
            aria-label={`Job file ${index + 1} of ${jobs.length}: ${job.title} at ${job.company}`}
          >
            {/* File tab */}
            <div className="absolute -top-3 left-5 rounded-t-[6px] border border-b-0 border-[#E3DFD6] bg-[#FAF9F5] px-2.5 py-0.5 font-mono text-[10.5px] text-[#6B655D]">
              {job.source}
            </div>
            {decided[job.id] && !stamping && (
              <div className="absolute right-5 top-4">
                <Stamp kind={DECISION[decided[job.id]].stamp} size="sm" />
              </div>
            )}
            {stamping && (
              <div className="pointer-events-none absolute inset-0 z-10 flex items-center justify-center">
                <div className="absolute inset-0 rounded-[10px] bg-[#FFFFFF]" style={{ opacity: 0.72 }} />
                <Stamp kind={stamping} size="lg" press className="relative" />
              </div>
            )}

            <div className="flex items-start justify-between gap-4">
              <div className="min-w-0">
                <h2 className="font-serif text-[22px] font-bold leading-snug text-[#1C1917]">{job.title}</h2>
                <div className="mt-1 text-[13px] text-[#6B655D]">
                  {job.company}
                  {job.location ? ` · ${job.location}` : ""}
                  {job.work_mode && job.work_mode !== "Unknown" ? ` · ${job.work_mode}` : ""}
                  {job.salary_display ? ` · ${job.salary_display}` : ""}
                </div>
              </div>
              <div className="flex shrink-0 flex-col items-end gap-1">
                <span className={`rounded-full border px-2.5 py-0.5 font-mono text-[13px] font-semibold ${scoreTone(job.match_score)}`}>
                  Match {job.match_score}
                </span>
                {job.fit_score != null && (
                  <span className="rounded-full border border-[#E3DFD6] bg-[#FAF9F5] px-2.5 py-0.5 font-mono text-[12px] font-semibold text-[#1C1917]">
                    Fit {job.fit_score}
                  </span>
                )}
              </div>
            </div>

            <div className="mt-2 flex flex-wrap items-center gap-1.5">
              <ScamBadge risk={job.scam_risk} flags={job.scam_flags} />
              <GhostBadge risk={job.ghost_risk} flags={job.ghost_flags} />
              {job.applicants_display && (
                <span className="rounded-full border border-[#E3DFD6] bg-[#FAF9F5] px-2 py-0.5 text-[11px] text-[#6B655D]">
                  {job.applicants_display}
                </span>
              )}
              {job.opportunity_type === "internship" && (
                <span className="rounded-full border border-[#C8DDF5] bg-[#EAF2FB] px-2 py-0.5 text-[11px] font-medium text-[#1D4E89]">
                  Internship
                </span>
              )}
            </div>

            {job.match_summary && (
              <div className="mt-3 flex gap-2.5 rounded-[8px] border border-[#ECE8E0] bg-[#FAF9F5] p-3">
                <AgentAvatar agentId="vidhayak_ji" size="xs" />
                <p className="text-[12.5px] text-[#1C1917]">{job.match_summary}</p>
              </div>
            )}

            {(job.core_skills?.length ?? 0) > 0 && (
              <div className="mt-3 flex flex-wrap gap-1">
                {job.core_skills.slice(0, 10).map((s) => (
                  <span key={s} className="rounded-[6px] bg-[#EFECE5] px-1.5 py-0.5 text-[11px] text-[#1C1917]">
                    {s}
                  </span>
                ))}
              </div>
            )}

            {job.description_clean && (
              <div className="mt-3">
                <p className={`whitespace-pre-line text-[12.5px] text-[#6B655D] ${expanded ? "" : "line-clamp-4"}`}>
                  {job.description_clean}
                </p>
                <button
                  type="button"
                  onClick={() => setExpanded((v) => !v)}
                  className="mt-1 inline-flex items-center gap-1 text-[11.5px] font-medium text-[#9A6300] hover:underline"
                >
                  {expanded ? <ChevronUp className="h-3 w-3" /> : <ChevronDown className="h-3 w-3" />}
                  {expanded ? "Show less" : "Read the full description"}
                </button>
              </div>
            )}
          </article>

          {/* Decisions */}
          <div className="grid grid-cols-3 gap-2">
            {(Object.keys(DECISION) as Decision[]).map((d) => (
              <button
                key={d}
                type="button"
                onClick={() => void decide(d)}
                disabled={!!stamping}
                className={`flex items-center justify-center gap-2 rounded-[8px] px-3 py-2.5 text-[13px] font-semibold disabled:opacity-60 ${
                  d === "prepare"
                    ? "bg-[#E6A82E] text-[#1C1917] hover:bg-[#D4961F]"
                    : "border border-[#E3DFD6] bg-[#FFFFFF] text-[#1C1917] hover:bg-[#EFECE5]"
                }`}
              >
                <kbd className="rounded-[4px] border border-current px-1 font-mono text-[10.5px] opacity-70">{DECISION[d].key}</kbd>
                {DECISION[d].label}
              </button>
            ))}
          </div>
          <div className="flex flex-wrap items-center justify-between gap-2 text-[11.5px] text-[#6B655D]">
            <div className="flex items-center gap-1">
              <button
                type="button"
                onClick={() => setIndex((i) => Math.max(0, i - 1))}
                disabled={index === 0}
                className="inline-flex items-center gap-1 rounded-[6px] px-2 py-1 hover:bg-[#EFECE5] disabled:opacity-40"
              >
                <ArrowLeft className="h-3.5 w-3.5" /> Back
              </button>
              <button
                type="button"
                onClick={() => setIndex((i) => Math.min(jobs.length, i + 1))}
                className="inline-flex items-center gap-1 rounded-[6px] px-2 py-1 hover:bg-[#EFECE5]"
              >
                Skip <ArrowRight className="h-3.5 w-3.5" />
              </button>
              <button
                type="button"
                onClick={() => setDrawerJobId(job.id)}
                className="inline-flex items-center gap-1 rounded-[6px] px-2 py-1 hover:bg-[#EFECE5]"
              >
                <FolderOpen className="h-3.5 w-3.5" /> Open full file
              </button>
            </div>
            <span>
              Keys: <kbd className="font-mono">A</kbd> prepare · <kbd className="font-mono">S</kbd> save ·{" "}
              <kbd className="font-mono">D</kbd> dismiss · <kbd className="font-mono">←/→</kbd> move ·{" "}
              <kbd className="font-mono">Z</kbd> undo · <kbd className="font-mono">Enter</kbd> open · <kbd className="font-mono">Esc</kbd> exit
            </span>
          </div>
        </>
      ) : null}

      <div className="sr-only" aria-live="polite">
        {announce}
      </div>

      <JobDrawer
        jobId={drawerJobId}
        initialTab="overview"
        onClose={() => setDrawerJobId(null)}
        onStatusChanged={(id, st) => {
          setJobs((prev) => prev.map((j) => (j.id === id ? { ...j, status: st } : j)));
        }}
      />
    </div>
  );
}
