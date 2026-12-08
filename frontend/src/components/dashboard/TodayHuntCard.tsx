"use client";

import React from "react";
import Link from "next/link";
import type { DashboardSummary } from "@/lib/types";

interface TodayHuntCardProps {
  summary: DashboardSummary | null;
  onOpenJob: (jobId: string) => void;
}

function scoreTone(score: number, strong: number): React.CSSProperties {
  if (score >= strong) return { backgroundColor: "#EAF6EE", color: "#1E7A44", borderColor: "#BFE3CB" };
  if (score >= 50) return { backgroundColor: "#FDF6E3", color: "#9A6300", borderColor: "#EED9A4" };
  return { backgroundColor: "#F1EFEA", color: "#78716C", borderColor: "#E3DFD6" };
}

function Stat({
  label,
  value,
  hint,
  href,
  accent,
  big = false,
}: {
  label: string;
  value: number;
  hint: string;
  href: string;
  accent?: string;
  big?: boolean;
}) {
  return (
    <Link
      href={href}
      className="group rounded-[8px] border border-[#ECE8E0] bg-[#FAF9F5] px-3 py-2.5 hover:border-[#E3DFD6] hover:bg-[#EFECE5]"
    >
      <div className="text-[11px] font-medium uppercase tracking-[0.06em] text-[#9A9389]">{label}</div>
      <div
        className={`mt-0.5 font-mono font-semibold leading-none tracking-[-0.02em] tabular-nums ${
          big ? "text-[30px]" : "text-[22px]"
        }`}
        style={{ color: accent ?? "#1C1917" }}
      >
        {value.toLocaleString("en-US")}
      </div>
      <div className="mt-1 text-[11.5px] text-[#6B655D] group-hover:text-[#1C1917]">{hint}</div>
    </Link>
  );
}

/** v6.1.0: Home Office leads with what the hunt found; token usage is secondary. */
export function TodayHuntCard({ summary, onOpenJob }: TodayHuntCardProps) {
  if (summary === null) {
    return (
      <section className="rounded-[10px] border border-[#E3DFD6] bg-[#FFFFFF] p-5" aria-label="Today's hunt loading">
        <div className="h-5 w-32 rounded-[6px] bg-[#EFECE5]" />
        <div className="mt-4 grid grid-cols-2 gap-3 md:grid-cols-4">
          {[0, 1, 2, 3].map((i) => (
            <div key={i} className="h-[76px] rounded-[8px] bg-[#EFECE5]" />
          ))}
        </div>
      </section>
    );
  }

  const c = summary.counts;
  const strong = summary.strong_match_score ?? 75;
  const top = summary.top_today ?? [];
  const hunt = summary.latest_hunt;
  const huntLine = hunt
    ? hunt.status === "running"
      ? "A hunt is running now…"
      : `Last hunt: ${hunt.jobs_found} found · ${hunt.jobs_new} new · ${hunt.duplicates_skipped} duplicates`
    : "No hunt yet. Run the Morning Hunt to find today's jobs.";

  return (
    <section className="rounded-[10px] border border-[#E3DFD6] bg-[#FFFFFF] p-5" aria-label="Today's hunt">
      <div className="flex flex-wrap items-baseline justify-between gap-2 border-b border-[#ECE8E0] pb-3">
        <div>
          <h2 className="text-[15px] font-semibold tracking-[-0.01em] text-[#1C1917]">Today&apos;s hunt</h2>
          <p className="text-[12px] text-[#6B655D]">{huntLine}</p>
        </div>
        <Link href="/jobs" className="text-[12px] text-[#6B655D] hover:text-[#1C1917]">
          All {c.jobs_total.toLocaleString("en-US")} jobs →
        </Link>
      </div>

      <div className="mt-4 grid grid-cols-2 gap-3 md:grid-cols-4">
        <Stat big label="New today" value={c.jobs_today} hint="Jobs found today" href="/jobs?window=today" accent="#1E7A44" />
        <Stat
          big
          label="Strong matches"
          value={c.strong_today ?? 0}
          hint={`${strong}%+ match, best first`}
          href="/jobs?window=today"
          accent="#9A6300"
        />
        <Stat label="Waiting for you" value={c.ask_me_pending} hint="Ask Me decisions" href="/inbox" />
        <Stat
          label="Saved · Applied"
          value={c.jobs_saved}
          hint={`${(c.jobs_applied ?? 0).toLocaleString("en-US")} applied`}
          href="/jobs?status=saved"
        />
      </div>

      <div className="mt-4">
        <div className="mb-1.5 text-[11px] font-medium uppercase tracking-[0.06em] text-[#9A9389]">
          Today&apos;s best matches
        </div>
        {top.length === 0 ? (
          <p className="rounded-[8px] border border-dashed border-[#E3DFD6] px-3 py-3 text-[12.5px] text-[#6B655D]">
            Nothing new today yet. The 8 AM hunt or a manual Morning Hunt fills this in.
          </p>
        ) : (
          <ul className="divide-y divide-[#ECE8E0] rounded-[8px] border border-[#ECE8E0]">
            {top.map((j) => (
              <li key={j.id}>
                <button
                  type="button"
                  onClick={() => onOpenJob(j.id)}
                  className="flex w-full items-center gap-3 px-3 py-2 text-left hover:bg-[#FAF9F5]"
                >
                  <span
                    className="shrink-0 rounded-full border px-2 py-0.5 font-mono text-[11px] font-semibold tabular-nums"
                    style={scoreTone(j.match_score, strong)}
                    title={j.fit_score !== null ? `Match ${j.match_score}% · ATS fit ${j.fit_score}%` : `Match ${j.match_score}%`}
                  >
                    {j.match_score}%
                  </span>
                  <span className="min-w-0 flex-1">
                    <span className="block truncate text-[13px] font-medium text-[#1C1917]">{j.title}</span>
                    <span className="block truncate text-[11.5px] text-[#6B655D]">
                      {j.company}
                      {j.location ? ` · ${j.location}` : ""}
                    </span>
                  </span>
                  <span className="shrink-0 text-[11.5px] text-[#9A9389]">Open →</span>
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
    </section>
  );
}
