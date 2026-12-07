"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import { api } from "@/lib/api";
import { useOffice } from "@/lib/office-context";
import {
  EXCLUDED_KEYWORD_QUICK_PICKS,
  EXCLUDED_KEYWORD_SUGGESTIONS,
  extractResumeSuggestions,
  LOCATION_ALIASES,
  LOCATION_PRESETS,
  LOCATION_QUICK_PICKS,
  LOCATION_SUGGESTIONS,
  ROLE_SUGGESTIONS,
  roleQuickPicksFor,
  SKILL_QUICK_PICKS,
  SKILL_SUGGESTIONS,
} from "@/lib/suggestions";
import type { UserProfile } from "@/lib/types";
import { TagInput } from "@/components/profile/TagInput";
import { IndustryInput } from "@/components/profile/IndustryInput";
import { ResumeUploadCard } from "@/components/profile/ResumeUploadCard";
import { AtsReadinessCard } from "@/components/ats/AtsReadinessCard"; // v6 ats
import { WatchlistManager } from "@/components/profile/WatchlistManager";

const ALL_WORK_MODES = ["Remote", "Hybrid", "Onsite"] as const;
const ALL_OPPORTUNITY_TYPES = [
  { id: "job", label: "Full-Time Jobs" },
  { id: "internship", label: "Internships" },
] as const;

