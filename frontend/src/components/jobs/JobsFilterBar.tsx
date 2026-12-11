"use client";

import React from "react";

export interface JobFilters {
  q: string;
  work_mode: string;
  exp_bucket: string;
  min_score: number;
  source: string;
  window: string;
  status: string;
  triage_bucket: string;
  opportunity_type: string;
  low_competition: boolean;
  hide_scams?: boolean; // v6 Scam shield: hide high-risk postings
  hide_ghosts?: boolean; // v7 Ghost-job signals: hide likely ghost postings
  sort_by: "score" | "newest" | "applicants_asc" | "fit"; // v6 ats: "fit"
}

interface JobsFilterBarProps {
  filters: JobFilters;
  onChange: (next: JobFilters) => void;
  onReset: () => void;
  total: number;
}

const WORK_MODES = ["All", "Remote", "Hybrid", "Onsite", "Unknown"];
const EXP_BUCKETS = [
  { value: "all", label: "All Exp" },
  { value: "0-1", label: "0–1 yr" },
  { value: "1-3", label: "1–3 yrs" },
  { value: "3-5", label: "3–5 yrs" },
  { value: "5+", label: "5+ yrs" },
];
const SOURCES = [
  "All",
  "linkedin",
  "indeed",
  "naukri",
  "glassdoor",
  "google",
  "greenhouse",
  "lever",
  "ashby",
  "rss",
  "remotive",
  "arbeitnow",
];
const WINDOWS = [
  { value: "all", label: "All time" },
  { value: "today", label: "Today" },
  { value: "24h", label: "24h" },
  { value: "48h", label: "48h" },
  { value: "7d", label: "7d" },
];
const STATUSES = [
  { value: "all", label: "All status" },
  { value: "new", label: "New" },
  { value: "saved", label: "Saved" },
  { value: "applied", label: "Applied" },
  { value: "dismissed", label: "Dismissed" },
];
const TRIAGE_BUCKETS = [
  { value: "all", label: "All triage" },
  { value: "priority", label: "Priority" },
  { value: "ask_user", label: "Ask Me" },
  { value: "normal", label: "Normal" },
  { value: "low", label: "Low" },
];

