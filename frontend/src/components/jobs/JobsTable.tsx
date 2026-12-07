"use client";

import React from "react";
import { isSafeHttpUrl, parseUtcDate } from "@/lib/format";
import type { JobOut } from "@/lib/types";

interface JobsTableProps {
  jobs: JobOut[];
  loading: boolean;
  selectedJobId?: string | null;
  updatingStatusIds?: Set<string>;
  onSelectJob: (jobId: string, tab: "overview" | "pa_sir") => void;
  onStatusChange: (jobId: string, status: "new" | "saved" | "applied" | "dismissed") => void;
}

function formatExp(min: number | null, max: number | null, seniority: string): string {
  if (min !== null && max !== null) return `${min}–${max}y`;
  if (min !== null) return `${min}+y`;
  if (max !== null) return `≤${max}y`;
  return seniority && seniority !== "Unknown" ? seniority : "—";
}

function formatDate(iso: string | null | undefined): string {
  if (!iso) return "—";
  const d = parseUtcDate(iso);
  if (!d) return iso.slice(0, 10);
  return d.toLocaleDateString([], { month: "short", day: "numeric" });
}

function scoreBadgeStyle(score: number): React.CSSProperties {
  if (score >= 75) return { backgroundColor: "#EAF6EE", color: "#1E7A44" };
  if (score >= 50) return { backgroundColor: "#FEF3DC", color: "#9A6300" };
  return { backgroundColor: "#F1EFEA", color: "#78716C" };
}

function workModeBadgeStyle(mode: string): React.CSSProperties {
  if (mode === "Remote") return { backgroundColor: "#EAF6EE", color: "#1E7A44" };
  if (mode === "Hybrid") return { backgroundColor: "#EAF2FB", color: "#1D4E89" };
  if (mode === "Onsite") return { backgroundColor: "#FEF3DC", color: "#9A6300" };
  return { backgroundColor: "#F1EFEA", color: "#78716C" };
}

