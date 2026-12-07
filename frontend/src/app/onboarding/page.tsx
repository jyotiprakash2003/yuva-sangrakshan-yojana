"use client";

import React, { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import {
  ArrowLeft,
  ArrowRight,
  CalendarClock,
  Check,
  CheckCircle2,
  Loader2,
  Moon,
  Sparkles,
  Sun,
} from "lucide-react";
import { api } from "@/lib/api";
import { useOffice } from "@/lib/office-context";
import type { UserProfile } from "@/lib/types";
import { AgentAvatar } from "@/components/agents/AgentAvatar";
import { ResumeUploadCard } from "@/components/profile/ResumeUploadCard";
import { TagInput } from "@/components/profile/TagInput";

const WORK_MODE_OPTIONS = ["Remote", "Hybrid", "Onsite"];

export default function OnboardingPage() {
  const router = useRouter();
  const { theme, toggleTheme, authUser, authLoading, harnessStatus, completeOnboarding } = useOffice();

  const [step, setStep] = useState<1 | 2 | 3>(1);
  const [loadingProfile, setLoadingProfile] = useState(true);
  const [saving, setSaving] = useState(false);
  const [taskRegistering, setTaskRegistering] = useState(false);
  const [taskRegistered, setTaskRegistered] = useState(false);
  const [taskStatusMsg, setTaskStatusMsg] = useState<{
    ok: boolean;
    text: string;
  } | null>(null);
  const [error, setError] = useState<string | null>(null);

  const [profile, setProfile] = useState<UserProfile>({
    id: 1,
    full_name: "",
    email: "",
    years_experience: 0,
    target_roles: ["Software Engineer", "Full Stack Engineer"],
    core_skills: ["Python", "TypeScript", "React"],
    preferred_locations: ["Bengaluru", "Remote", "India"],
    work_modes: ["Remote", "Hybrid", "Onsite"],
    salary_expectation: "",
    excluded_keywords: ["unpaid", "commission only"],
    resume_filename: "",
    resume_text: "",
    memory_notes: "",
    updated_at: "",
  });

  useEffect(() => {
    if (!authLoading && !authUser) {
      router.replace("/welcome");
    }
  }, [authLoading, authUser, router]);

  useEffect(() => {
    if (!authUser) return;
    let mounted = true;
    api
      .getProfile()
      .then((p) => {
        if (!mounted) return;
        const cleanName =
          p.full_name && p.full_name.toLowerCase() !== "director"
            ? p.full_name
            : authUser?.full_name || "";
        setProfile({
          ...p,
          full_name: cleanName,
          email: p.email || authUser?.email || "",
        });
      })
      .catch(() => {
        // ignore
      })
      .finally(() => {
        if (mounted) setLoadingProfile(false);
      });
    return () => {
      mounted = false;
    };
  }, [authUser]);

  // Probe existing 8:00 AM Windows Task status when entering Step 3
  useEffect(() => {
    if (step !== 3 || !authUser) return;
    let mounted = true;
    api
      .getTaskStatus()
      .then((st) => {
        if (!mounted) return;
        setTaskRegistered(Boolean(st.registered));
        if (st.registered) {
          setTaskStatusMsg({
            ok: true,
            text: `8:00 AM Windows Task is already registered (${st.state || "Ready"}).`,
          });
        }
      })
      .catch(() => {
        // Ignore probe errors silently until user clicks register
      });
    return () => {
      mounted = false;
    };
  }, [step, authUser]);

  const toggleWorkMode = (mode: string) => {
    setProfile((prev) => {
      const exists = prev.work_modes.includes(mode);
      const next = exists
        ? prev.work_modes.filter((m) => m !== mode)
        : [...prev.work_modes, mode];
      return { ...prev, work_modes: next };
    });
  };

  const saveProfileDraft = async () => {
    setError(null);
    setSaving(true);
    try {
      const updated = await api.updateProfile({
        full_name: profile.full_name,
        email: profile.email,
        years_experience: profile.years_experience,
        target_roles: profile.target_roles,
        core_skills: profile.core_skills,
        preferred_locations: profile.preferred_locations,
        work_modes: profile.work_modes,
        salary_expectation: profile.salary_expectation,
        excluded_keywords: profile.excluded_keywords,
        resume_text: profile.resume_text,
        memory_notes: profile.memory_notes,
      });
      setProfile(updated);
      return true;
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save profile");
      return false;
    } finally {
      setSaving(false);
    }
  };

  const handleNext = async () => {
    const ok = await saveProfileDraft();
    if (!ok) return;
    if (step === 1) setStep(2);
    else if (step === 2) setStep(3);
  };

  const handleFinish = async () => {
    setError(null);
    setSaving(true);
    try {
      await api.updateProfile({
        full_name: profile.full_name,
        email: profile.email,
        years_experience: profile.years_experience,
        target_roles: profile.target_roles,
        core_skills: profile.core_skills,
        preferred_locations: profile.preferred_locations,
        work_modes: profile.work_modes,
        salary_expectation: profile.salary_expectation,
        excluded_keywords: profile.excluded_keywords,
        resume_text: profile.resume_text,
        memory_notes: profile.memory_notes,
      });
      await completeOnboarding();
      router.replace("/");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to complete setup");
    } finally {
      setSaving(false);
    }
  };

  const handleSkip = async () => {
    setError(null);
    setSaving(true);
    try {
      await completeOnboarding();
      router.replace("/");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to skip onboarding");
    } finally {
      setSaving(false);
    }
  };

  const handleRegister8am = async () => {
    setTaskRegistering(true);
    setTaskStatusMsg(null);
    try {
      const st = await api.registerTask("08:00");
      setTaskRegistered(Boolean(st.registered));
      setTaskStatusMsg({
        ok: Boolean(st.registered),
        text: st.registered
          ? "8:00 AM Windows Task registered cleanly."
          : `Task not registered (${st.state || "Unknown"}).`,
      });
    } catch (err) {
      setTaskStatusMsg({
        ok: false,
        text: err instanceof Error ? err.message : "Could not register task",
      });
    } finally {
      setTaskRegistering(false);
    }
  };

  if (authLoading || loadingProfile) {
    return (
      <div className="min-h-screen bg-[#F5F3EE] flex items-center justify-center">
        <div className="flex items-center gap-2.5 text-[13px] text-[#6B655D]">
          <Loader2 className="w-4 h-4 animate-spin text-[#9A6300]" />
          <span>Preparing your guided setup...</span>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-[#F5F3EE] text-[#1C1917] px-5 py-8">
      <div className="mx-auto max-w-[760px] space-y-6">
        {/* Header */}
        <div className="flex items-center justify-between gap-4 pb-4 border-b border-[#E3DFD6]">
          <div className="flex items-center gap-2.5">
            <AgentAvatar agentId="ysy_logo" size="sm" />
            <div>
              <h1 className="text-[16px] font-semibold text-[#1C1917]">
                Welcome{profile.full_name ? `, ${profile.full_name}` : ""} — Guided Office Setup
              </h1>
              <p className="text-[12px] text-[#6B655D]">
                Step {step} of 3 · You can update anything later under Profile &amp; Memory
              </p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={toggleTheme}
              className="p-1.5 rounded-[7px] border border-[#E3DFD6] bg-[#FFFFFF] hover:bg-[#EFECE5] text-[#6B655D] hover:text-[#1C1917] transition-colors cursor-pointer"
              title={theme === "dark" ? "Switch to Light Mode" : "Switch to Dark Mode"}
              aria-label={theme === "dark" ? "Switch to Light Mode" : "Switch to Dark Mode"}
            >
              {theme === "dark" ? (
                <Sun className="w-3.5 h-3.5 text-[#E6A82E]" />
              ) : (
                <Moon className="w-3.5 h-3.5" />
              )}
            </button>
            <button
              type="button"
              onClick={() => void handleSkip()}
              disabled={saving}
              className="text-[12px] font-medium text-[#6B655D] hover:text-[#1C1917] px-2.5 py-1.5 rounded-[7px] hover:bg-[#EFECE5] disabled:opacity-60 cursor-pointer"
            >
              Skip for now
            </button>
          </div>
        </div>

        {/* Step Indicator */}
        <div className="grid grid-cols-3 gap-2">
          {(
            [
              { num: 1, title: "1. About You & Resume" },
              { num: 2, title: "2. Roles & Locations" },
              { num: 3, title: "3. Office & 8 AM Hunt" },
            ] as const
          ).map((s) => {
            const active = step === s.num;
            const done = step > s.num;
            return (
              <button
                key={s.num}
                type="button"
                disabled={!done}
                onClick={() => {
                  if (done) setStep(s.num);
                }}
                className={`rounded-[8px] border px-3 py-2 text-[12px] font-medium flex items-center gap-2 text-left transition-colors ${
                  active
                    ? "bg-[#FDF6E3] border-[#E6A82E] text-[#1C1917]"
                    : done
                    ? "bg-[#EAF6EE] border-[#C9E8D4] text-[#1E7A44] hover:bg-[#DFF0E5] cursor-pointer"
                    : "bg-[#FFFFFF] border-[#E3DFD6] text-[#6B655D] cursor-default"
                }`}
              >
                {done ? <Check className="w-3.5 h-3.5 shrink-0" /> : null}
                <span className="truncate">{s.title}</span>
              </button>
            );
          })}
        </div>

        {error && (
          <div className="rounded-[8px] border border-[#F6C8C5] bg-[#FDECEC] px-3.5 py-2.5 text-[12.5px] text-[#B42318]">
            {error}
          </div>
        )}

        {/* Step 1: About You & Resume */}
        {step === 1 && (
          <div className="space-y-4">
            <div className="rounded-[10px] border border-[#E3DFD6] bg-[#FFFFFF] p-5 space-y-4">
              <div>
                <h2 className="text-[15px] font-semibold text-[#1C1917]">
                  Tell your office who you are
                </h2>
                <p className="text-[12.5px] text-[#6B655D]">
                  PA Sir uses your real details and resume so every cover letter and fit check stays 100% truthful.
                </p>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-[11px] font-semibold uppercase tracking-wide text-[#6B655D] mb-1">
                    Your Name
                  </label>
                  <input
                    type="text"
                    value={profile.full_name}
                    onChange={(e) =>
                      setProfile((prev) => ({ ...prev, full_name: e.target.value }))
                    }
                    placeholder="e.g. Rohan Verma"
                    className="w-full rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] px-3 py-2 text-[13px] text-[#1C1917] focus:outline-none focus:border-[#E6A82E]"
                  />
                </div>
                <div>
                  <label className="block text-[11px] font-semibold uppercase tracking-wide text-[#6B655D] mb-1">
                    Years of Experience
                  </label>
                  <input
                    type="number"
                    min={0}
                    max={45}
                    step={0.5}
                    value={profile.years_experience}
                    onChange={(e) =>
                      setProfile((prev) => ({
                        ...prev,
                        years_experience: Number(e.target.value) || 0,
                      }))
                    }
                    className="w-full rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] px-3 py-2 text-[13px] font-mono text-[#1C1917] focus:outline-none focus:border-[#E6A82E]"
                  />
                </div>
              </div>
            </div>

            <ResumeUploadCard
              resumeFilename={profile.resume_filename}
              resumeText={profile.resume_text}
              onResumeTextChange={(text) =>
                setProfile((prev) => ({ ...prev, resume_text: text }))
              }
              onUploaded={(updated) =>
                setProfile((prev) => ({
                  ...prev,
                  resume_filename: updated.resume_filename,
                  resume_text: updated.resume_text,
                }))
              }
            />
          </div>
        )}

        {/* Step 2: Roles, Skills, Locations */}
        {step === 2 && (
          <div className="rounded-[10px] border border-[#E3DFD6] bg-[#FFFFFF] p-5 space-y-4">
            <div>
              <h2 className="text-[15px] font-semibold text-[#1C1917]">
                What jobs should Collector Sahab hunt for?
              </h2>
              <p className="text-[12.5px] text-[#6B655D]">
                Press Enter after each tag. Vidhayak Ji uses these to score and shortlist roles every morning.
              </p>
            </div>

            <TagInput
              label="Target Roles"
              values={profile.target_roles}
              onChange={(vals) =>
                setProfile((prev) => ({ ...prev, target_roles: vals }))
              }
              placeholder="Add role (e.g. Backend Engineer) and press Enter"
            />

            <TagInput
              label="Core Skills"
              values={profile.core_skills}
              onChange={(vals) =>
                setProfile((prev) => ({ ...prev, core_skills: vals }))
              }
              placeholder="Add skill (e.g. Python, SQL, React) and press Enter"
            />

            <TagInput
              label="Preferred Locations"
              values={profile.preferred_locations}
              onChange={(vals) =>
                setProfile((prev) => ({ ...prev, preferred_locations: vals }))
              }
              placeholder="Add city or Remote and press Enter"
            />

            <div>
              <label className="block text-[11px] font-semibold uppercase tracking-wide text-[#6B655D] mb-1.5">
                Preferred Work Modes
              </label>
              <div className="flex flex-wrap gap-2">
                {WORK_MODE_OPTIONS.map((wm) => {
                  const checked = profile.work_modes.includes(wm);
                  return (
                    <button
                      key={wm}
                      type="button"
                      onClick={() => toggleWorkMode(wm)}
                      className={`px-3 py-1.5 rounded-[7px] text-[12.5px] font-medium border cursor-pointer ${
                        checked
                          ? "bg-[#FDF6E3] border-[#E6A82E] text-[#1C1917]"
                          : "bg-[#FAF9F5] border-[#E3DFD6] text-[#6B655D]"
                      }`}
                    >
                      {wm}
                    </button>
                  );
                })}
              </div>
            </div>
          </div>
        )}

        {/* Step 3: CLI Readiness & 8:00 AM Schedule */}
        {step === 3 && (
          <div className="space-y-4">
            <div className="rounded-[10px] border border-[#E3DFD6] bg-[#FFFFFF] p-5 space-y-3">
              <div className="flex items-center gap-2">
                <Sparkles className="w-4 h-4 text-[#9A6300]" />
                <h2 className="text-[15px] font-semibold text-[#1C1917]">
                  Local AI CLI Status
                </h2>
              </div>
              <p className="text-[12.5px] text-[#6B655D]">
                Your 3 office helpers can use your local AI CLIs (<code className="font-mono">agy</code> / <code className="font-mono">claude</code>) OR your own Gemini / OpenAI / Anthropic API key configured under Settings.
              </p>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-1">
                <div className="rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] p-3 flex items-center justify-between">
                  <div>
                    <div className="text-[13px] font-semibold text-[#1C1917]">
                      Antigravity CLI (agy)
                    </div>
                    <div className="text-[11.5px] font-mono text-[#6B655D]">
                      {harnessStatus?.antigravity.installed
                        ? harnessStatus.antigravity.version || "Installed"
                        : "Not detected"}
                    </div>
                  </div>
                  <span
                    className={`px-2 py-0.5 rounded-full text-[11px] font-medium ${
                      harnessStatus?.antigravity.installed
                        ? "bg-[#EAF6EE] text-[#1E7A44]"
                        : "bg-[#F1EFEA] text-[#78716C]"
                    }`}
                  >
                    {harnessStatus?.antigravity.installed ? "Ready" : "Offline"}
                  </span>
                </div>

                <div className="rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] p-3 flex items-center justify-between">
                  <div>
                    <div className="text-[13px] font-semibold text-[#1C1917]">
                      Claude Code (claude)
                    </div>
                    <div className="text-[11.5px] font-mono text-[#6B655D]">
                      {harnessStatus?.claude_code.installed
                        ? harnessStatus.claude_code.version || "Installed"
                        : "Not detected"}
                    </div>
                  </div>
                  <span
                    className={`px-2 py-0.5 rounded-full text-[11px] font-medium ${
                      harnessStatus?.claude_code.installed
                        ? "bg-[#EAF6EE] text-[#1E7A44]"
                        : "bg-[#F1EFEA] text-[#78716C]"
                    }`}
                  >
                    {harnessStatus?.claude_code.installed ? "Ready" : "Offline"}
                  </span>
                </div>
              </div>
            </div>

            <div className="rounded-[10px] border border-[#E3DFD6] bg-[#FFFFFF] p-5 space-y-3">
              <div className="flex items-center justify-between gap-3">
                <div>
                  <div className="flex items-center gap-2">
                    <CalendarClock className="w-4 h-4 text-[#9A6300]" />
                    <h2 className="text-[15px] font-semibold text-[#1C1917]">
                      Daily 8:00 AM Morning Hunt (Optional)
                    </h2>
                  </div>
                  <p className="text-[12.5px] text-[#6B655D] mt-0.5">
                    Register a Windows scheduled task so fresh jobs are already collected &amp; ranked by 8:00 AM every morning.
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => void handleRegister8am()}
                  disabled={taskRegistering}
                  className="shrink-0 inline-flex items-center gap-1.5 rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] hover:bg-[#EFECE5] text-[#1C1917] font-medium text-[12.5px] px-3 py-2 disabled:opacity-60 cursor-pointer"
                >
                  {taskRegistering ? (
                    <Loader2 className="w-3.5 h-3.5 animate-spin" />
                  ) : (
                    <CheckCircle2 className="w-3.5 h-3.5 text-[#1E7A44]" />
                  )}
                  <span>
                    {taskRegistered
                      ? "Re-register 8:00 AM Task"
                      : "Register 8:00 AM Task"}
                  </span>
                </button>
              </div>
              {taskStatusMsg && (
                <div
                  className={`text-[12px] rounded-[7px] px-3 py-1.5 border ${
                    taskStatusMsg.ok
                      ? "text-[#1E7A44] bg-[#EAF6EE] border-[#C9E8D4]"
                      : "text-[#B42318] bg-[#FDECEC] border-[#F6C8C5]"
                  }`}
                >
                  {taskStatusMsg.text}
                </div>
              )}
            </div>
          </div>
        )}

        {/* Footer navigation */}
        <div className="flex items-center justify-between pt-2">
          {step > 1 ? (
            <button
              type="button"
              onClick={() => setStep((s) => (s === 3 ? 2 : 1))}
              className="inline-flex items-center gap-1.5 rounded-[8px] border border-[#E3DFD6] bg-[#FFFFFF] hover:bg-[#EFECE5] text-[#1C1917] font-medium text-[13px] px-4 py-2 cursor-pointer"
            >
              <ArrowLeft className="w-4 h-4" />
              <span>Back</span>
            </button>
          ) : (
            <div />
          )}

          {step < 3 ? (
            <button
              type="button"
              disabled={saving}
              onClick={() => void handleNext()}
              className="inline-flex items-center gap-1.5 rounded-[8px] bg-[#E6A82E] hover:bg-[#D4961F] text-[#1C1917] font-semibold text-[13px] px-5 py-2 border border-[#D4961F] disabled:opacity-60 cursor-pointer"
            >
              {saving ? (
                <Loader2 className="w-4 h-4 animate-spin" />
              ) : (
                <>
                  <span>Save &amp; Continue</span>
                  <ArrowRight className="w-4 h-4" />
                </>
              )}
            </button>
          ) : (
            <button
              type="button"
              disabled={saving}
              onClick={() => void handleFinish()}
              className="inline-flex items-center gap-1.5 rounded-[8px] bg-[#E6A82E] hover:bg-[#D4961F] text-[#1C1917] font-semibold text-[13px] px-5 py-2 border border-[#D4961F] disabled:opacity-60 cursor-pointer"
            >
              {saving ? (
                <Loader2 className="w-4 h-4 animate-spin" />
              ) : (
                <>
                  <span>Enter My Office</span>
                  <ArrowRight className="w-4 h-4" />
                </>
              )}
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
