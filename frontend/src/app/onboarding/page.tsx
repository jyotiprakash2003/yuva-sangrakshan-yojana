"use client";

import React, { useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import {
  ArrowLeft,
  ArrowRight,
  CalendarClock,
  Check,
  CheckCircle2,
  KeyRound,
  Loader2,
  Moon,
  RefreshCw,
  Sparkles,
  Sun,
} from "lucide-react";
import { api } from "@/lib/api";
import { formatScheduleTime } from "@/lib/format";
import { useOffice } from "@/lib/office-context";
import { usePlatformInfo } from "@/lib/platform";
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
import type { BackgroundAutomationStatus, SecretsStatus, UserProfile } from "@/lib/types";
import { AgentAvatar } from "@/components/agents/AgentAvatar";
import { IndustryInput } from "@/components/profile/IndustryInput";
import { ResumeUploadCard } from "@/components/profile/ResumeUploadCard";
import { TagInput } from "@/components/profile/TagInput";
import { CliInstallGuideModal } from "@/components/settings/CliInstallGuideModal";

const WORK_MODE_OPTIONS = ["Remote", "Hybrid", "Onsite"];
const OPPORTUNITY_TYPE_OPTIONS = [
  { id: "job", label: "Full-Time Jobs" },
  { id: "internship", label: "Internships" },
] as const;

export default function OnboardingPage() {
  const router = useRouter();
  // v6 mac: OS-aware copy (Windows text unchanged)
  const plat = usePlatformInfo();
  const isMac = plat.platform === "macos";
  const {
    theme,
    toggleTheme,
    authUser,
    authLoading,
    harnessStatus,
    refreshHarness,
    refreshProfile,
    refreshSummary,
    completeOnboarding,
  } = useOffice();

  const [step, setStep] = useState<1 | 2 | 3>(1);
  const [loadingProfile, setLoadingProfile] = useState(true);
  const [saving, setSaving] = useState(false);
  const [taskRegistering, setTaskRegistering] = useState(false);
  const [taskRegistered, setTaskRegistered] = useState(false);
  const [huntTime, setHuntTime] = useState("08:00");
  const [taskStatusMsg, setTaskStatusMsg] = useState<{
    ok: boolean;
    text: string;
  } | null>(null);
  const [error, setError] = useState<string | null>(null);

  const [secretsStatus, setSecretsStatus] = useState<SecretsStatus | null>(null);
  const [apiProvider, setApiProvider] = useState<"gemini_api" | "openai_api" | "anthropic_api">(
    "gemini_api"
  );
  const [apiKeyInput, setApiKeyInput] = useState("");
  const [openaiBaseUrlInput, setOpenaiBaseUrlInput] = useState("https://api.openai.com/v1");
  const [showByokSetup, setShowByokSetup] = useState(false);
  const [redetectingClis, setRedetectingClis] = useState(false);
  const [connectingByok, setConnectingByok] = useState(false);
  const [byokMsg, setByokMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const [cliGuideOpen, setCliGuideOpen] = useState(false);
  const [bgStatus, setBgStatus] = useState<BackgroundAutomationStatus | null>(null);
  const [bgSaving, setBgSaving] = useState(false);
  const [takeWalkthrough, setTakeWalkthrough] = useState(true);

  const [profile, setProfile] = useState<UserProfile>({
    id: 1,
    full_name: "",
    email: "",
    years_experience: 0,
    target_roles: [],
    industry: "",
    core_skills: [],
    preferred_locations: ["Bengaluru", "Remote", "India"],
    work_modes: ["Remote", "Hybrid", "Onsite"],
    opportunity_types: ["job", "internship"],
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
        const rawP = (p.full_name || "").trim();
        const rawAuth = (authUser?.full_name || "").trim();
        const isGeneric = (v: string) =>
          ["", "director", "job seeker", "you"].includes(v.toLowerCase());
        const cleanName = !isGeneric(rawP) ? rawP : !isGeneric(rawAuth) ? rawAuth : "";
        const rawEmail = (p.email || authUser?.email || "").trim();
        const cleanEmail = rawEmail === "local@ysy.desktop" ? "" : rawEmail;
        setProfile({
          ...p,
          full_name: cleanName,
          email: cleanEmail,
          opportunity_types:
            p.opportunity_types && p.opportunity_types.length > 0
              ? p.opportunity_types
              : ["job", "internship"],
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

  // Probe the saved hunt time, existing Windows Task status & saved secrets when entering Step 3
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
            text: `Daily ${plat.task_label} is already registered (${st.state || "Ready"}).`,
          });
        }
      })
      .catch(() => {
        // Ignore probe errors silently until user clicks register
      });
    api
      .getSecretsStatus()
      .then((sec) => {
        if (!mounted) return;
        setSecretsStatus(sec);
        if (sec.openai_base_url) setOpenaiBaseUrlInput(sec.openai_base_url);
      })
      .catch(() => {
        // Ignore secrets probe failure
      });
    api
      .getBackgroundStatus()
      .then((bg) => {
        if (!mounted) return;
        setBgStatus(bg);
        if (bg.schedule_time) setHuntTime(bg.schedule_time);
      })
      .catch(() => {
        // Ignore background probe failure
      });
    return () => {
      mounted = false;
    };
  }, [step, authUser]);

  const handleRedetectClis = async () => {
    setRedetectingClis(true);
    setByokMsg(null);
    try {
      await refreshHarness(true);
    } catch {
      // ignore
    } finally {
      setRedetectingClis(false);
    }
  };

  // v6 India: Ollama / LM Studio on localhost or the LAN need no API key
  const isLocalBaseUrl = /^https?:\/\/(localhost|127\.|10\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.|\[::1\])/i.test(
    openaiBaseUrlInput.trim(),
  );
  const selectedKeyAlreadySaved =
    (apiProvider === "gemini_api" && Boolean(secretsStatus?.gemini_api_key_set)) ||
    (apiProvider === "openai_api" && (Boolean(secretsStatus?.openai_api_key_set) || isLocalBaseUrl)) ||
    (apiProvider === "anthropic_api" && Boolean(secretsStatus?.anthropic_api_key_set));

  const handleConnectByok = async () => {
    const trimmedKey = apiKeyInput.trim();
    if (!trimmedKey && !selectedKeyAlreadySaved) {
      setByokMsg({
        ok: false,
        text: "Please paste an API key first to connect your 3 office agents.",
      });
      return;
    }
    setConnectingByok(true);
    setByokMsg(null);
    try {
      if (trimmedKey || apiProvider === "openai_api") {
        const secretsPayload: {
          gemini_api_key?: string;
          openai_api_key?: string;
          anthropic_api_key?: string;
          openai_base_url?: string;
        } = {};
        if (apiProvider === "gemini_api" && trimmedKey) {
          secretsPayload.gemini_api_key = trimmedKey;
        } else if (apiProvider === "openai_api") {
          if (trimmedKey) secretsPayload.openai_api_key = trimmedKey;
          secretsPayload.openai_base_url =
            openaiBaseUrlInput.trim() || "https://api.openai.com/v1";
        } else if (apiProvider === "anthropic_api" && trimmedKey) {
          secretsPayload.anthropic_api_key = trimmedKey;
        }
        const updatedSec = await api.updateSecrets(secretsPayload);
        setSecretsStatus(updatedSec);
        setApiKeyInput("");
      }

      await api.switchAllAgentsProvider({ cli_provider: apiProvider });
      await Promise.all([refreshHarness(false), refreshSummary()]);
      const label =
        apiProvider === "gemini_api"
          ? "Gemini API"
          : apiProvider === "openai_api"
          ? "OpenAI / Compatible API"
          : "Anthropic API";
      setByokMsg({
        ok: true,
        text: `Key encrypted locally (DPAPI) and all 3 agents connected to ${label}!`,
      });
    } catch (err) {
      setByokMsg({
        ok: false,
        text: err instanceof Error ? err.message : "Failed to save key and connect agents.",
      });
    } finally {
      setConnectingByok(false);
    }
  };

  const resumeSuggested = useMemo(
    () => extractResumeSuggestions(profile.resume_text),
    [profile.resume_text]
  );

  const toggleWorkMode = (mode: string) => {
    setProfile((prev) => {
      const exists = prev.work_modes.includes(mode);
      const next = exists
        ? prev.work_modes.filter((m) => m !== mode)
        : [...prev.work_modes, mode];
      return { ...prev, work_modes: next };
    });
  };

  const toggleOpportunityType = (kind: "job" | "internship") => {
    setProfile((prev) => {
      const current = prev.opportunity_types?.length
        ? prev.opportunity_types
        : ["job", "internship"];
      const exists = current.includes(kind);
      if (exists && current.length <= 1) {
        return prev; // Keep at least one enabled
      }
      const next = exists ? current.filter((k) => k !== kind) : [...current, kind];
      return { ...prev, opportunity_types: next };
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
      return true;
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save profile");
      return false;
    } finally {
      setSaving(false);
    }
  };

  const handleNext = async () => {
    if (step === 2 && profile.target_roles.length === 0) {
      setError("Add at least one target role. Any job title works: type it and press Enter.");
      return;
    }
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
      await Promise.all([completeOnboarding(), refreshProfile(), refreshSummary()]);
      try {
        if (takeWalkthrough) {
          window.localStorage.setItem("ysy_walkthrough_pending", "1");
        } else {
          window.localStorage.removeItem("ysy_walkthrough_pending");
        }
      } catch {
        // ignore storage errors
      }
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
      await Promise.all([completeOnboarding(), refreshProfile(), refreshSummary()]);
      try {
        if (takeWalkthrough) {
          window.localStorage.setItem("ysy_walkthrough_pending", "1");
        } else {
          window.localStorage.removeItem("ysy_walkthrough_pending");
        }
      } catch {
        // ignore storage errors
      }
      router.replace("/");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to skip onboarding");
    } finally {
      setSaving(false);
    }
  };

  const handleToggleOnboardingBg = async (patch: {
    run_in_background?: boolean;
    start_on_boot?: boolean;
    auto_hunt_enabled?: boolean;
  }) => {
    setBgSaving(true);
    try {
      const updated = await api.updateBackgroundConfig(patch);
      setBgStatus(updated);
    } catch {
      // ignore transiently
    } finally {
      setBgSaving(false);
    }
  };

  const handleSaveHuntTime = async (next: string) => {
    if (!/^([01]\d|2[0-3]):([0-5]\d)$/.test(next)) return;
    try {
      const updated = await api.updateBackgroundConfig({ schedule_time: next });
      setHuntTime(updated.schedule_time || next);
      setBgStatus(updated);
    } catch (err) {
      setTaskStatusMsg({
        ok: false,
        text: err instanceof Error ? err.message : "Could not save hunt time",
      });
    }
  };

  const handleRegisterDailyTask = async () => {
    setTaskRegistering(true);
    setTaskStatusMsg(null);
    try {
      const st = await api.registerTask(huntTime);
      setTaskRegistered(Boolean(st.registered));
      setTaskStatusMsg({
        ok: Boolean(st.registered),
        text: st.registered
          ? `${plat.task_label} registered for ${formatScheduleTime(huntTime)} daily.`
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
                Welcome to Yuva Sangrakshan Yojana{profile.full_name ? `, ${profile.full_name}` : ""}
              </h1>
              <p className="text-[12px] text-[#6B655D]">
                100% local on your PC · Step {step} of 3 · You can update anything later under Profile &amp; Memory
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
              { num: 3, title: "3. Office & Daily Hunt" },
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
                  What should we call you?
                </h2>
                <p className="text-[12.5px] text-[#6B655D]">
                  No account or password needed. Upload your resume below so Step 2 can suggest matching roles &amp; skills automatically.
                </p>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                <div>
                  <label className="block text-[11px] font-semibold uppercase tracking-wide text-[#6B655D] mb-1">
                    What should we call you?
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
                <div>
                  <label className="block text-[11px] font-semibold uppercase tracking-wide text-[#6B655D] mb-1">
                    Email (Optional)
                  </label>
                  <input
                    type="email"
                    value={profile.email}
                    onChange={(e) =>
                      setProfile((prev) => ({ ...prev, email: e.target.value }))
                    }
                    placeholder="For PA cold email sign-offs"
                    className="w-full rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] px-3 py-2 text-[13px] text-[#1C1917] focus:outline-none focus:border-[#E6A82E]"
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
                Pick your field, then type any job title and press Enter, even if it isn&apos;t in the suggestions.
                Vidhayak Ji uses these to score and shortlist roles every morning.
              </p>
            </div>

            <IndustryInput
              value={profile.industry || ""}
              onChange={(industry) => setProfile((prev) => ({ ...prev, industry }))}
            />

            <TagInput
              label="Target Roles"
              values={profile.target_roles}
              onChange={(vals) =>
                setProfile((prev) => ({ ...prev, target_roles: vals }))
              }
              suggestions={ROLE_SUGGESTIONS}
              quickPicks={roleQuickPicksFor(profile.industry)}
              resumeSuggestions={resumeSuggested.roles}
              placeholder="Type any role (e.g. Paint Artist, Staff Nurse, Backend Engineer) and press Enter…"
            />

            <TagInput
              label="Core Skills"
              values={profile.core_skills}
              onChange={(vals) =>
                setProfile((prev) => ({ ...prev, core_skills: vals }))
              }
              suggestions={SKILL_SUGGESTIONS}
              quickPicks={SKILL_QUICK_PICKS}
              resumeSuggestions={resumeSuggested.skills}
              placeholder="Type a skill (e.g. Figma, Python, React) or click suggestions…"
            />

            <TagInput
              label="Preferred Locations"
              values={profile.preferred_locations}
              onChange={(vals) =>
                setProfile((prev) => ({ ...prev, preferred_locations: vals }))
              }
              suggestions={LOCATION_SUGGESTIONS}
              quickPicks={LOCATION_QUICK_PICKS}
              suggestionAliases={LOCATION_ALIASES}
              presets={LOCATION_PRESETS}
              placeholder="Type a city (e.g. BBSR, Bhubaneswar, Bengaluru) or Remote…"
            />

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label className="block text-[11px] font-semibold uppercase tracking-wide text-[#6B655D] mb-1.5">
                  What are you hunting for?
                </label>
                <div className="flex flex-wrap gap-2">
                  {OPPORTUNITY_TYPE_OPTIONS.map((opt) => {
                    const current = profile.opportunity_types ?? ["job", "internship"];
                    const checked = current.includes(opt.id);
                    return (
                      <button
                        key={opt.id}
                        type="button"
                        onClick={() => toggleOpportunityType(opt.id)}
                        className={`px-3 py-1.5 rounded-[7px] text-[12.5px] font-medium border cursor-pointer ${
                          checked
                            ? "bg-[#FDF6E3] border-[#E6A82E] text-[#1C1917]"
                            : "bg-[#FAF9F5] border-[#E3DFD6] text-[#6B655D]"
                        }`}
                      >
                        {checked ? "✓ " : ""}{opt.label}
                      </button>
                    );
                  })}
                </div>
              </div>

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

            <div>
              <label className="block text-[11px] font-semibold uppercase tracking-wide text-[#6B655D] mb-1.5">
                Salary / Stipend Expectation (Optional)
              </label>
              <input
                type="text"
                value={profile.salary_expectation}
                onChange={(e) =>
                  setProfile((prev) => ({ ...prev, salary_expectation: e.target.value }))
                }
                placeholder="e.g. 18–30 LPA, ₹25k/mo stipend, or $100k+"
                className="w-full rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] px-3 py-1.5 text-[13px] text-[#1C1917] placeholder:text-[#9A9389] focus:outline-none focus:border-[#E6A82E]"
              />
            </div>

            <TagInput
              label="Excluded Keywords (Optional)"
              values={profile.excluded_keywords}
              onChange={(vals) =>
                setProfile((prev) => ({ ...prev, excluded_keywords: vals }))
              }
              suggestions={EXCLUDED_KEYWORD_SUGGESTIONS}
              quickPicks={EXCLUDED_KEYWORD_QUICK_PICKS}
              placeholder="Roles or terms to skip (e.g. unpaid, night shift)…"
            />
          </div>
        )}

        {/* Step 3: CLI Readiness, Quick BYOK API Setup & daily hunt schedule */}
        {step === 3 && (() => {
          const anyCliReady = Boolean(
            harnessStatus?.antigravity.installed || harnessStatus?.claude_code.installed
          );
          const byokExpanded = !anyCliReady || showByokSetup;

          return (
          <div className="space-y-4">
            <div className="rounded-[10px] border border-[#E3DFD6] bg-[#FFFFFF] p-5 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <Sparkles className="w-4 h-4 text-[#9A6300]" />
                  <h2 className="text-[15px] font-semibold text-[#1C1917]">
                    Local AI CLI Status
                  </h2>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <button
                    type="button"
                    onClick={() => setCliGuideOpen(true)}
                    className="inline-flex items-center gap-1.5 rounded-[7px] border border-[#EED9A4] bg-[#FDF6E3] hover:bg-[#FAF0D1] px-2.5 py-1 text-[12px] font-semibold text-[#9A6300] cursor-pointer"
                  >
                    <span>How to install CLIs?</span>
                  </button>
                  <button
                    type="button"
                    onClick={() => void handleRedetectClis()}
                    disabled={redetectingClis}
                    className="inline-flex items-center gap-1.5 rounded-[7px] border border-[#E3DFD6] bg-[#FAF9F5] hover:bg-[#EFECE5] px-2.5 py-1 text-[12px] font-medium text-[#1C1917] disabled:opacity-60 cursor-pointer"
                  >
                    <RefreshCw className={`w-3.5 h-3.5 ${redetectingClis ? "animate-spin" : ""}`} />
                    <span>{redetectingClis ? "Checking..." : "Re-detect CLIs"}</span>
                  </button>
                </div>
              </div>
              <p className="text-[12.5px] text-[#6B655D]">
                Your 3 office helpers can use local AI CLIs (<code className="font-mono">agy</code> / <code className="font-mono">claude</code>) OR your own Gemini / OpenAI / Anthropic API key encrypted on this {isMac ? "Mac (Keychain)" : "Windows PC"}.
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

            {/* Quick BYOK API Key Setup */}
            <div className="rounded-[10px] border border-[#E3DFD6] bg-[#FFFFFF] p-5 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <KeyRound className="w-4 h-4 text-[#9A6300]" />
                  <div>
                    <h2 className="text-[15px] font-semibold text-[#1C1917]">
                      Quick API Key Setup (No CLI Needed)
                    </h2>
                    <p className="text-[12px] text-[#6B655D]">
                      {!anyCliReady
                        ? "No local CLI detected — paste a Gemini, OpenAI, or Anthropic key below to activate your 3 office agents right away."
                        : "Prefer using an API key instead of a local CLI? Save one below and connect all 3 agents in one click."}
                    </p>
                  </div>
                </div>
                {anyCliReady && (
                  <button
                    type="button"
                    onClick={() => setShowByokSetup((v) => !v)}
                    className="rounded-[7px] border border-[#E3DFD6] bg-[#FAF9F5] hover:bg-[#EFECE5] px-2.5 py-1 text-[12px] font-medium text-[#1C1917] cursor-pointer"
                  >
                    {byokExpanded ? "Hide" : "Use API Key Instead"}
                  </button>
                )}
              </div>

              {byokExpanded && (
                <div className="space-y-3 pt-1 border-t border-[#ECE8E0]">
                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-2 pt-2">
                    {(
                      [
                        {
                          id: "gemini_api" as const,
                          label: "Gemini API (Free tier)",
                          saved: Boolean(secretsStatus?.gemini_api_key_set),
                        },
                        {
                          id: "openai_api" as const,
                          label: "OpenAI / OpenRouter",
                          saved: Boolean(secretsStatus?.openai_api_key_set),
                        },
                        {
                          id: "anthropic_api" as const,
                          label: "Anthropic",
                          saved: Boolean(secretsStatus?.anthropic_api_key_set),
                        },
                      ] as const
                    ).map((opt) => {
                      const active = apiProvider === opt.id;
                      return (
                        <button
                          key={opt.id}
                          type="button"
                          onClick={() => {
                            setApiProvider(opt.id);
                            setByokMsg(null);
                          }}
                          className={`rounded-[8px] border px-3 py-2 text-left text-[12px] font-medium transition-colors cursor-pointer ${
                            active
                              ? "bg-[#FDF6E3] border-[#E6A82E] text-[#1C1917]"
                              : "bg-[#FAF9F5] border-[#E3DFD6] text-[#6B655D] hover:text-[#1C1917]"
                          }`}
                        >
                          <div className="flex items-center justify-between gap-1">
                            <span>{opt.label}</span>
                            {opt.saved && (
                              <span className="rounded-full bg-[#EAF6EE] px-1.5 py-0.5 text-[10px] font-semibold text-[#1E7A44]">
                                Saved
                              </span>
                            )}
                          </div>
                        </button>
                      );
                    })}
                  </div>

                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    <div className={apiProvider === "openai_api" ? "" : "sm:col-span-2"}>
                      <label className="block text-[11px] font-semibold uppercase tracking-wide text-[#6B655D] mb-1">
                        {apiProvider === "gemini_api"
                          ? "Gemini API Key"
                          : apiProvider === "openai_api"
                          ? "OpenAI / OpenRouter API Key (blank for Ollama)"
                          : "Anthropic API Key"}
                      </label>
                      <input
                        type="password"
                        value={apiKeyInput}
                        onChange={(e) => setApiKeyInput(e.target.value)}
                        placeholder={
                          selectedKeyAlreadySaved
                            ? "•••••••••••• (already saved — leave blank to reuse)"
                            : apiProvider === "gemini_api"
                            ? "AIza..."
                            : apiProvider === "openai_api"
                            ? "sk-..."
                            : "sk-ant-..."
                        }
                        className="w-full rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] px-3 py-2 font-mono text-[12.5px] text-[#1C1917] focus:outline-none focus:border-[#E6A82E]"
                      />
                    </div>

                    {apiProvider === "openai_api" && (
                      <div>
                        <label className="block text-[11px] font-semibold uppercase tracking-wide text-[#6B655D] mb-1">
                          OpenAI-Compatible Base URL
                        </label>
                        <input
                          type="url"
                          value={openaiBaseUrlInput}
                          onChange={(e) => setOpenaiBaseUrlInput(e.target.value)}
                          placeholder="https://api.openai.com/v1"
                          className="w-full rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] px-3 py-2 font-mono text-[12.5px] text-[#1C1917] focus:outline-none focus:border-[#E6A82E]"
                        />
                        <p className="mt-1 text-[11px] text-[#6B655D]">
                          Ollama: <code className="font-mono">http://localhost:11434/v1</code> · LM Studio:{" "}
                          <code className="font-mono">http://localhost:1234/v1</code> (no key needed).
                        </p>
                      </div>
                    )}
                  </div>

                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <button
                      type="button"
                      onClick={() => void handleConnectByok()}
                      disabled={connectingByok}
                      className="inline-flex items-center gap-1.5 rounded-[8px] bg-[#E6A82E] hover:bg-[#D4961F] text-[#1C1917] font-semibold text-[12.5px] px-4 py-2 border border-[#D4961F] disabled:opacity-60 cursor-pointer"
                    >
                      {connectingByok ? (
                        <Loader2 className="w-3.5 h-3.5 animate-spin" />
                      ) : (
                        <KeyRound className="w-3.5 h-3.5" />
                      )}
                      <span>
                        {!apiKeyInput.trim() && selectedKeyAlreadySaved
                          ? "Connect All 3 Agents to Saved Key"
                          : "Save Key & Connect All 3 Agents"}
                      </span>
                    </button>
                    <p className="text-[11.5px] text-[#6B655D]">
                      Install Antigravity CLI or Claude Code later? Switch all 3 agents to CLIs in one click under{" "}
                      <span className="font-medium text-[#1C1917]">Settings</span>.
                    </p>
                  </div>

                  {byokMsg && (
                    <div
                      className={`text-[12px] rounded-[7px] px-3 py-1.5 border ${
                        byokMsg.ok
                          ? "text-[#1E7A44] bg-[#EAF6EE] border-[#C9E8D4]"
                          : "text-[#B42318] bg-[#FDECEC] border-[#F6C8C5]"
                      }`}
                    >
                      {byokMsg.text}
                    </div>
                  )}
                </div>
              )}
            </div>

            <div className="rounded-[10px] border border-[#E3DFD6] bg-[#FFFFFF] p-5 space-y-3">
              <div className="flex items-center justify-between gap-3">
                <div>
                  <div className="flex items-center gap-2">
                    <CalendarClock className="w-4 h-4 text-[#9A6300]" />
                    <h2 className="text-[15px] font-semibold text-[#1C1917]">
                      Daily Morning Hunt
                    </h2>
                  </div>
                  <p className="text-[12.5px] text-[#6B655D] mt-0.5">
                    Pick when fresh jobs should be collected &amp; ranked each day. The office runs it from the {plat.tray_label}; the optional {plat.task_label} also runs it when the app is fully closed.
                  </p>
                </div>
              </div>
              <div className="flex flex-wrap items-center gap-2.5">
                <label className="inline-flex items-center gap-2 text-[12.5px] font-medium text-[#1C1917]">
                  <span>Hunt time</span>
                  <input
                    type="time"
                    value={huntTime}
                    onChange={(e) => setHuntTime(e.target.value)}
                    onBlur={(e) => void handleSaveHuntTime(e.target.value)}
                    className="rounded-[7px] border border-[#E3DFD6] bg-[#FFFFFF] px-2 py-1 font-mono text-[12.5px] text-[#1C1917] focus:border-[#E6A82E] focus:outline-none"
                    aria-label="Daily hunt time"
                  />
                </label>
                <span className="text-[12px] text-[#6B655D]">{formatScheduleTime(huntTime)} every day</span>
                <button
                  type="button"
                  onClick={async () => {
                    await handleSaveHuntTime(huntTime);
                    await handleRegisterDailyTask();
                  }}
                  disabled={taskRegistering}
                  className="ml-auto shrink-0 inline-flex items-center gap-1.5 rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] hover:bg-[#EFECE5] text-[#1C1917] font-medium text-[12.5px] px-3 py-2 disabled:opacity-60 cursor-pointer"
                >
                  {taskRegistering ? (
                    <Loader2 className="w-3.5 h-3.5 animate-spin" />
                  ) : (
                    <CheckCircle2 className="w-3.5 h-3.5 text-[#1E7A44]" />
                  )}
                  <span>
                    {taskRegistered ? `Update ${plat.task_label} (optional)` : `Also add ${plat.task_label} (optional)`}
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

              {/* Background Tray & Windows Startup Preferences */}
              <div className="border-t border-[#ECE8E0] pt-3 space-y-2.5">
                <div className="text-[12px] font-semibold text-[#1C1917]">
                  Background Office &amp; Startup Defaults
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                  <label className="flex cursor-pointer items-start gap-2 rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] p-2.5 text-[12px] text-[#1C1917]">
                    <input
                      type="checkbox"
                      disabled={bgSaving}
                      checked={bgStatus?.run_in_background ?? true}
                      onChange={(e) =>
                        void handleToggleOnboardingBg({ run_in_background: e.target.checked })
                      }
                      className="mt-0.5 h-4 w-4 accent-[#E6A82E]"
                    />
                    <span>
                      <strong className="font-semibold">Run in background when closed</strong>
                      <span className="block text-[11px] text-[#6B655D]">
                        Stays in the system tray so daily hunts keep running automatically.
                      </span>
                    </span>
                  </label>

                  <label className="flex cursor-pointer items-start gap-2 rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] p-2.5 text-[12px] text-[#1C1917]">
                    <input
                      type="checkbox"
                      disabled={bgSaving || (bgStatus ? !bgStatus.startup?.supported : false)}
                      checked={bgStatus ? bgStatus.startup.effective_enabled : true}
                      onChange={(e) =>
                        void handleToggleOnboardingBg({ start_on_boot: e.target.checked })
                      }
                      className="mt-0.5 h-4 w-4 accent-[#E6A82E]"
                    />
                    <span>
                      <strong className="font-semibold">{plat.startup_label}</strong>
                      <span className="block text-[11px] text-[#6B655D]">
                        {isMac
                          ? "Opens quietly in the menu bar at login (turn off anytime in System Settings → General → Login Items)."
                          : "Boots quietly into tray (you can also toggle anytime in Task Manager)."}
                      </span>
                    </span>
                  </label>
                </div>

                <label className="flex cursor-pointer items-center gap-2 rounded-[8px] border border-[#EED9A4] bg-[#FDF6E3] px-3 py-2 text-[12px] text-[#1C1917]">
                  <input
                    type="checkbox"
                    checked={takeWalkthrough}
                    onChange={(e) => setTakeWalkthrough(e.target.checked)}
                    className="h-4 w-4 accent-[#E6A82E]"
                  />
                  <span>
                    <strong className="font-semibold">Take a 60-second virtual walkthrough</strong> of the whole office after clicking Enter My Office
                  </span>
                </label>
              </div>
            </div>
          </div>
          );
        })()}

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

      <CliInstallGuideModal
        open={cliGuideOpen}
        onClose={() => setCliGuideOpen(false)}
        harnessStatus={harnessStatus}
        onRedetect={() => refreshHarness(true)}
      />
    </div>
  );
}