export function JobsTable({
  jobs,
  loading,
  selectedJobId,
  updatingStatusIds,
  onSelectJob,
  onStatusChange,
}: JobsTableProps) {
  if (loading) {
    return (
      <div className="rounded-[10px] border border-[#E3DFD6] bg-[#FFFFFF] p-6">
        <div className="space-y-2.5">
          {Array.from({ length: 6 }).map((_, i) => (
            <div key={i} className="h-12 rounded-[8px] bg-[#EFECE5]" />
          ))}
        </div>
      </div>
    );
  }

  if (jobs.length === 0) {
    return (
      <div className="rounded-[10px] border border-dashed border-[#E3DFD6] bg-[#FFFFFF] px-6 py-14 text-center">
        <p className="text-[14px] font-semibold text-[#1C1917]">No matching jobs found</p>
        <p className="mt-1 text-[12.5px] text-[#6B655D]">
          Try loosening your filters or run a Morning Hunt from the Home Office.
        </p>
      </div>
    );
  }

  return (
    <div className="overflow-x-auto rounded-[10px] border border-[#E3DFD6] bg-[#FFFFFF]">
      <table className="w-full min-w-[960px] border-collapse text-left">
        <thead>
          <tr className="border-b border-[#ECE8E0] bg-[#FAF9F5] text-[11px] font-semibold uppercase tracking-[0.05em] text-[#9A9389]">
            <th className="px-4 py-2.5">Role</th>
            <th className="px-3 py-2.5">Company</th>
            <th className="px-3 py-2.5">Location &amp; Mode</th>
            <th className="px-3 py-2.5">Exp</th>
            <th className="px-3 py-2.5">Match</th>
            <th className="px-3 py-2.5">Applicants</th>
            <th className="px-3 py-2.5">Source</th>
            <th className="px-3 py-2.5">Posted</th>
            <th className="px-3 py-2.5">Status</th>
            <th className="px-4 py-2.5 text-right">Actions</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-[#ECE8E0] text-[13px]">
          {jobs.map((job) => {
            const isSelected = selectedJobId === job.id;
            const isStatusBusy = updatingStatusIds?.has(job.id) ?? false;
            const safeApply = isSafeHttpUrl(job.apply_url);

            return (
              <tr
                key={job.id}
                tabIndex={0}
                aria-selected={isSelected}
                onClick={() => onSelectJob(job.id, "overview")}
                onKeyDown={(e) => {
                  const target = e.target as HTMLElement;
                  if (
                    target.tagName === "SELECT" ||
                    target.tagName === "BUTTON" ||
                    target.tagName === "A"
                  ) {
                    return;
                  }
                  if (e.key === "Enter" || e.key === " ") {
                    e.preventDefault();
                    onSelectJob(job.id, "overview");
                  }
                }}
                className={`cursor-pointer transition-colors focus:outline-none focus-visible:bg-[#FDF6E3] ${
                  isSelected ? "bg-[#FDF6E3]" : "hover:bg-[#FAF9F5]"
                }`}
              >
                {/* Role Title + Normalized Role + Internship Badge */}
                <td className="max-w-[270px] px-4 py-3">
                  <div className="flex items-center gap-1.5">
                    <span className="truncate font-semibold text-[#1C1917]">{job.title}</span>
                    {job.opportunity_type === "internship" && (
                      <span className="shrink-0 rounded-full border border-[#EED9A4] bg-[#FDF6E3] px-1.5 py-0.5 text-[10px] font-semibold text-[#9A6300]">
                        Intern
                      </span>
                    )}
                  </div>
                  {job.normalized_role && job.normalized_role !== job.title && (
                    <div className="truncate text-[11.5px] text-[#6B655D]">
                      {job.normalized_role}
                    </div>
                  )}
                </td>

                {/* Company */}
                <td className="max-w-[150px] truncate px-3 py-3 font-medium text-[#1C1917]">
                  {job.company}
                </td>

                {/* Location + Work Mode badge */}
                <td className="px-3 py-3">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <span
                      className="rounded-full px-2 py-0.5 text-[11px] font-medium"
                      style={workModeBadgeStyle(job.work_mode)}
                    >
                      {job.work_mode}
                    </span>
                    {job.location && (
                      <span className="max-w-[140px] truncate text-[12px] text-[#6B655D]">
                        {job.location}
                      </span>
                    )}
                  </div>
                </td>

                {/* Experience tag */}
                <td className="whitespace-nowrap px-3 py-3 font-mono text-[12px] text-[#6B655D]">
                  {formatExp(job.experience_min, job.experience_max, job.seniority)}
                </td>

                {/* Vidhayak Ji Match Score badge */}
                <td className="whitespace-nowrap px-3 py-3">
                  <span
                    className="inline-block rounded-full px-2 py-0.5 font-mono text-[12px] font-semibold tabular-nums"
                    style={scoreBadgeStyle(job.match_score)}
                  >
                    {job.match_score}%
                  </span>
                </td>

                {/* No. of Applicants */}
                <td className="whitespace-nowrap px-3 py-3 font-mono text-[12px] tabular-nums">
                  {job.applicants_display ? (
                    <span
                      className="inline-block rounded-full px-2 py-0.5 text-[11.5px] font-semibold"
                      style={
                        typeof job.applicants_count === "number" && job.applicants_count <= 50
                          ? { backgroundColor: "#EAF6EE", color: "#1E7A44" }
                          : { backgroundColor: "#F1EFEA", color: "#6B655D" }
                      }
                      title="Disclosed applicant count from job source"
                    >
                      {job.applicants_display}
                    </span>
                  ) : (
                    <span className="text-[#9A9389]" title="Not disclosed by this job source">
                      —
                    </span>
                  )}
                </td>

                {/* Source badge */}
                <td className="whitespace-nowrap px-3 py-3">
                  <span className="rounded-[6px] border border-[#E3DFD6] bg-[#FAF9F5] px-2 py-0.5 font-mono text-[11px] text-[#6B655D]">
                    {job.source}
                  </span>
                </td>

                {/* Posted date */}
                <td className="whitespace-nowrap px-3 py-3 font-mono text-[12px] text-[#6B655D]">
                  {formatDate(job.posted_at || job.scraped_at)}
                </td>

                {/* Status selector */}
                <td
                  className="whitespace-nowrap px-3 py-3"
                  onClick={(e) => e.stopPropagation()}
                >
                  <select
                    aria-label={`Status for ${job.title}`}
                    value={job.status}
                    disabled={isStatusBusy}
                    onChange={(e) =>
                      onStatusChange(
                        job.id,
                        e.target.value as "new" | "saved" | "applied" | "dismissed"
                      )
                    }
                    className="rounded-[7px] border border-[#E3DFD6] bg-[#FFFFFF] px-2 py-1 text-[12px] font-medium text-[#1C1917] focus:border-[#E6A82E] focus:outline-none disabled:cursor-not-allowed disabled:opacity-50"
                  >
                    <option value="new">New</option>
                    <option value="saved">Saved</option>
                    <option value="applied">Applied</option>
                    <option value="dismissed">Dismissed</option>
                  </select>
                </td>

                {/* Apply link + Ask PA Sir */}
                <td
                  className="whitespace-nowrap px-4 py-3 text-right"
                  onClick={(e) => e.stopPropagation()}
                >
                  <div className="inline-flex items-center gap-1.5">
                    {safeApply ? (
                      <a
                        href={job.apply_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="rounded-[7px] border border-[#E3DFD6] bg-[#FFFFFF] px-2.5 py-1 text-[11.5px] font-medium text-[#1C1917] hover:bg-[#EFECE5]"
                      >
                        Apply ↗
                      </a>
                    ) : job.apply_url ? (
                      <span
                        title="Blocked unsafe URL"
                        className="cursor-not-allowed rounded-[7px] border border-[#E3DFD6] bg-[#F1EFEA] px-2.5 py-1 text-[11.5px] font-medium text-[#9A9389]"
                      >
                        Apply ↗
                      </span>
                    ) : null}
                    <button
                      type="button"
                      onClick={() => onSelectJob(job.id, "pa_sir")}
                      className="rounded-[7px] border border-[#C6DAF2] bg-[#EAF2FB] px-2.5 py-1 text-[11.5px] font-medium text-[#1D4E89] hover:bg-[#DCEAF9]"
                    >
                      {job.has_draft ? "PA Sir ✓" : "Ask PA Sir"}
                    </button>
                  </div>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
