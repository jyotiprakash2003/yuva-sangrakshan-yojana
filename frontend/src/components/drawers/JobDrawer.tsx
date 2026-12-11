"use client";

import React, { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";
import { isSafeHttpUrl } from "@/lib/format";
import { AgentAvatar } from "@/components/agents/AgentAvatar";
import type { JobDetail, JobDraft, TailoredResume } from "@/lib/types";
import { ScamWarningPanel } from "@/components/jobs/ScamShield"; // v6 Scam shield
import { GhostNotice } from "@/components/jobs/GhostSignal"; // v7 Ghost-job signals
import { ApplicationPanel } from "@/components/applications/ApplicationPanel"; // v7 File Movement
import { ShareCardButton } from "@/components/share/ShareCardButton"; // v7 Share cards
import { useOffice } from "@/lib/office-context";
import { JobFitPanel } from "@/components/ats/JobFitPanel"; // v6 ats

export type DrawerTab = "overview" | "pa_sir" | "tailored_resume";

interface JobDrawerProps {
  jobId: string | null;
  initialTab?: DrawerTab;
  onClose: () => void;
  onStatusChanged?: (jobId: string, status: "new" | "saved" | "applied" | "dismissed") => void;
  onDraftGenerated?: (jobId: string) => void;
  onResumeTailored?: (jobId: string) => void;
  onFitScore?: (jobId: string, score: number) => void; // v6 ats
}

function CopyButton({ text, label = "Copy" }: { text: string; label?: string }) {
  const [copied, setCopied] = useState(false);

  async function handleCopy() {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      const ta = document.createElement("textarea");
      ta.value = text;
      document.body.appendChild(ta);
      ta.select();
      document.execCommand("copy");
      document.body.removeChild(ta);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    }
  }

  return (
    <button
      type="button"
      onClick={handleCopy}
      className="inline-flex items-center gap-1 rounded-[7px] border border-[#E3DFD6] bg-[#FFFFFF] px-2.5 py-1 text-[11.5px] font-medium text-[#1C1917] hover:bg-[#EFECE5]"
    >
      {copied ? "Copied ✓" : label}
    </button>
  );
}

function formatExperience(min: number | null, max: number | null, seniority: string): string {
  if (min !== null && max !== null) return `${min}–${max} yrs`;
  if (min !== null) return `${min}+ yrs`;
  if (max !== null) return `Up to ${max} yrs`;
  return seniority && seniority !== "Unknown" ? seniority : "Exp N/A";
}

function verdictBadgeClass(verdict: string): string {
  const v = verdict.toLowerCase();
  if (v.includes("strong")) return "bg-[#EAF6EE] text-[#1E7A44]";
  if (v.includes("skip")) return "bg-[#FDECEC] text-[#B42318]";
  return "bg-[#FEF3DC] text-[#9A6300]";
}

function isFallbackDraft(draft: JobDraft | null): string | null {
  if (!draft) return null;
  const ext = draft as JobDraft & { is_fallback?: boolean; fallback_reason?: string };
  if (ext.is_fallback) {
    return ext.fallback_reason || "PA Sir CLI was unavailable; showing a local fallback draft.";
  }
  const combined = [...(draft.missing_gaps ?? []), ...(draft.talking_points ?? [])]
    .join(" ")
    .toLowerCase();
  if (
    combined.includes("fallback") ||
    combined.includes("cli unavailable") ||
    combined.includes("template draft")
  ) {
    return "This draft appears to be a fallback template — try regenerating once PA Sir's CLI is ready.";
  }
  return null;
}