export default function ProfilePage() {
  const { refreshSummary, refreshProfile } = useOffice();
  const [profile, setProfile] = useState<UserProfile | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [savedMsg, setSavedMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [atsKey, setAtsKey] = useState(0); // v6 ats: bump to re-score after resume upload/save

  const loadProfile = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const p = await api.getProfile();
      setProfile(p);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load profile");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadProfile();
  }, [loadProfile]);

  function patch(partial: Partial<UserProfile>) {
    setSavedMsg(null);
    setProfile((prev) => (prev ? { ...prev, ...partial } : prev));
  }

  const resumeSuggested = useMemo(
    () => extractResumeSuggestions(profile?.resume_text ?? ""),
    [profile?.resume_text]
  );

  function toggleWorkMode(mode: string) {
    if (!profile) return;
    const exists = profile.work_modes.includes(mode);
    const next = exists
      ? profile.work_modes.filter((m) => m !== mode)
      : [...profile.work_modes, mode];
    patch({ work_modes: next });
  }

  function toggleOpportunityType(kind: "job" | "internship") {
    if (!profile) return;
    const current = profile.opportunity_types?.length
      ? profile.opportunity_types
      : ["job", "internship"];
    const exists = current.includes(kind);
    if (exists && current.length <= 1) return;
    const next = exists ? current.filter((k) => k !== kind) : [...current, kind];
    patch({ opportunity_types: next });
  }

  async function handleSave(e: React.FormEvent) {
    e.preventDefault();
    if (!profile) return;
    setSaving(true);
    setError(null);
    setSavedMsg(null);
    try {
      const updated = await api.updateProfile({
        full_name: profile.full_name,
        email: profile.email,
        years_experience: Number(profile.years_experience) || 0,
        target_roles: profile.target_roles,
        industry: profile.industry || "",
        core_skills: profile.core_skills,
        preferred_locations: profile.preferred_locations,
        work_modes: profile.work_modes,
        opportunity_types: (
          profile.opportunity_types && profile.opportunity_types.length > 0
            ? profile.opportunity_types
            : ["job", "internship"]
        ) as ("job" | "internship")[],
        salary_expectation: profile.salary_expectation,
        excluded_keywords: profile.excluded_keywords,
        resume_text: profile.resume_text,
        memory_notes: profile.memory_notes,
      });
      setProfile(updated);
      setAtsKey((k) => k + 1); // v6 ats
      setSavedMsg("Profile & memory saved.");
      await Promise.all([refreshSummary(), refreshProfile()]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save profile");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="mx-auto max-w-[1160px] space-y-5" data-tour="profile-main">
      <div>
        <h1 className="text-[20px] font-semibold tracking-[-0.02em] text-[#1C1917]">
          Profile &amp; Memory
        </h1>
        <p className="text-[12.5px] text-[#6B655D]">
          Your resume, target criteria, PA Sir memory notes, and direct ATS watchlist.
        </p>
      </div>

      {error && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-[10px] border border-[#F3C6C6] bg-[#FDECEC] px-4 py-2.5 text-[13px] text-[#B42318]">
          <span>{error}</span>
          {!profile && (
            <button
              type="button"
              onClick={loadProfile}
              className="rounded-[7px] border border-[#F3C6C6] bg-[#FFFFFF] px-3 py-1 text-[12px] font-semibold text-[#B42318] hover:bg-[#FAF9F5]"
            >
              Retry
            </button>
          )}
        </div>
      )}

      {loading ? (
        <div className="space-y-4">
          <div className="h-44 rounded-[10px] bg-[#EFECE5]" />
          <div className="h-72 rounded-[10px] bg-[#EFECE5]" />
        </div>
      ) : !profile ? (
        <div className="rounded-[10px] border border-dashed border-[#E3DFD6] bg-[#FFFFFF] px-6 py-12 text-center">
          <p className="text-[14px] font-semibold text-[#1C1917]">
            Could not load your profile
          </p>
          <p className="mt-1 text-[12.5px] text-[#6B655D]">
            Check that the local backend is running and try again.
          </p>
          <button
            type="button"
            onClick={loadProfile}
            className="mt-4 rounded-[8px] bg-[#E6A82E] px-4 py-1.5 text-[12.5px] font-semibold text-[#1C1917] hover:bg-[#D4961F]"
          >
            Retry
          </button>
        </div>
      ) : (
        <>
          <ResumeUploadCard
            resumeFilename={profile.resume_filename}
            resumeText={profile.resume_text}
            onResumeTextChange={(resume_text) => patch({ resume_text })}
            onUploaded={(updated) => {
              // Merge ONLY resume fields so unsaved form edits are never wiped
              setProfile((prev) =>
                prev
                  ? {
                      ...prev,
                      resume_filename: updated.resume_filename,
                      resume_text: updated.resume_text,
                    }
                  : updated
              );
              void Promise.all([refreshSummary(), refreshProfile()]);
              setAtsKey((k) => k + 1); // v6 ats
            }}
          />

          {/* v6 ats: ATS Readiness */}
          <AtsReadinessCard refreshKey={String(atsKey)} />

          <form
            onSubmit={handleSave}
            className="rounded-[10px] border border-[#E3DFD6] bg-[#FFFFFF] p-5 space-y-5"
          >
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#ECE8E0] pb-3">
              <div>
                <h2 className="text-[15px] font-semibold text-[#1C1917]">
                  Candidate Profile &amp; Preferences
                </h2>
                <p className="text-[12px] text-[#6B655D]">
                  Used by Collector Sahab for search queries and Vidhayak Ji for match scoring.
                </p>
              </div>
              <div className="flex items-center gap-3">
                {savedMsg && (
                  <span className="text-[12px] font-medium text-[#1E7A44]">{savedMsg}</span>
                )}
                <button
                  type="submit"
                  disabled={saving}
                  className="rounded-[8px] bg-[#E6A82E] px-4 py-1.5 text-[12.5px] font-semibold text-[#1C1917] hover:bg-[#D4961F] disabled:opacity-50"
                >
                  {saving ? "Saving…" : "Save Profile"}
                </button>
              </div>
            </div>

            <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
              <div>
                <label className="mb-1.5 block text-[11.5px] font-medium uppercase tracking-[0.05em] text-[#6B655D]">
                  Full Name
                </label>
                <input
                  type="text"
                  value={profile.full_name}
                  onChange={(e) => patch({ full_name: e.target.value })}
                  className="w-full rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] px-3 py-1.5 text-[13px] text-[#1C1917] focus:border-[#E6A82E] focus:bg-[#FFFFFF] focus:outline-none"
                />
              </div>

              <div>
                <label className="mb-1.5 block text-[11.5px] font-medium uppercase tracking-[0.05em] text-[#6B655D]">
                  Email
                </label>
                <input
                  type="email"
                  value={profile.email}
                  onChange={(e) => patch({ email: e.target.value })}
                  placeholder="you@example.com"
                  className="w-full rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] px-3 py-1.5 text-[13px] text-[#1C1917] focus:border-[#E6A82E] focus:bg-[#FFFFFF] focus:outline-none"
                />
              </div>

              <div>
                <label className="mb-1.5 block text-[11.5px] font-medium uppercase tracking-[0.05em] text-[#6B655D]">
                  Years of Experience
                </label>
                <input
                  type="number"
                  min={0}
                  max={50}
                  step={0.5}
                  value={profile.years_experience}
                  onChange={(e) =>
                    patch({ years_experience: parseFloat(e.target.value) || 0 })
                  }
                  className="w-full rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] px-3 py-1.5 font-mono text-[13px] text-[#1C1917] focus:border-[#E6A82E] focus:bg-[#FFFFFF] focus:outline-none"
                />
              </div>
            </div>

            <IndustryInput
              value={profile.industry || ""}
              onChange={(industry) => patch({ industry })}
              labelClassName="mb-1.5 block text-[11.5px] font-medium uppercase tracking-[0.05em] text-[#6B655D]"
              inputClassName="w-full rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] px-3 py-1.5 text-[13px] text-[#1C1917] focus:border-[#E6A82E] focus:bg-[#FFFFFF] focus:outline-none"
            />

            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              <TagInput
                label="Target Roles"
                values={profile.target_roles}
                onChange={(target_roles) => patch({ target_roles })}
                suggestions={ROLE_SUGGESTIONS}
                quickPicks={roleQuickPicksFor(profile.industry)}
                resumeSuggestions={resumeSuggested.roles}
                placeholder="Type any role and press Enter (e.g. Paint Artist, AI Engineer)…"
              />
              <TagInput
                label="Core Skills"
                values={profile.core_skills}
                onChange={(core_skills) => patch({ core_skills })}
                suggestions={SKILL_SUGGESTIONS}
                quickPicks={SKILL_QUICK_PICKS}
                resumeSuggestions={resumeSuggested.skills}
                placeholder="Type a skill (e.g. Python, Figma, FastAPI)…"
              />
              <TagInput
                label="Preferred Locations"
                values={profile.preferred_locations}
                onChange={(preferred_locations) => patch({ preferred_locations })}
                suggestions={LOCATION_SUGGESTIONS}
                quickPicks={LOCATION_QUICK_PICKS}
                suggestionAliases={LOCATION_ALIASES}
                presets={LOCATION_PRESETS}
                placeholder="Bhubaneswar (BBSR), Bengaluru, Remote…"
              />
              <TagInput
                label="Excluded Keywords"
                values={profile.excluded_keywords}
                onChange={(excluded_keywords) => patch({ excluded_keywords })}
                suggestions={EXCLUDED_KEYWORD_SUGGESTIONS}
                quickPicks={EXCLUDED_KEYWORD_QUICK_PICKS}
                placeholder="unpaid, commission only…"
              />
            </div>

            <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
              <div>
                <div className="mb-1.5 text-[11.5px] font-medium uppercase tracking-[0.05em] text-[#6B655D]">
                  Hunt For
                </div>
                <div className="flex flex-wrap gap-3 rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] px-3 py-2">
                  {ALL_OPPORTUNITY_TYPES.map((opt) => {
                    const current = profile.opportunity_types ?? ["job", "internship"];
                    return (
                      <label
                        key={opt.id}
                        className="inline-flex cursor-pointer items-center gap-2 text-[13px] text-[#1C1917]"
                      >
                        <input
                          type="checkbox"
                          checked={current.includes(opt.id)}
                          onChange={() => toggleOpportunityType(opt.id)}
                          className="h-4 w-4 accent-[#E6A82E]"
                        />
                        <span>{opt.label}</span>
                      </label>
                    );
                  })}
                </div>
              </div>

              <div>
                <div className="mb-1.5 text-[11.5px] font-medium uppercase tracking-[0.05em] text-[#6B655D]">
                  Work Modes
                </div>
                <div className="flex flex-wrap gap-3 rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] px-3 py-2">
                  {ALL_WORK_MODES.map((mode) => (
                    <label
                      key={mode}
                      className="inline-flex cursor-pointer items-center gap-2 text-[13px] text-[#1C1917]"
                    >
                      <input
                        type="checkbox"
                        checked={profile.work_modes.includes(mode)}
                        onChange={() => toggleWorkMode(mode)}
                        className="h-4 w-4 accent-[#E6A82E]"
                      />
                      <span>{mode}</span>
                    </label>
                  ))}
                </div>
              </div>

              <div>
                <label className="mb-1.5 block text-[11.5px] font-medium uppercase tracking-[0.05em] text-[#6B655D]">
                  Salary Expectation
                </label>
                <input
                  type="text"
                  value={profile.salary_expectation}
                  onChange={(e) => patch({ salary_expectation: e.target.value })}
                  placeholder="e.g. 24–35 LPA or $120k+"
                  className="w-full rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] px-3 py-1.5 text-[13px] text-[#1C1917] placeholder:text-[#9A9389] focus:border-[#E6A82E] focus:bg-[#FFFFFF] focus:outline-none"
                />
              </div>
            </div>

            <div>
              <label className="mb-1.5 block text-[11.5px] font-medium uppercase tracking-[0.05em] text-[#6B655D]">
                PA Sir Memory Notes
              </label>
              <textarea
                rows={4}
                value={profile.memory_notes}
                onChange={(e) => patch({ memory_notes: e.target.value })}
                placeholder="Writing tone, visa status, notice period, portfolio links, or achievements PA Sir should always remember…"
                className="w-full rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] p-3 text-[13px] leading-relaxed text-[#1C1917] placeholder:text-[#9A9389] focus:border-[#E6A82E] focus:bg-[#FFFFFF] focus:outline-none"
              />
            </div>
          </form>

          <WatchlistManager />
        </>
      )}
    </div>
  );
}
