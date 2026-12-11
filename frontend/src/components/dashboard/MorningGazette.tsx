"use client";

// v7 Daftar UI: the Morning Gazette. Home opens as a one-page paper: what happened while you slept.

import React from "react";
import Link from "next/link";
import { ArrowRight, FolderOpen } from "lucide-react";
import { AgentAvatar } from "@/components/agents/AgentAvatar";
import { Stamp } from "@/components/daftar/Stamp";
import { ShareCardButton } from "@/components/share/ShareCardButton";
import { gazetteDate, gazetteInputs, pickHeadline } from "@/lib/gazette";
import type { DashboardSummary, HuntRun } from "@/lib/types";
import { STAGE_LABEL } from "@/lib/types-v7";

function scoreTone(score: number, strong: number): string {
  if (score >= strong) return "border-[#C9E8D4] bg-[#EAF6EE] text-[#1E7A44]";
  if (score >= 50) return "border-[#EED9A4] bg-[#FDF6E3] text-[#9A6300]";
  return "border-[#E3DFD6] bg-[#F1EFEA] text-[#78716C]";
}

function SectionLabel({ children }: { children: React.ReactNode }) {
  return (
    <div className="mb-2 text-[10.5px] font-semibold uppercase tracking-[0.14em] text-[#9A9389]">{children}</div>
  );
}