export function JobDrawer({
  jobId,
  initialTab = "overview",
  onClose,
  onStatusChanged,
  onDraftGenerated,
  onResumeTailored,
  onFitScore,
}: JobDrawerProps) {
  const { userProfile } = useOffice();
  const [tab, setTab] = useState<DrawerTab>(initialTab);
  const [job, setJob] = useState<JobDetail | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // PA Sir workspace state
  const [customInstruction, setCustomInstruction] = useState("");
  const [generating, setGenerating] = useState(false);
  const [genError, setGenError] = useState<string | null>(null);
  const [checkingApplicants, setCheckingApplicants] = useState(false);

  // Tailored resume workspace state
  const [tailorInstruction, setTailorInstruction] = useState("");
  const [tailoring, setTailoring] = useState(false);
  const [tailorError, setTailorError] = useState<string | null>(null);
  const [tailoredSummary, setTailoredSummary] = useState("");
  const [tailoredMarkdown, setTailoredMarkdown] = useState("");
  const [savingTailored, setSavingTailored] = useState(false);
  const [tailoredSavedMsg, setTailoredSavedMsg] = useState<string | null>(null);
  const [showCompare, setShowCompare] = useState(false);

  // Editable draft fields
  const [coverLetter, setCoverLetter] = useState("");
  const [emailSubject, setEmailSubject] = useState("");
  const [emailBody, setEmailBody] = useState("");
  const [linkedinDm, setLinkedinDm] = useState("");

  const syncDraftFields = useCallback((draft: JobDraft | null | undefined) => {
    setCoverLetter(draft?.cover_letter ?? "");
    setEmailSubject(draft?.cold_email_subject ?? "");
    setEmailBody(draft?.cold_email_body ?? "");
    setLinkedinDm(draft?.linkedin_dm ?? "");
  }, []);

  const syncTailoredFields = useCallback((tr: TailoredResume | null | undefined) => {
    setTailoredSummary(tr?.tailored_summary ?? "");
    setTailoredMarkdown(tr?.tailored_resume_markdown ?? "");
  }, []);

  useEffect(() => {
    setTab(initialTab);
  }, [initialTab, jobId]);

  useEffect(() => {
    // Immediately clear stale job and custom instruction whenever jobId changes
    setJob(null);
    setCustomInstruction("");
    setTailorInstruction("");
    setGenError(null);
    setTailorError(null);
    setTailoredSavedMsg(null);
    setError(null);
    syncDraftFields(null);
    syncTailoredFields(null);

    if (!jobId) {
      setLoading(false);
      return;
    }

    let cancelled = false;
    setLoading(true);

    api
      .getJobDetail(jobId)
      .then((detail) => {
        if (cancelled) return;
        setJob(detail);
        syncDraftFields(detail.draft);
        syncTailoredFields(detail.tailored_resume);
      })
      .catch((e) => {
        if (cancelled) return;
        setError(e instanceof Error ? e.message : "Failed to load job details");
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [jobId, syncDraftFields, syncTailoredFields]);

  useEffect(() => {
    if (!jobId) return;
    function onKey(e: KeyboardEvent) {
      if (e.key === "Escape" && !generating && !tailoring) {
        onClose();
      }
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [jobId, generating, tailoring, onClose]);

  if (!jobId) return null;

  async function handleStatusChange(nextStatus: "new" | "saved" | "applied" | "dismissed") {
    if (!job) return;
    try {
      const updated = await api.updateJobStatus(job.id, nextStatus);
      setJob((prev) => (prev ? { ...prev, status: updated.status } : prev));
      onStatusChanged?.(job.id, nextStatus);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to update status");
    }
  }

  async function handleGeneratePaSir() {
    if (!job) return;
    setGenerating(true);
    setGenError(null);
    try {
      const draft = await api.askPaSirForJob(job.id, customInstruction.trim() || undefined);
      setJob((prev) => (prev ? { ...prev, draft, has_draft: true } : prev));
      syncDraftFields(draft);
      onDraftGenerated?.(job.id);
    } catch (e) {
      setGenError(e instanceof Error ? e.message : "PA Sir could not generate drafts");
    } finally {
      setGenerating(false);
    }
  }

  async function handleTailorResume() {
    if (!job) return;
    setTailoring(true);
    setTailorError(null);
    setTailoredSavedMsg(null);
    try {
      const tr = await api.tailorResumeForJob(job.id, tailorInstruction.trim() || undefined);
      setJob((prev) =>
        prev ? { ...prev, tailored_resume: tr, has_tailored_resume: true } : prev
      );
      syncTailoredFields(tr);
      onResumeTailored?.(job.id);
    } catch (e) {
      setTailorError(e instanceof Error ? e.message : "PA Sir could not tailor resume");
    } finally {
      setTailoring(false);
    }
  }

  async function handleSaveTailoredEdits() {
    if (!job) return;
    setSavingTailored(true);
    setTailorError(null);
    setTailoredSavedMsg(null);
    try {
      const updated = await api.updateTailoredResume(job.id, {
        tailored_summary: tailoredSummary,
        tailored_resume_markdown: tailoredMarkdown,
      });
      setJob((prev) => (prev ? { ...prev, tailored_resume: updated } : prev));
      setTailoredSavedMsg("Edits saved locally.");
    } catch (e) {
      setTailorError(e instanceof Error ? e.message : "Failed to save edits");
    } finally {
      setSavingTailored(false);
    }
  }

  async function handleDownloadTailored(fmt: "docx" | "pdf" | "md") {
    if (!job) return;
    // Export reads the saved copy, so save any edits first; otherwise the file would miss them.
    const saved = job.tailored_resume;
    const dirty =
      !!saved &&
      (saved.tailored_summary !== tailoredSummary || saved.tailored_resume_markdown !== tailoredMarkdown);
    if (dirty) {
      setSavingTailored(true);
      setTailorError(null);
      try {
        const updated = await api.updateTailoredResume(job.id, {
          tailored_summary: tailoredSummary,
          tailored_resume_markdown: tailoredMarkdown,
        });
        setJob((prev) => (prev ? { ...prev, tailored_resume: updated } : prev));
        setTailoredSavedMsg("Edits saved before export.");
      } catch (e) {
        setTailorError(e instanceof Error ? e.message : "Could not save edits before export");
        return;
      } finally {
        setSavingTailored(false);
      }
    }
    const url = api.getTailoredResumeExportUrl(job.id, fmt);
    const a = document.createElement("a");
    a.href = url;
    a.download = "";
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
  }

  async function handleCheckApplicants() {
    if (!job || checkingApplicants) return;
    setCheckingApplicants(true);
    try {
      const updated = await api.checkJobApplicants(job.id);
      setJob((prev) =>
        prev
          ? {
              ...prev,
              applicants_count: updated.applicants_count,
              applicants_display: updated.applicants_display,
            }
          : prev
      );
    } catch {
      // ignore transiently
    } finally {
      setCheckingApplicants(false);
    }
  }

  const draft = job?.draft ?? null;
  const tailored = job?.tailored_resume ?? null;
  const fallbackNotice = isFallbackDraft(draft);
  const safeApply = isSafeHttpUrl(job?.apply_url);

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end bg-[#1C1917]/25"
      role="dialog"
      aria-modal="true"
      aria-label="Job details and PA Sir workspace"
      onClick={() => {
        if (!generating && !tailoring) onClose();
      }}
    >
      <div
        className="flex h-full w-full max-w-[720px] flex-col border-l border-[#E3DFD6] bg-[#FFFFFF]"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Top bar */}
        <div className="flex items-start justify-between gap-3 border-b border-[#ECE8E0] bg-[#FAF9F5] px-6 py-4">
          <div className="min-w-0 flex-1">
            {loading ? (
              <div className="h-6 w-56 rounded bg-[#EFECE5]" />
            ) : job ? (
              <>
                <div className="flex flex-wrap items-center gap-2">
                  <h2 className="text-[17px] font-semibold tracking-[-0.01em] text-[#1C1917]">
                    {job.title}
                  </h2>
                  <span
                    className={`rounded-full px-2 py-0.5 font-mono text-[11.5px] font-semibold tabular-nums ${
                      job.match_score >= 75
                        ? "bg-[#EAF6EE] text-[#1E7A44]"
                        : job.match_score >= 50
                        ? "bg-[#FEF3DC] text-[#9A6300]"
                        : "bg-[#F1EFEA] text-[#78716C]"
                    }`}
                  >
                    {job.match_score}% match
                  </span>
                  {job.opportunity_type === "internship" && (
                    <span className="rounded-full border border-[#EED9A4] bg-[#FDF6E3] px-2 py-0.5 text-[11px] font-semibold text-[#9A6300]">
                      Internship
                    </span>
                  )}
                </div>
                <p className="mt-0.5 text-[13px] text-[#6B655D]">
                  <span className="font-medium text-[#1C1917]">{job.company}</span>
                  {job.normalized_role && job.normalized_role !== job.title
                    ? ` · ${job.normalized_role}`
                    : ""}
                  {job.location ? ` · ${job.location}` : ""}
                </p>
                <div className="mt-2 flex flex-wrap items-center gap-1.5 text-[11.5px]">
                  <span className="rounded-full border border-[#E3DFD6] bg-[#FFFFFF] px-2 py-0.5 text-[#6B655D]">
                    {job.work_mode}
                  </span>
                  <span className="rounded-full border border-[#E3DFD6] bg-[#FFFFFF] px-2 py-0.5 font-mono text-[#6B655D]">
                    {formatExperience(job.experience_min, job.experience_max, job.seniority)}
                  </span>
                  <span className="rounded-full border border-[#E3DFD6] bg-[#FFFFFF] px-2 py-0.5 font-mono text-[#6B655D]">
                    {job.source}
                  </span>
                  <span
                    className="inline-flex items-center gap-1.5 rounded-full border border-[#E3DFD6] bg-[#FFFFFF] px-2.5 py-0.5 font-mono text-[#6B655D]"
                    title="Number of applicants"
                  >
                    <span>
                      No. of Applicants:{" "}
                      <strong className="text-[#1C1917]">
                        {job.applicants_display || "Not disclosed"}
                      </strong>
                    </span>
                    {job.source?.toLowerCase() === "linkedin" && !job.applicants_display && (
                      <button
                        type="button"
                        disabled={checkingApplicants}
                        onClick={() => void handleCheckApplicants()}
                        className="underline text-[#9A6300] hover:opacity-80 disabled:opacity-50 cursor-pointer"
                      >
                        {checkingApplicants ? "Checking…" : "Check"}
                      </button>
                    )}
                  </span>
                  {job.salary_display && (
                    <span className="rounded-full border border-[#E3DFD6] bg-[#FDF6E3] px-2 py-0.5 font-mono text-[#9A6300]">
                      {job.salary_display}
                    </span>
                  )}
                </div>
              </>
            ) : (
              <h2 className="text-[16px] font-semibold text-[#1C1917]">Job Details</h2>
            )}
          </div>

          <button
            type="button"
            disabled={generating || tailoring}
            onClick={onClose}
            aria-label="Close drawer"
            className="rounded-[8px] border border-[#E3DFD6] bg-[#FFFFFF] px-2.5 py-1.5 text-[12px] font-medium text-[#6B655D] hover:bg-[#EFECE5] hover:text-[#1C1917] disabled:cursor-not-allowed disabled:opacity-50"
          >
            ✕
          </button>
        </div>

        {/* Action + Tab strip */}
        {job && (
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#ECE8E0] px-6 py-2.5">
            <div className="flex items-center gap-1">
              <button
                type="button"
                onClick={() => setTab("overview")}
                className={`rounded-[8px] px-3 py-1.5 text-[12.5px] font-medium ${
                  tab === "overview"
                    ? "bg-[#1C1917] text-[#FFFFFF]"
                    : "text-[#6B655D] hover:bg-[#EFECE5] hover:text-[#1C1917]"
                }`}
              >
                Overview & JD
              </button>
              <button
                type="button"
                onClick={() => setTab("pa_sir")}
                className={`inline-flex items-center gap-1.5 rounded-[8px] px-3 py-1.5 text-[12.5px] font-medium cursor-pointer ${
                  tab === "pa_sir"
                    ? "bg-[#1C1917] text-[#FFFFFF]"
                    : "text-[#6B655D] hover:bg-[#EFECE5] hover:text-[#1C1917]"
                }`}
              >
                <span>PA Sir Workspace</span>
                {draft && (
                  <span className="h-1.5 w-1.5 rounded-full bg-[#22A055]" />
                )}
              </button>
              <button
                type="button"
                onClick={() => setTab("tailored_resume")}
                className={`inline-flex items-center gap-1.5 rounded-[8px] px-3 py-1.5 text-[12.5px] font-medium cursor-pointer ${
                  tab === "tailored_resume"
                    ? "bg-[#1C1917] text-[#FFFFFF]"
                    : "text-[#6B655D] hover:bg-[#EFECE5] hover:text-[#1C1917]"
                }`}
              >
                <span>Tailored Resume</span>
                {tailored && (
                  <span className="h-1.5 w-1.5 rounded-full bg-[#E6A82E]" />
                )}
              </button>
            </div>

            <div className="flex items-center gap-2">
              <select
                aria-label="Job status"
                value={job.status}
                onChange={(e) =>
                  handleStatusChange(
                    e.target.value as "new" | "saved" | "applied" | "dismissed"
                  )
                }
                className="rounded-[8px] border border-[#E3DFD6] bg-[#FFFFFF] px-2.5 py-1.5 text-[12px] font-medium text-[#1C1917]"
              >
                <option value="new">New</option>
                <option value="saved">Saved</option>
                <option value="applied">Applied</option>
                <option value="dismissed">Dismissed</option>
              </select>

              {safeApply ? (
                <a
                  href={job.apply_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1 rounded-[8px] bg-[#E6A82E] px-3 py-1.5 text-[12px] font-semibold text-[#1C1917] hover:bg-[#D4961F]"
                >
                  Apply ↗
                </a>
              ) : job.apply_url ? (
                <span
                  title="Blocked unsafe URL"
                  className="inline-flex cursor-not-allowed items-center gap-1 rounded-[8px] border border-[#E3DFD6] bg-[#F1EFEA] px-3 py-1.5 text-[12px] font-medium text-[#9A9389]"
                >
                  Apply ↗
                </span>
              ) : null}
            </div>
          </div>
        )}

        {/* Body */}
        <div className="flex-1 overflow-y-auto px-6 py-5">
          {error && (
            <div className="mb-4 rounded-[8px] border border-[#F3C6C6] bg-[#FDECEC] px-3.5 py-2.5 text-[12.5px] text-[#B42318]">
              {error}
            </div>
          )}

          {loading ? (
            <div className="space-y-3">
              <div className="h-24 rounded-[8px] bg-[#EFECE5]" />
              <div className="h-48 rounded-[8px] bg-[#EFECE5]" />
            </div>
          ) : !job ? null : tab === "overview" ? (
            <div className="space-y-5">
              {/* v6 Scam shield */}
              <ScamWarningPanel risk={job.scam_risk} flags={job.scam_flags} />
              {job.scam_risk === "high" && (job.scam_flags?.length ?? 0) > 0 && (
                <div className="-mt-3 flex justify-end">
                  <ShareCardButton
                    compact
                    label="Share this warning"
                    filename="ysy-scam-warning.png"
                    spec={{ kind: "scam", reasons: job.scam_flags ?? [] }}
                  />
                </div>
              )}
              {/* v7 Ghost-job signals (Lokpal) */}
              <GhostNotice risk={job.ghost_risk} flags={job.ghost_flags} />
              {/* v7 File Movement: what happened after Apply */}
              <ApplicationPanel
                jobId={job.id}
                jobStatus={job.status}
                hasTailoredResume={!!(job.has_tailored_resume || job.tailored_resume)}
                onJobStatusChanged={(st) => {
                  setJob((prev) => (prev ? { ...prev, status: st } : prev));
                  onStatusChanged?.(job.id, st);
                }}
              />
              {/* v6 ats: Job Fit + tailor -> re-score */}
              <JobFitPanel
                jobId={job.id}
                jobTitle={job.title}
                tailoring={tailoring}
                tailorError={tailorError}
                onTailor={handleTailorResume}
                onOpenTailored={() => setTab("tailored_resume")}
                onFitScore={onFitScore}
              />

              {/* Vidhayak Ji Match Breakdown */}
              <div className="rounded-[10px] border border-[#E3DFD6] bg-[#FAF9F5] p-4">
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <AgentAvatar agentId="vidhayak_ji" status="sleeping" size="xs" />
                    <span className="text-[12.5px] font-semibold text-[#1C1917]">
                      Vidhayak Ji Classification
                    </span>
                  </div>
                  <span className="rounded-full bg-[#FEF3DC] px-2 py-0.5 font-mono text-[11px] font-medium text-[#9A6300]">
                    {job.triage_bucket}
                  </span>
                </div>

                {job.match_summary ? (
                  <p className="mt-2.5 text-[13px] leading-relaxed text-[#1C1917]">
                    {job.match_summary}
                  </p>
                ) : (
                  <p className="mt-2 text-[12.5px] text-[#6B655D]">
                    No classification summary recorded yet.
                  </p>
                )}

                {job.core_skills && job.core_skills.length > 0 && (
                  <div className="mt-3">
                    <div className="text-[11px] font-medium uppercase tracking-[0.05em] text-[#9A9389]">
                      Core Skills Detected
                    </div>
                    <div className="mt-1.5 flex flex-wrap gap-1.5">
                      {job.core_skills.map((skill) => (
                        <span
                          key={skill}
                          className="rounded-full border border-[#E3DFD6] bg-[#FFFFFF] px-2.5 py-0.5 text-[11.5px] text-[#1C1917]"
                        >
                          {skill}
                        </span>
                      ))}
                    </div>
                  </div>
                )}

                {job.red_flags && job.red_flags.length > 0 && (
                  <div className="mt-3 rounded-[8px] border border-[#F3C6C6] bg-[#FDECEC] p-3">
                    <div className="text-[11px] font-semibold uppercase tracking-[0.05em] text-[#B42318]">
                      Red Flags
                    </div>
                    <ul className="mt-1 list-disc space-y-0.5 pl-4 text-[12.5px] text-[#B42318]">
                      {job.red_flags.map((flag, i) => (
                        <li key={i}>{flag}</li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>

              {/* Clean Normalized JD */}
              <div>
                <div className="mb-2 flex items-center justify-between">
                  <h3 className="text-[13px] font-semibold uppercase tracking-[0.04em] text-[#6B655D]">
                    Job Description
                  </h3>
                  <button
                    type="button"
                    onClick={() => setTab("pa_sir")}
                    className="rounded-[7px] border border-[#C6DAF2] bg-[#EAF2FB] px-2.5 py-1 text-[11.5px] font-medium text-[#1D4E89] hover:bg-[#DCEAF9]"
                  >
                    Open PA Sir Workspace →
                  </button>
                </div>
                <div className="whitespace-pre-wrap rounded-[10px] border border-[#E3DFD6] bg-[#FFFFFF] p-4 text-[13px] leading-relaxed text-[#1C1917]">
                  {job.description_clean || job.description_raw || "No description available."}
                </div>
              </div>
            </div>
          ) : tab === "pa_sir" ? (
            /* PA Sir Workspace */
            <div className="space-y-5">
              {/* Proactive PA Sir JD Resume Tailoring Recommendation */}
              <div className="flex flex-wrap items-center justify-between gap-3 rounded-[10px] border border-[#EED9A4] bg-[#FDF6E3] px-4 py-3">
                <div className="min-w-0 flex-1">
                  <div className="text-[12.5px] font-semibold text-[#1C1917]">
                    PA Sir Suggestion · Modify Resume for This JD
                  </div>
                  <p className="mt-0.5 text-[12px] text-[#6B655D]">
                    {tailored
                      ? "A JD-tailored version of your resume is ready to edit or export as DOCX / PDF."
                      : "Reorder & sharpen your bullets using verified facts from your resume to match this JD's ATS keywords."}
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => {
                    setTab("tailored_resume");
                    if (!tailored && !tailoring) {
                      void handleTailorResume();
                    }
                  }}
                  className="shrink-0 rounded-[8px] bg-[#E6A82E] px-3 py-1.5 text-[12px] font-semibold text-[#1C1917] hover:bg-[#D4961F] cursor-pointer"
                >
                  {tailored ? "Open Tailored Resume →" : "Tailor Resume to JD →"}
                </button>
              </div>
              <div className="rounded-[10px] border border-[#E3DFD6] bg-[#FAF9F5] p-4">
                <div className="flex items-start gap-3">
                  <AgentAvatar
                    agentId="pa_sir"
                    status={generating ? "working" : "sleeping"}
                    size="md"
                  />
                  <div className="min-w-0 flex-1">
                    <h3 className="text-[14px] font-semibold text-[#1C1917]">
                      PA Sir · Fit Review & Outreach Drafts
                    </h3>
                    <p className="mt-0.5 text-[12px] text-[#6B655D]">
                      Generates an honest verdict against your resume, plus tailored Cover Letter, Cold Recruiter Email, and LinkedIn DM.
                    </p>
                    <div className="mt-3 flex flex-col gap-2 sm:flex-row">
                      <input
                        type="text"
                        value={customInstruction}
                        onChange={(e) => setCustomInstruction(e.target.value)}
                        placeholder="Optional instruction (e.g., highlight FastAPI & distributed systems)"
                        className="flex-1 rounded-[8px] border border-[#E3DFD6] bg-[#FFFFFF] px-3 py-1.5 text-[12.5px] text-[#1C1917] placeholder:text-[#9A9389] focus:border-[#E6A82E] focus:outline-none"
                      />
                      <button
                        type="button"
                        disabled={generating}
                        onClick={handleGeneratePaSir}
                        className="shrink-0 rounded-[8px] bg-[#E6A82E] px-3.5 py-1.5 text-[12.5px] font-semibold text-[#1C1917] hover:bg-[#D4961F] disabled:cursor-not-allowed disabled:opacity-50"
                      >
                        {generating
                          ? "PA Sir Drafting…"
                          : draft
                          ? "Regenerate PA Sir Drafts"
                          : "Generate PA Sir Fit & Drafts"}
                      </button>
                    </div>
                  </div>
                </div>

                {genError && (
                  <div className="mt-3 rounded-[8px] border border-[#F3C6C6] bg-[#FDECEC] px-3 py-2 text-[12px] text-[#B42318]">
                    {genError}
                  </div>
                )}
              </div>

              {fallbackNotice && (
                <div className="rounded-[8px] border border-[#E6A82E] bg-[#FDF6E3] px-3.5 py-2.5 text-[12px] text-[#9A6300]">
                  <strong className="font-semibold">Fallback draft notice: </strong>
                  {fallbackNotice}
                </div>
              )}

              {draft ? (
                <div className="space-y-4">
                  {/* Honest Verdict + Strengths / Gaps / Talking Points */}
                  <div className="rounded-[10px] border border-[#E3DFD6] bg-[#FFFFFF] p-4">
                    <div className="flex items-center justify-between gap-2 border-b border-[#ECE8E0] pb-3">
                      <span className="text-[13px] font-semibold text-[#1C1917]">
                        Honest Fit Assessment
                      </span>
                      <span
                        className={`rounded-full px-2.5 py-0.5 text-[12px] font-semibold ${verdictBadgeClass(
                          draft.verdict
                        )}`}
                      >
                        {draft.verdict}
                      </span>
                    </div>

                    <div className="mt-3 grid grid-cols-1 gap-4 md:grid-cols-2">
                      <div>
                        <div className="text-[11px] font-semibold uppercase tracking-[0.05em] text-[#1E7A44]">
                          Matching Strengths
                        </div>
                        <ul className="mt-1.5 list-disc space-y-1 pl-4 text-[12.5px] text-[#1C1917]">
                          {(draft.matching_strengths ?? []).map((s, i) => (
                            <li key={i}>{s}</li>
                          ))}
                        </ul>
                      </div>
                      <div>
                        <div className="text-[11px] font-semibold uppercase tracking-[0.05em] text-[#9A6300]">
                          Missing Gaps
                        </div>
                        <ul className="mt-1.5 list-disc space-y-1 pl-4 text-[12.5px] text-[#1C1917]">
                          {(draft.missing_gaps ?? []).map((g, i) => (
                            <li key={i}>{g}</li>
                          ))}
                        </ul>
                      </div>
                    </div>

                    {draft.talking_points && draft.talking_points.length > 0 && (
                      <div className="mt-4 border-t border-[#ECE8E0] pt-3">
                        <div className="text-[11px] font-semibold uppercase tracking-[0.05em] text-[#1D4E89]">
                          Interview & Outreach Talking Points
                        </div>
                        <ul className="mt-1.5 list-disc space-y-1 pl-4 text-[12.5px] text-[#1C1917]">
                          {draft.talking_points.map((tp, i) => (
                            <li key={i}>{tp}</li>
                          ))}
                        </ul>
                      </div>
                    )}
                  </div>

                  {/* Cover Letter */}
                  <div className="rounded-[10px] border border-[#E3DFD6] bg-[#FFFFFF] p-4">
                    <div className="mb-2 flex items-center justify-between">
                      <h4 className="text-[13px] font-semibold text-[#1C1917]">Cover Letter</h4>
                      <CopyButton text={coverLetter} label="Copy Cover Letter" />
                    </div>
                    <textarea
                      rows={8}
                      value={coverLetter}
                      onChange={(e) => setCoverLetter(e.target.value)}
                      className="w-full rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] p-3 text-[12.5px] leading-relaxed text-[#1C1917] focus:border-[#E6A82E] focus:bg-[#FFFFFF] focus:outline-none"
                    />
                  </div>

                  {/* Cold Recruiter Email */}
                  <div className="rounded-[10px] border border-[#E3DFD6] bg-[#FFFFFF] p-4">
                    <div className="mb-2 flex items-center justify-between">
                      <h4 className="text-[13px] font-semibold text-[#1C1917]">
                        Cold Recruiter Email
                      </h4>
                      <CopyButton
                        text={`Subject: ${emailSubject}\n\n${emailBody}`}
                        label="Copy Email"
                      />
                    </div>
                    <div className="space-y-2">
                      <div>
                        <label className="mb-1 block text-[11px] font-medium text-[#6B655D]">
                          Subject
                        </label>
                        <input
                          type="text"
                          value={emailSubject}
                          onChange={(e) => setEmailSubject(e.target.value)}
                          className="w-full rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] px-3 py-1.5 text-[12.5px] font-medium text-[#1C1917] focus:border-[#E6A82E] focus:bg-[#FFFFFF] focus:outline-none"
                        />
                      </div>
                      <div>
                        <label className="mb-1 block text-[11px] font-medium text-[#6B655D]">
                          Body
                        </label>
                        <textarea
                          rows={6}
                          value={emailBody}
                          onChange={(e) => setEmailBody(e.target.value)}
                          className="w-full rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] p-3 text-[12.5px] leading-relaxed text-[#1C1917] focus:border-[#E6A82E] focus:bg-[#FFFFFF] focus:outline-none"
                        />
                      </div>
                    </div>
                  </div>

                  {/* LinkedIn DM */}
                  <div className="rounded-[10px] border border-[#E3DFD6] bg-[#FFFFFF] p-4">
                    <div className="mb-2 flex items-center justify-between">
                      <h4 className="text-[13px] font-semibold text-[#1C1917]">
                        LinkedIn Connection / DM Note
                      </h4>
                      <CopyButton text={linkedinDm} label="Copy LinkedIn DM" />
                    </div>
                    <textarea
                      rows={4}
                      value={linkedinDm}
                      onChange={(e) => setLinkedinDm(e.target.value)}
                      className="w-full rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] p-3 text-[12.5px] leading-relaxed text-[#1C1917] focus:border-[#E6A82E] focus:bg-[#FFFFFF] focus:outline-none"
                    />
                  </div>
                </div>
              ) : (
                <div className="rounded-[10px] border border-dashed border-[#E3DFD6] bg-[#FAF9F5] px-6 py-10 text-center">
                  <p className="text-[13.5px] font-medium text-[#1C1917]">
                    No PA Sir drafts for this role yet
                  </p>
                  <p className="mt-1 text-[12px] text-[#6B655D]">
                    Click &ldquo;Generate PA Sir Fit &amp; Drafts&rdquo; above to get an honest match review and ready-to-send outreach.
                  </p>
                </div>
              )}
            </div>
          ) : (
            /* Tailored Resume Tab */
            <div className="space-y-5">
              <div className="rounded-[10px] border border-[#E3DFD6] bg-[#FAF9F5] p-4">
                <div className="flex items-start gap-3">
                  <AgentAvatar
                    agentId="pa_sir"
                    status={tailoring ? "working" : "sleeping"}
                    size="md"
                  />
                  <div className="min-w-0 flex-1">
                    <h3 className="text-[14px] font-semibold text-[#1C1917]">
                      PA Sir · JD-Tailored Resume Studio
                    </h3>
                    <p className="mt-0.5 text-[12px] text-[#6B655D]">
                      Rewrites your professional summary and highlights strictly real skills &amp; projects from your resume to match <strong className="text-[#1C1917]">{job.title}</strong> @ <strong className="text-[#1C1917]">{job.company}</strong>. Never invents experience.
                    </p>
                    <div className="mt-3 flex flex-col gap-2 sm:flex-row">
                      <input
                        type="text"
                        value={tailorInstruction}
                        onChange={(e) => setTailorInstruction(e.target.value)}
                        placeholder="Optional focus (e.g., highlight internships & Python APIs, keep concise)"
                        className="flex-1 rounded-[8px] border border-[#E3DFD6] bg-[#FFFFFF] px-3 py-1.5 text-[12.5px] text-[#1C1917] placeholder:text-[#9A9389] focus:border-[#E6A82E] focus:outline-none"
                      />
                      <button
                        type="button"
                        disabled={tailoring}
                        onClick={() => void handleTailorResume()}
                        className="shrink-0 rounded-[8px] bg-[#E6A82E] px-3.5 py-1.5 text-[12.5px] font-semibold text-[#1C1917] hover:bg-[#D4961F] disabled:cursor-not-allowed disabled:opacity-50 cursor-pointer"
                      >
                        {tailoring
                          ? "Tailoring Resume…"
                          : tailored
                          ? "Re-tailor to JD"
                          : "Tailor Resume to JD"}
                      </button>
                    </div>
                  </div>
                </div>

                {tailorError && (
                  <div className="mt-3 rounded-[8px] border border-[#F3C6C6] bg-[#FDECEC] px-3 py-2 text-[12px] text-[#B42318]">
                    {tailorError}
                  </div>
                )}
              </div>

              {tailored ? (
                <div className="space-y-4">
                  {/* PA Advice + Matched Keywords + Changes + Gaps */}
                  <div className="rounded-[10px] border border-[#E3DFD6] bg-[#FFFFFF] p-4 space-y-3">
                    {tailored.pa_advice && (
                      <div className="rounded-[8px] border border-[#EED9A4] bg-[#FDF6E3] px-3 py-2 text-[12.5px] text-[#1C1917]">
                        <strong className="font-semibold text-[#9A6300]">PA Advice: </strong>
                        {tailored.pa_advice}
                      </div>
                    )}

                    {tailored.matched_jd_keywords.length > 0 && (
                      <div>
                        <div className="text-[11px] font-semibold uppercase tracking-[0.05em] text-[#1E7A44]">
                          Matched JD Keywords Emphasized
                        </div>
                        <div className="mt-1.5 flex flex-wrap gap-1.5">
                          {tailored.matched_jd_keywords.map((kw, i) => (
                            <span
                              key={i}
                              className="rounded-full bg-[#EAF6EE] px-2.5 py-0.5 text-[11.5px] font-medium text-[#1E7A44]"
                            >
                              {kw}
                            </span>
                          ))}
                        </div>
                      </div>
                    )}

                    <div className="grid grid-cols-1 gap-4 md:grid-cols-2 pt-1">
                      <div>
                        <div className="text-[11px] font-semibold uppercase tracking-[0.05em] text-[#1D4E89]">
                          Modifications Made
                        </div>
                        <ul className="mt-1.5 list-disc space-y-1 pl-4 text-[12.5px] text-[#1C1917]">
                          {tailored.key_changes.map((c, i) => (
                            <li key={i}>{c}</li>
                          ))}
                        </ul>
                      </div>
                      <div>
                        <div className="text-[11px] font-semibold uppercase tracking-[0.05em] text-[#9A6300]">
                          Honest JD Gaps (Not Fabricated)
                        </div>
                        <ul className="mt-1.5 list-disc space-y-1 pl-4 text-[12.5px] text-[#1C1917]">
                          {tailored.honest_gaps.map((g, i) => (
                            <li key={i}>{g}</li>
                          ))}
                        </ul>
                      </div>
                    </div>
                  </div>

                  {/* Export & Actions Bar */}
                  <div className="flex flex-wrap items-center justify-between gap-2 rounded-[10px] border border-[#E3DFD6] bg-[#FAF9F5] px-4 py-2.5">
                    <div className="flex flex-wrap items-center gap-2">
                      <button
                        type="button"
                        onClick={() => void handleDownloadTailored("docx")}
                        className="rounded-[7px] bg-[#E6A82E] px-3 py-1.5 text-[12px] font-semibold text-[#1C1917] hover:bg-[#D4961F] cursor-pointer"
                      >
                        Download .DOCX
                      </button>
                      <button
                        type="button"
                        onClick={() => void handleDownloadTailored("pdf")}
                        className="rounded-[7px] border border-[#E3DFD6] bg-[#FFFFFF] px-3 py-1.5 text-[12px] font-semibold text-[#1C1917] hover:bg-[#EFECE5] cursor-pointer"
                      >
                        Download .PDF
                      </button>
                      <CopyButton text={tailoredMarkdown} label="Copy Markdown" />
                    </div>
                    <div className="flex items-center gap-2">
                      <button
                        type="button"
                        onClick={() => setShowCompare((v) => !v)}
                        className="rounded-[7px] border border-[#E3DFD6] bg-[#FFFFFF] px-2.5 py-1 text-[11.5px] font-medium text-[#6B655D] hover:bg-[#EFECE5] hover:text-[#1C1917] cursor-pointer"
                      >
                        {showCompare ? "Hide Base Resume" : "Compare With Original"}
                      </button>
                      <button
                        type="button"
                        disabled={savingTailored}
                        onClick={() => void handleSaveTailoredEdits()}
                        className="rounded-[7px] border border-[#C5E8D1] bg-[#EAF6EE] px-2.5 py-1 text-[11.5px] font-semibold text-[#1E7A44] hover:bg-[#DFF0E5] disabled:opacity-50 cursor-pointer"
                      >
                        {savingTailored ? "Saving…" : "Save Edits"}
                      </button>
                    </div>
                  </div>

                  {tailoredSavedMsg && (
                    <div className="rounded-[8px] border border-[#C5E8D1] bg-[#EAF6EE] px-3 py-1.5 text-[12px] text-[#1E7A44]">
                      {tailoredSavedMsg}
                    </div>
                  )}

                  {/* Tailored Summary */}
                  <div className="rounded-[10px] border border-[#E3DFD6] bg-[#FFFFFF] p-4">
                    <div className="mb-1.5 flex items-center justify-between">
                      <h4 className="text-[12.5px] font-semibold text-[#1C1917]">
                        Tailored Summary
                      </h4>
                      <CopyButton text={tailoredSummary} label="Copy Summary" />
                    </div>
                    <textarea
                      rows={3}
                      value={tailoredSummary}
                      onChange={(e) => {
                        setTailoredSummary(e.target.value);
                        setTailoredSavedMsg(null);
                      }}
                      className="w-full rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] p-2.5 text-[12.5px] leading-relaxed text-[#1C1917] focus:border-[#E6A82E] focus:bg-[#FFFFFF] focus:outline-none"
                    />
                  </div>

                  {/* Full Tailored Resume Markdown (+ optional side-by-side base comparison) */}
                  <div className={`grid gap-4 ${showCompare ? "grid-cols-1 md:grid-cols-2" : "grid-cols-1"}`}>
                    <div className="rounded-[10px] border border-[#E3DFD6] bg-[#FFFFFF] p-4">
                      <h4 className="mb-2 text-[12.5px] font-semibold text-[#1C1917]">
                        Tailored Resume (Editable)
                      </h4>
                      <textarea
                        rows={16}
                        value={tailoredMarkdown}
                        onChange={(e) => {
                          setTailoredMarkdown(e.target.value);
                          setTailoredSavedMsg(null);
                        }}
                        className="w-full rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] p-3 font-mono text-[12px] leading-relaxed text-[#1C1917] focus:border-[#E6A82E] focus:bg-[#FFFFFF] focus:outline-none"
                      />
                    </div>

                    {showCompare && (
                      <div className="rounded-[10px] border border-[#E3DFD6] bg-[#FAF9F5] p-4">
                        <h4 className="mb-2 text-[12.5px] font-semibold text-[#6B655D]">
                          Your Base Resume (Original)
                        </h4>
                        <pre className="max-h-[360px] overflow-y-auto whitespace-pre-wrap rounded-[8px] border border-[#E3DFD6] bg-[#FFFFFF] p-3 font-mono text-[11.5px] leading-relaxed text-[#6B655D]">
                          {userProfile?.resume_text || "(No base resume uploaded yet.)"}
                        </pre>
                      </div>
                    )}
                  </div>
                </div>
              ) : (
                <div className="rounded-[10px] border border-dashed border-[#E3DFD6] bg-[#FAF9F5] px-6 py-10 text-center">
                  <p className="text-[13.5px] font-medium text-[#1C1917]">
                    No tailored resume generated for this job yet
                  </p>
                  <p className="mt-1 text-[12px] text-[#6B655D]">
                    Click &ldquo;Tailor Resume to JD&rdquo; above (or ask PA Sir in the bottom command bar) to generate a custom, ATS-ready version you can export as DOCX or PDF.
                  </p>
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