export function JobsFilterBar({ filters, onChange, onReset, total }: JobsFilterBarProps) {
  function patch(partial: Partial<JobFilters>) {
    onChange({ ...filters, ...partial });
  }

  return (
    <section
      className="rounded-[10px] border border-[#E3DFD6] bg-[#FFFFFF] p-4"
      aria-label="Job filters"
      data-tour="jobs-filters"
    >
      <div className="grid grid-cols-1 gap-3 md:grid-cols-2 lg:grid-cols-4 xl:grid-cols-7">
        {/* Search */}
        <div className="xl:col-span-2">
          <label className="mb-1 block text-[11px] font-medium uppercase tracking-[0.05em] text-[#9A9389]">
            Search
          </label>
          <input
            type="text"
            value={filters.q}
            onChange={(e) => patch({ q: e.target.value })}
            placeholder="Title, company, skill, summary…"
            className="w-full rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] px-3 py-1.5 text-[13px] text-[#1C1917] placeholder:text-[#9A9389] focus:border-[#E6A82E] focus:bg-[#FFFFFF] focus:outline-none"
          />
        </div>

        {/* Work Mode */}
        <div>
          <label className="mb-1 block text-[11px] font-medium uppercase tracking-[0.05em] text-[#9A9389]">
            Work Mode
          </label>
          <select
            value={filters.work_mode}
            onChange={(e) => patch({ work_mode: e.target.value })}
            className="w-full rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] px-2.5 py-1.5 text-[13px] text-[#1C1917] focus:border-[#E6A82E] focus:bg-[#FFFFFF] focus:outline-none"
          >
            {WORK_MODES.map((m) => (
              <option key={m} value={m}>
                {m}
              </option>
            ))}
          </select>
        </div>

        {/* Experience */}
        <div>
          <label className="mb-1 block text-[11px] font-medium uppercase tracking-[0.05em] text-[#9A9389]">
            Experience
          </label>
          <select
            value={filters.exp_bucket}
            onChange={(e) => patch({ exp_bucket: e.target.value })}
            className="w-full rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] px-2.5 py-1.5 text-[13px] text-[#1C1917] focus:border-[#E6A82E] focus:bg-[#FFFFFF] focus:outline-none"
          >
            {EXP_BUCKETS.map((b) => (
              <option key={b.value} value={b.value}>
                {b.label}
              </option>
            ))}
          </select>
        </div>

        {/* Source */}
        <div>
          <label className="mb-1 block text-[11px] font-medium uppercase tracking-[0.05em] text-[#9A9389]">
            Source
          </label>
          <select
            value={filters.source}
            onChange={(e) => patch({ source: e.target.value })}
            className="w-full rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] px-2.5 py-1.5 text-[13px] text-[#1C1917] focus:border-[#E6A82E] focus:bg-[#FFFFFF] focus:outline-none"
          >
            {SOURCES.map((s) => (
              <option key={s} value={s}>
                {s === "All" ? "All sources" : s}
              </option>
            ))}
          </select>
        </div>

        {/* Status */}
        <div>
          <label className="mb-1 block text-[11px] font-medium uppercase tracking-[0.05em] text-[#9A9389]">
            Status
          </label>
          <select
            value={filters.status}
            onChange={(e) => patch({ status: e.target.value })}
            className="w-full rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] px-2.5 py-1.5 text-[13px] text-[#1C1917] focus:border-[#E6A82E] focus:bg-[#FFFFFF] focus:outline-none"
          >
            {STATUSES.map((s) => (
              <option key={s.value} value={s.value}>
                {s.label}
              </option>
            ))}
          </select>
        </div>

        {/* Triage Bucket */}
        <div>
          <label className="mb-1 block text-[11px] font-medium uppercase tracking-[0.05em] text-[#9A9389]">
            Triage
          </label>
          <select
            value={filters.triage_bucket}
            onChange={(e) => patch({ triage_bucket: e.target.value })}
            className="w-full rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] px-2.5 py-1.5 text-[13px] text-[#1C1917] focus:border-[#E6A82E] focus:bg-[#FFFFFF] focus:outline-none"
          >
            {TRIAGE_BUCKETS.map((tb) => (
              <option key={tb.value} value={tb.value}>
                {tb.label}
              </option>
            ))}
          </select>
        </div>
      </div>

      {/* Second row: Type pills + Posted Window pills + Low competition + Sort + Min Score */}
      <div className="mt-3 flex flex-wrap items-center justify-between gap-3 border-t border-[#ECE8E0] pt-3">
        <div className="flex flex-wrap items-center gap-3">
          {/* Opportunity Type Pills */}
          <div className="flex flex-wrap items-center gap-1">
            {(
              [
                { value: "all", label: "All Types" },
                { value: "job", label: "Jobs" },
                { value: "internship", label: "Internships" },
              ] as const
            ).map((opt) => {
              const active = filters.opportunity_type === opt.value;
              return (
                <button
                  key={opt.value}
                  type="button"
                  onClick={() => patch({ opportunity_type: opt.value })}
                  className={`rounded-[7px] px-2.5 py-1 text-[12px] font-medium cursor-pointer ${
                    active
                      ? "bg-[#E6A82E] font-semibold text-[#1C1917]"
                      : "bg-[#FAF9F5] text-[#6B655D] hover:bg-[#EFECE5] hover:text-[#1C1917]"
                  }`}
                >
                  {opt.label}
                </button>
              );
            })}
          </div>

          <div className="h-4 w-px bg-[#ECE8E0]" />

          <div className="flex flex-wrap items-center gap-1.5">
            <span className="mr-1 text-[11px] font-medium uppercase tracking-[0.05em] text-[#9A9389]">
              Posted
            </span>
            {WINDOWS.map((w) => {
              const active = filters.window === w.value;
              return (
                <button
                  key={w.value}
                  type="button"
                  onClick={() => patch({ window: w.value })}
                  className={`rounded-[7px] px-2.5 py-1 text-[12px] font-medium cursor-pointer ${
                    active
                      ? "bg-[#1C1917] text-[#FFFFFF]"
                      : "bg-[#FAF9F5] text-[#6B655D] hover:bg-[#EFECE5] hover:text-[#1C1917]"
                  }`}
                >
                  {w.label}
                </button>
              );
            })}
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <button
            type="button"
            onClick={() => patch({ low_competition: !filters.low_competition })}
            className={`rounded-[7px] border px-2.5 py-1 text-[12px] font-medium cursor-pointer ${
              filters.low_competition
                ? "border-[#C5E8D1] bg-[#EAF6EE] text-[#1E7A44]"
                : "border-[#E3DFD6] bg-[#FAF9F5] text-[#6B655D] hover:bg-[#EFECE5]"
            }`}
            title="Show roles with fewer than 50 disclosed applicants"
          >
            Low competition (&lt; 50)
          </button>

          {/* v6 Scam shield */}
          <button
            type="button"
            onClick={() => patch({ hide_scams: !filters.hide_scams })}
            className={`rounded-[7px] border px-2.5 py-1 text-[12px] font-medium cursor-pointer ${
              filters.hide_scams
                ? "border-[#F6C8C5] bg-[#FDECEC] text-[#B42318]"
                : "border-[#E3DFD6] bg-[#FAF9F5] text-[#6B655D] hover:bg-[#EFECE5]"
            }`}
            title="Hide postings the Scam shield marks as high risk (pay-to-join, task schemes, Telegram-only…)"
          >
            Hide likely scams
          </button>

          {/* v7 Ghost-job signals */}
          <button
            type="button"
            onClick={() => patch({ hide_ghosts: !filters.hide_ghosts })}
            className={`rounded-[7px] border px-2.5 py-1 text-[12px] font-medium cursor-pointer ${
              filters.hide_ghosts
                ? "border-[#EED9A4] bg-[#FDF6E3] text-[#9A6300]"
                : "border-[#E3DFD6] bg-[#FAF9F5] text-[#6B655D] hover:bg-[#EFECE5]"
            }`}
            title="Hide postings Lokpal marks as likely ghost jobs (reposted again and again, or stale)"
          >
            Hide likely ghost jobs
          </button>

          <select
            aria-label="Sort roles"
            value={filters.sort_by}
            onChange={(e) =>
              patch({
                sort_by: e.target.value as JobFilters["sort_by"],
              })
            }
            className="rounded-[7px] border border-[#E3DFD6] bg-[#FAF9F5] px-2.5 py-1 text-[12px] text-[#1C1917] focus:border-[#E6A82E] focus:outline-none"
          >
            <option value="score">Sort: Best Match</option>
            <option value="fit">Sort: Best Job Fit</option>
            <option value="newest">Sort: Newest</option>
            <option value="applicants_asc">Sort: Fewest Applicants</option>
          </select>

          <label className="flex items-center gap-2 text-[12px] text-[#6B655D]">
            <span>Min Score</span>
            <input
              type="range"
              min={0}
              max={100}
              step={5}
              value={filters.min_score}
              onChange={(e) => patch({ min_score: Number(e.target.value) })}
              className="w-24 accent-[#E6A82E]"
            />
            <span className="w-8 font-mono text-[12px] font-semibold text-[#1C1917] tabular-nums">
              {filters.min_score}%
            </span>
          </label>

          <div className="h-4 w-px bg-[#ECE8E0]" />

          <span className="font-mono text-[12px] text-[#6B655D] tabular-nums">
            {total} {total === 1 ? "role" : "roles"}
          </span>

          <button
            type="button"
            onClick={onReset}
            className="rounded-[7px] border border-[#E3DFD6] bg-[#FFFFFF] px-2.5 py-1 text-[12px] font-medium text-[#6B655D] hover:bg-[#EFECE5] hover:text-[#1C1917] cursor-pointer"
          >
            Reset
          </button>
        </div>
      </div>
    </section>
  );
}