export function MorningGazette({
  summary,
  activeHunt,
  onOpenJob,
  onRunHunt,
  huntTriggering,
}: {
  summary: DashboardSummary | null;
  activeHunt: HuntRun | null;
  onOpenJob: (jobId: string) => void;
  onRunHunt: () => void;
  huntTriggering: boolean;
}) {
  if (summary === null) {
    return (
      <section className="rounded-[10px] border border-[#E3DFD6] bg-[#FFFFFF] p-5" aria-label="Morning Gazette loading">
        <div className="h-6 w-48 rounded-[6px] bg-[#EFECE5]" />
        <div className="mt-4 h-8 w-3/4 rounded-[6px] bg-[#EFECE5]" />
        <div className="mt-5 grid gap-3 md:grid-cols-2">
          <div className="h-32 rounded-[8px] bg-[#EFECE5]" />
          <div className="h-32 rounded-[8px] bg-[#EFECE5]" />
        </div>
      </section>
    );
  }

  const inputs = gazetteInputs(summary, activeHunt);
  const head = pickHeadline(inputs);
  const { long: dateLong, issue } = gazetteDate();
  const strongScore = summary.strong_match_score ?? 78;
  const top = summary.top_today ?? [];
  const [lead, ...rest] = top;
  const g = summary.gazette;
  const files = g?.pending_files ?? [];
  const notice = g?.lokpal_notice ?? null;
  const untriaged = g?.untriaged_today ?? 0;

  return (
    <section
      className="rounded-[10px] border border-[#E3DFD6] bg-[#FFFFFF] px-5 pb-4 pt-4"
      aria-label="The YSY Gazette, today's summary"
    >
      {/* Masthead */}
      <div className="flex flex-wrap items-end justify-between gap-2">
        <div className="flex items-center gap-2.5">
          <span className="font-serif text-[22px] font-bold tracking-[0.02em] text-[#1C1917]">The YSY Gazette</span>
          <span className="hidden text-[11px] font-medium uppercase tracking-[0.12em] text-[#9A9389] sm:inline">
            Morning edition
          </span>
        </div>
        <div className="text-[11.5px] text-[#6B655D]">
          {dateLong} · <span className="font-mono">No. {issue}</span>
        </div>
      </div>
      <div className="ysy-gazette-rule mt-2" />

      {/* Headline */}
      <div className="mt-3 flex items-start gap-3">
        <AgentAvatar agentId="collector_sahab" status={inputs.huntRunning ? "working" : "sleeping"} size="md" />
        <div className="min-w-0 flex-1">
          <h2 className="font-serif text-[24px] font-bold leading-[1.15] tracking-[-0.01em] text-[#1C1917]">
            {head.headline}
          </h2>
          <p className="mt-1 text-[13px] text-[#6B655D]">{head.sub}</p>
        </div>
        {(head.mood === "waiting" || head.mood === "failed") && (
          <button
            type="button"
            onClick={onRunHunt}
            disabled={huntTriggering}
            className="shrink-0 rounded-[8px] bg-[#E6A82E] px-3 py-1.5 text-[12px] font-semibold text-[#1C1917] hover:bg-[#D4961F] disabled:opacity-60"
          >
            {huntTriggering ? "Starting…" : "Run today's hunt"}
          </button>
        )}
      </div>

      <div className="mt-3 border-t border-[#ECE8E0]" />

      <div className="grid grid-cols-1 gap-0 md:grid-cols-[minmax(0,1fr)_300px]">
        {/* Left: top story + also today */}
        <div className="py-3 md:pr-5">
          <SectionLabel>Top story</SectionLabel>
          {lead ? (
            <div className="relative">
              <button
                type="button"
                onClick={() => onOpenJob(lead.id)}
                className="block w-full text-left"
              >
                <div className="font-serif text-[18px] font-bold leading-snug text-[#1C1917] hover:underline">{lead.title}</div>
                <div className="mt-0.5 text-[12.5px] text-[#6B655D]">
                  {lead.company}
                  {lead.location ? ` · ${lead.location}` : ""}
                </div>
              </button>
              <div className="mt-2 flex flex-wrap items-center gap-2">
                <span className={`rounded-full border px-2 py-0.5 font-mono text-[11px] font-semibold ${scoreTone(lead.match_score, strongScore)}`}>
                  Match {lead.match_score}
                </span>
                {lead.fit_score != null && (
                  <span className="rounded-full border border-[#E3DFD6] bg-[#FAF9F5] px-2 py-0.5 font-mono text-[11px] font-semibold text-[#1C1917]">
                    Fit {lead.fit_score}
                  </span>
                )}
                {lead.match_score >= strongScore && <Stamp kind="priority" size="xs" />}
                <button
                  type="button"
                  onClick={() => onOpenJob(lead.id)}
                  className="ml-auto inline-flex items-center gap-1 rounded-[8px] border border-[#E3DFD6] bg-[#FFFFFF] px-2.5 py-1 text-[12px] font-medium text-[#1C1917] hover:bg-[#EFECE5]"
                >
                  <FolderOpen className="h-3.5 w-3.5" /> Open file
                </button>
              </div>
            </div>
          ) : (
            <p className="text-[12.5px] text-[#6B655D]">No new files today yet.</p>
          )}

          {rest.length > 0 && (
            <div className="mt-4">
              <SectionLabel>Also today</SectionLabel>
              <ul className="divide-y divide-[#ECE8E0]">
                {rest.map((j) => (
                  <li key={j.id}>
                    <button
                      type="button"
                      onClick={() => onOpenJob(j.id)}
                      className="flex w-full items-center gap-2 py-1.5 text-left hover:bg-[#FAF9F5]"
                    >
                      <span className="min-w-0 flex-1 truncate text-[13px] text-[#1C1917]">
                        {j.title} <span className="text-[#6B655D]">· {j.company}</span>
                      </span>
                      <span className="font-mono text-[12px] font-semibold text-[#1C1917]">{j.match_score}</span>
                    </button>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {untriaged > 0 && (
            <Link
              href="/triage"
              className="mt-3 inline-flex items-center gap-1.5 rounded-[8px] bg-[#1C1917] px-3 py-1.5 text-[12px] font-semibold text-[#FFFFFF] hover:opacity-90"
            >
              Review {untriaged === 1 ? "today's file" : `all ${untriaged} files`} in Triage
              <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          )}
        </div>

        {/* Right: files pending + Lokpal's notice */}
        <div className="border-t border-[#ECE8E0] py-3 md:border-l md:border-t-0 md:pl-5">
          <div className="flex items-center justify-between">
            <SectionLabel>Files pending</SectionLabel>
            <Link href="/applications" className="mb-2 text-[11.5px] font-medium text-[#9A6300] hover:underline">
              File Movement →
            </Link>
          </div>
          {files.length === 0 ? (
            <p className="text-[12px] text-[#6B655D]">
              No files moving yet. Mark a job <span className="font-medium text-[#1C1917]">Applied</span> and YSY will follow it up.
            </p>
          ) : (
            <ul className="space-y-1.5">
              {files.map((f) => (
                <li key={f.job_id}>
                  <button
                    type="button"
                    onClick={() => onOpenJob(f.job_id)}
                    className="flex w-full items-center gap-2 rounded-[6px] px-1 py-0.5 text-left hover:bg-[#FAF9F5]"
                  >
                    <span className="min-w-0 flex-1">
                      <span className="block truncate text-[12.5px] font-medium text-[#1C1917]">{f.company}</span>
                      <span className="block truncate text-[11.5px] text-[#6B655D]">
                        {STAGE_LABEL[f.stage]} · day {f.days_in_stage ?? 0}
                      </span>
                    </span>
                    {f.checkin_due && (
                      <span className="shrink-0 rounded-full border border-[#EED9A4] bg-[#FDF6E3] px-1.5 py-0.5 text-[10px] font-semibold text-[#9A6300]">
                        Check in
                      </span>
                    )}
                  </button>
                </li>
              ))}
            </ul>
          )}

          <div className="mt-4">
            <SectionLabel>Lokpal&apos;s notice</SectionLabel>
            <div className="flex gap-2.5">
              <AgentAvatar agentId="lokpal" size="sm" status={notice ? "attention" : "sleeping"} />
              {notice ? (
                <button type="button" onClick={() => onOpenJob(notice.job_id)} className="min-w-0 text-left">
                  <span className="block text-[12.5px] font-medium text-[#1C1917]">
                    {notice.kind === "scam" ? "Objection:" : "Note:"} {notice.reason || (notice.kind === "scam" ? "possible scam" : "possible ghost job")}
                  </span>
                  <span className="block truncate text-[11.5px] text-[#6B655D]">
                    {notice.title} · {notice.company}
                  </span>
                </button>
              ) : (
                <p className="text-[12px] text-[#6B655D]">
                  No objections today. Every new job was checked for scams and ghost postings.
                </p>
              )}
            </div>
          </div>
        </div>
      </div>

      <div className="mt-1 flex flex-wrap items-center justify-between gap-2 border-t border-[#ECE8E0] pt-3">
        <span className="text-[11px] text-[#9A9389]">
          Counts come from today&apos;s hunt on this computer. Nothing here was written by AI.
        </span>
        {inputs.huntRanToday && inputs.found > 0 && (
          <ShareCardButton
            compact
            label="Share today's gazette"
            filename={`ysy-gazette-${new Date().toISOString().slice(0, 10)}.png`}
            spec={{
              kind: "gazette",
              dateLabel: dateLong,
              found: inputs.found,
              strong: inputs.strong,
              scams: inputs.scams,
              sources: inputs.sources,
            }}
          />
        )}
      </div>
    </section>
  );
}
