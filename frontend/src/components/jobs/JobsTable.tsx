"use client";

import React from "react";
import { isSafeHttpUrl, parseUtcDate } from "@/lib/format";
import type { JobOut } from "@/lib/types";
import { ScamBadge } from "@/components/jobs/ScamShield"; // v6 Scam shield
import { GhostBadge } from "@/components/jobs/GhostSignal"; // v7 Ghost-job signals
import { fitPillClass } from "@/components/ats/atsUi"; // v6 ats

interface JobsTableProps {
  jobs: JobOut[];
  loading: boolean;
  refreshing?: boolean;
  selectedJobId?: string | null;
  updatingStatusIds?: Set<string>;
  onSelectJob: (jobId: string, tab: "overview" | "pa_sir") => void;
  onStatusChange: (jobId: string, status: "new" | "saved" | "applied" | "dismissed") => void;
  // v6 ats: Fit column sorting
  sortBy?: string;
  onToggleFitSort?: () => void;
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

function scoreBadgeClass(score: number): string {
  if (score >= 75) return "bg-[#EAF6EE] text-[#1E7A44]";
  if (score >= 50) return "bg-[#FEF3DC] text-[#9A6300]";
  return "bg-[#F1EFEA] text-[#78716C]";
}

function workModeBadgeClass(mode: string): string {
  if (mode === "Remote") return "bg-[#EAF6EE] text-[#1E7A44]";
  if (mode === "Hybrid") return "bg-[#EAF2FB] text-[#1D4E89]";
  if (mode === "Onsite") return "bg-[#FEF3DC] text-[#9A6300]";
  return "bg-[#F1EFEA] text-[#78716C]";
}

export function JobsTable({
  jobs,
  loading,
  refreshing = false,
  selectedJobId,
  updatingStatusIds,
  onSelectJob,
  onStatusChange,
  sortBy,
  onToggleFitSort,
}: JobsTableProps) {
  // Show the skeleton (not "No matching jobs") while a refresh is still in flight
  if ((loading || refreshing) && jobs.length === 0) {
    return (
      <div className="rounded-[10px] border border-[#E3DFD6] bg-[#FFFFFF] p-6" data-tour="jobs-table">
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
      <div
        className="rounded-[10px] border border-dashed border-[#E3DFD6] bg-[#FFFFFF] px-6 py-14 text-center"
        data-tour="jobs-table"
      >
        <p className="text-[14px] font-semibold text-[#1C1917]">No matching jobs found</p>
        <p className="mt-1 text-[12.5px] text-[#6B655D]">
          Try loosening your filters or run a Morning Hunt from the Home Office.
        </p>
      </div>
    );
  }

  return (
    <div
      className="relative overflow-x-auto rounded-[10px] border border-[#E3DFD6] bg-[#FFFFFF]"
      data-tour="jobs-table"
    >
      {refreshing && (
        <div
          aria-live="polite"
          className="pointer-events-none absolute inset-x-0 top-0 z-10 h-[2px] bg-[#E6A82E]/80 animate-pulse"
        />
      )}
      <table
        className={`w-full min-w-[960px] border-collapse text-left transition-opacity duration-150 ${
          refreshing ? "opacity-75" : "opacity-100"
        }`}
      >
        <thead>
          <tr className="border-b border-[#ECE8E0] bg-[#FAF9F5] text-[11px] font-semibold uppercase tracking-[0.05em] text-[#9A9389]">
            <th className="px-4 py-2.5">Role</th>
            <th className="px-3 py-2.5">Company</th>
            <th className="px-3 py-2.5">Location &amp; Mode</th>
            <th className="px-3 py-2.5">Exp</th>
            <th className="px-3 py-2.5">Match</th>
            {/* v6 ats: quick Job Fit */}
            <th className="px-3 py-2.5" aria-sort={sortBy === "fit" ? "descending" : "none"}>
              {onToggleFitSort ? (
                <button
                  type="button"
                  onClick={onToggleFitSort}
                  title="Job Fit: your resume vs this JD (click to sort)"
                  className={`inline-flex items-center gap-1 uppercase tracking-[0.05em] hover:text-[#1C1917] ${
                    sortBy === "fit" ? "text-[#1C1917]" : ""
                  }`}
                >
                  Fit <span aria-hidden="true">{sortBy === "fit" ? "▼" : "↕"}</span>
                </button>
              ) : (
                "Fit"
              )}
            </th>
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
                    <ScamBadge risk={job.scam_risk} flags={job.scam_flags} />
                    <GhostBadge risk={job.ghost_risk} flags={job.ghost_flags} />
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
                      className={`rounded-full px-2 py-0.5 text-[11px] font-medium ${workModeBadgeClass(
                        job.work_mode
                      )}`}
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
                    className={`inline-block rounded-full px-2 py-0.5 font-mono text-[12px] font-semibold tabular-nums ${scoreBadgeClass(
                      job.match_score
                    )}`}
                    title={
                      job.score_source === "heuristic"
                        ? "Estimate from keyword overlap (Vidhayak Ji's AI scoring did not run for this job)"
                        : "Vidhayak Ji match score"
                    }
                  >
                    {job.match_score}%
                    {job.score_source === "heuristic" && (
                      <span className="ml-1 text-[10px] font-normal opacity-70">est.</span>
                    )}
                  </span>
                </td>

                {/* v6 ats: Job Fit pill */}
                <td className="whitespace-nowrap px-3 py-3">
                  {typeof job.fit_score === "number" ? (
                    <span
                      title="Job Fit: your resume vs this JD"
                      className={`inline-block rounded-full px-2 py-0.5 font-mono text-[12px] font-semibold tabular-nums ${fitPillClass(
                        job.fit_score
                      )}`}
                    >
                      {job.fit_score}
                    </span>
                  ) : (
                    <span className="text-[#9A9389]" title="Upload your resume to see Job Fit">
                      —
                    </span>
                  )}
                </td>

                {/* No. of Applicants */}
                <td className="whitespace-nowrap px-3 py-3 font-mono text-[12px] tabular-nums">
                  {job.applicants_display ? (
                    <span
                      className={`inline-block rounded-full px-2 py-0.5 text-[11.5px] font-semibold ${
                        typeof job.applicants_count === "number" && job.applicants_count <= 50
                          ? "bg-[#EAF6EE] text-[#1E7A44]"
                          : "bg-[#F1EFEA] text-[#6B655D]"
                      }`}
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
