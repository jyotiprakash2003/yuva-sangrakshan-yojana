"use client";

import React, { Suspense, useEffect, useRef, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { ArrowRight, CheckCircle2, Loader2, Lock, Mail, Moon, Sun, User } from "lucide-react";
import { api } from "@/lib/api";
import { useOffice } from "@/lib/office-context";
import { AgentAvatar } from "@/components/agents/AgentAvatar";

function GoogleGlyph() {
  return (
    <svg className="w-4 h-4 shrink-0" viewBox="0 0 24 24" aria-hidden="true">
      <path
        fill="#4285F4"
        d="M23.745 12.27c0-.7-.06-1.4-.19-2.07H12v4.51h6.6c-.29 1.52-1.14 2.82-2.4 3.68v3.05h3.88c2.27-2.09 3.665-5.17 3.665-9.17Z"
      />
      <path
        fill="#34A853"
        d="M12 24c3.24 0 5.95-1.08 7.93-2.91l-3.88-3.05c-1.08.72-2.45 1.16-4.05 1.16-3.12 0-5.77-2.11-6.72-4.96H1.29v3.14C3.26 21.3 7.31 24 12 24Z"
      />
      <path
        fill="#FBBC05"
        d="M5.28 14.24c-.24-.72-.38-1.49-.38-2.24s.14-1.52.38-2.24V6.62H1.29C.47 8.24 0 10.06 0 12s.47 3.76 1.29 5.38l3.99-3.14Z"
      />
      <path
        fill="#EA4335"
        d="M12 4.75c1.77 0 3.35.61 4.6 1.8l3.42-3.42C17.95 1.19 15.24 0 12 0 7.31 0 3.26 2.7 1.29 6.62l3.99 3.14c.95-2.85 3.6-4.96 6.72-4.96Z"
      />
    </svg>
  );
}

function formatAuthErrorParam(raw: string): string {
  const cleaned = raw.trim();
  const known: Record<string, string> = {
    access_denied: "Google sign-in was cancelled.",
    invalid_state: "Sign-in session expired. Please try continuing with Google again.",
    missing_code: "Google did not return an authorization code. Please try again.",
    token_exchange_failed: "Could not complete Google token exchange. Check your OAuth credentials.",
    userinfo_failed: "Could not fetch your Google profile details.",
  };
  return known[cleaned] ?? cleaned.replace(/_/g, " ");
}

function WelcomeContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const {
    theme,
    toggleTheme,
    authUser,
    authLoading,
    googleOauthConfigured,
    suggestedGoogleEmail,
    setAuthUser,
    refreshSummary,
    refreshProfile,
  } = useOffice();

  const [mode, setMode] = useState<"signin" | "signup">("signin");
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");

  const [googleExpanded, setGoogleExpanded] = useState(false);
  const [googleEmail, setGoogleEmail] = useState("");
  const [googleName, setGoogleName] = useState("");

  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const prefilledGoogleRef = useRef(false);

  // Surface OAuth redirect errors from ?auth_error=...
  useEffect(() => {
    const authError = searchParams.get("auth_error");
    if (authError) {
      setError(formatAuthErrorParam(authError));
    }
  }, [searchParams]);

  // Prefill suggestedGoogleEmail only once so user can freely clear the input
  useEffect(() => {
    if (suggestedGoogleEmail && !prefilledGoogleRef.current) {
      prefilledGoogleRef.current = true;
      setGoogleEmail(suggestedGoogleEmail);
    }
  }, [suggestedGoogleEmail]);

  useEffect(() => {
    if (!authLoading && authUser) {
      router.replace(authUser.onboarding_completed ? "/" : "/onboarding");
    }
  }, [authLoading, authUser, router]);

  const handleEmailSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const res =
        mode === "signup"
          ? await api.signup({
              full_name: fullName.trim(),
              email: email.trim(),
              password,
            })
          : await api.login({
              email: email.trim(),
              password,
            });
      setAuthUser(res.user);
      void refreshSummary();
      void refreshProfile();
      router.replace(res.user.onboarding_completed ? "/" : "/onboarding");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed");
    } finally {
      setSubmitting(false);
    }
  };

  const handleGoogleButtonClick = () => {
    setError(null);
    if (googleOauthConfigured) {
      window.location.href = "/api/auth/google/start";
      return;
    }
    setGoogleExpanded((prev) => !prev);
  };

  const handleGoogleLocalSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const res = await api.googleLocalLogin({
        email: googleEmail.trim(),
        full_name: googleName.trim(),
      });
      setAuthUser(res.user);
      void refreshSummary();
      void refreshProfile();
      router.replace(res.user.onboarding_completed ? "/" : "/onboarding");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Google sign-in failed");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#F5F3EE] text-[#1C1917] flex flex-col justify-between px-5 py-8">
      {/* Top minimal bar */}
      <div className="mx-auto w-full max-w-[1040px] flex items-center justify-between pb-6 border-b border-[#E3DFD6]">
        <div className="flex items-center gap-2.5">
          <AgentAvatar agentId="ysy_logo" size="sm" />
          <div>
            <div className="flex items-center gap-2">
              <span className="text-[14.5px] font-semibold tracking-tight text-[#1C1917]">
                Yuva Sangrakshan Yojana
              </span>
              <span className="text-[10.5px] font-mono px-1.5 py-0.5 rounded-[5px] bg-[#EFECE5] text-[#6B655D]">
                v1.0
              </span>
            </div>
            <p className="text-[11.5px] text-[#6B655D]">
              Personal Career Office &amp; Daily Job Hunt
            </p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <span className="hidden sm:inline-block text-[11px] font-mono text-[#6B655D] px-2.5 py-1 rounded-full border border-[#E3DFD6] bg-[#FAF9F5]">
            Local-first · Powered by agy &amp; claude
          </span>
          <button
            type="button"
            onClick={toggleTheme}
            className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-[8px] border border-[#E3DFD6] bg-[#FFFFFF] hover:bg-[#EFECE5] text-[12px] font-medium text-[#6B655D] hover:text-[#1C1917] transition-colors cursor-pointer"
            title={theme === "dark" ? "Switch to Light Mode" : "Switch to Dark Mode"}
            aria-label={theme === "dark" ? "Switch to Light Mode" : "Switch to Dark Mode"}
          >
            {theme === "dark" ? (
              <Sun className="w-3.5 h-3.5 text-[#E6A82E]" />
            ) : (
              <Moon className="w-3.5 h-3.5" />
            )}
            <span className="hidden sm:inline">
              {theme === "dark" ? "Light" : "Dark"}
            </span>
          </button>
        </div>
      </div>

      {/* Main 2-column guiding + sign-in layout */}
      <div className="mx-auto w-full max-w-[1040px] py-8 grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
        {/* Left: Guiding introduction & 3 office helpers */}
        <div className="lg:col-span-7 space-y-6">
          <div className="space-y-2.5">
            <div className="text-[11px] font-semibold uppercase tracking-[0.08em] text-[#9A6300]">
              Welcome · Your Everyday Job Search Desk
            </div>
            <h1 className="text-[28px] leading-[1.2] font-semibold tracking-tight text-[#1C1917]">
              Wake up to fresh, filtered jobs and tailored applications every morning.
            </h1>
            <p className="text-[14px] leading-relaxed text-[#6B655D] max-w-[560px]">
              No endless tabs or copy-pasting. Sign in once, share your resume
              and job preferences, and let your small local office team do the
              daily legwork for you on this PC.
            </p>
          </div>

          {/* 3-step guide */}
          <div className="rounded-[10px] border border-[#E3DFD6] bg-[#FFFFFF] p-4 space-y-3">
            <div className="text-[11px] font-semibold uppercase tracking-[0.08em] text-[#6B655D]">
              How it works in 3 simple steps
            </div>
            <div className="space-y-2.5">
              {[
                {
                  step: "01",
                  title: "Sign in to your personal workspace",
                  desc: "Use Google or your email & password to keep your resume, drafts, and saved roles organized locally.",
                },
                {
                  step: "02",
                  title: "Follow the 2-minute guided setup",
                  desc: "Upload your resume (PDF, DOCX, or TXT), pick your target roles, skills, locations, and company watchlist.",
                },
                {
                  step: "03",
                  title: "Run daily at your chosen time, or anytime with one click",
                  desc: "Collector Sahab fetches openings, Vidhayak Ji scores & shortlists them, and PA Sir writes honest cover letters & emails.",
                },
              ].map((item) => (
                <div
                  key={item.step}
                  className="flex items-start gap-3 p-2.5 rounded-[8px] bg-[#FAF9F5] border border-[#ECE8E0]"
                >
                  <span className="font-mono text-[11px] font-semibold px-2 py-0.5 rounded-[5px] bg-[#FDF6E3] border border-[#E6A82E] text-[#9A6300] shrink-0">
                    {item.step}
                  </span>
                  <div className="min-w-0">
                    <div className="text-[13px] font-semibold text-[#1C1917]">
                      {item.title}
                    </div>
                    <div className="text-[12px] text-[#6B655D] leading-snug mt-0.5">
                      {item.desc}
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Meet the 3 helpers */}
          <div className="space-y-2">
            <div className="text-[11px] font-semibold uppercase tracking-[0.08em] text-[#6B655D]">
              Your Office Team
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
              {[
                {
                  id: "collector_sahab" as const,
                  name: "Collector Sahab",
                  badge: "scraper",
                  badgeCls: "bg-[#EAF6EE] text-[#1E7A44]",
                  note: "Scans LinkedIn, Indeed, Naukri, Greenhouse, Lever & Ashby.",
                },
                {
                  id: "vidhayak_ji" as const,
                  name: "Vidhayak Ji",
                  badge: "orchestrator",
                  badgeCls: "bg-[#FEF3DC] text-[#9A6300]",
                  note: "Deduplicates, scores fit, flags caveats & asks you when unsure.",
                },
                {
                  id: "pa_sir" as const,
                  name: "PA Sir",
                  badge: "assistant",
                  badgeCls: "bg-[#EAF2FB] text-[#1D4E89]",
                  note: "Gives honest fit checks & writes resume-grounded cover letters.",
                },
              ].map((agent) => (
                <div
                  key={agent.id}
                  className="rounded-[10px] border border-[#E3DFD6] bg-[#FFFFFF] p-3 flex flex-col gap-2"
                >
                  <div className="flex items-center gap-2">
                    <AgentAvatar agentId={agent.id} size="sm" />
                    <div className="min-w-0">
                      <div className="text-[12.5px] font-semibold text-[#1C1917] truncate">
                        {agent.name}
                      </div>
                      <span
                        className={`inline-block text-[10px] font-medium px-1.5 py-0.5 rounded-full ${agent.badgeCls}`}
                      >
                        {agent.badge}
                      </span>
                    </div>
                  </div>
                  <p className="text-[11.5px] text-[#6B655D] leading-snug">
                    {agent.note}
                  </p>
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* Right: Sign-In / Create Account Card */}
        <div className="lg:col-span-5">
          <div className="rounded-[10px] border border-[#E3DFD6] bg-[#FFFFFF] p-6 space-y-5">
            <div>
              <h2 className="text-[18px] font-semibold text-[#1C1917]">
                {mode === "signin" ? "Sign in to get started" : "Create your account"}
              </h2>
              <p className="text-[12.5px] text-[#6B655D] mt-0.5">
                {mode === "signin"
                  ? "Enter your workspace with Google or your email & password."
                  : "Set up your local account to begin the guided setup."}
              </p>
            </div>

            {error && (
              <div className="rounded-[8px] border border-[#F6C8C5] bg-[#FDECEC] px-3 py-2 text-[12px] text-[#B42318]">
                {error}
              </div>
            )}

            {/* Google Sign-In */}
            <div className="space-y-2.5">
              <button
                type="button"
                onClick={handleGoogleButtonClick}
                disabled={submitting}
                className="w-full inline-flex items-center justify-center gap-2.5 rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] hover:bg-[#EFECE5] text-[#1C1917] font-medium text-[13px] px-4 py-2.5 transition-colors cursor-pointer"
              >
                <GoogleGlyph />
                <span>Continue with Google</span>
              </button>

              {!googleOauthConfigured && googleExpanded && (
                <form
                  onSubmit={handleGoogleLocalSubmit}
                  className="rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] p-3 space-y-2.5"
                >
                  <div className="text-[11.5px] text-[#6B655D] leading-snug">
                    Enter your Google email to sign in locally on this PC (set{" "}
                    <code className="font-mono text-[11px]">GOOGLE_CLIENT_ID</code>{" "}
                    for live OAuth redirect).
                  </div>
                  <input
                    type="email"
                    required
                    value={googleEmail}
                    onChange={(e) => setGoogleEmail(e.target.value)}
                    placeholder="you@gmail.com"
                    className="w-full rounded-[7px] border border-[#E3DFD6] bg-[#FFFFFF] px-3 py-1.5 text-[13px] text-[#1C1917] focus:outline-none focus:border-[#E6A82E]"
                  />
                  <input
                    type="text"
                    value={googleName}
                    onChange={(e) => setGoogleName(e.target.value)}
                    placeholder="Your name (optional)"
                    className="w-full rounded-[7px] border border-[#E3DFD6] bg-[#FFFFFF] px-3 py-1.5 text-[13px] text-[#1C1917] focus:outline-none focus:border-[#E6A82E]"
                  />
                  <button
                    type="submit"
                    disabled={submitting || !googleEmail.trim()}
                    className="w-full inline-flex items-center justify-center gap-1.5 rounded-[7px] bg-[#E6A82E] hover:bg-[#D4961F] text-[#1C1917] font-semibold text-[12.5px] px-3 py-2 border border-[#D4961F] disabled:opacity-60 cursor-pointer"
                  >
                    {submitting ? (
                      <Loader2 className="w-3.5 h-3.5 animate-spin" />
                    ) : (
                      <CheckCircle2 className="w-3.5 h-3.5" />
                    )}
                    <span>Sign in with this Google email</span>
                  </button>
                </form>
              )}
            </div>

            {/* Divider */}
            <div className="flex items-center gap-3">
              <div className="h-px flex-1 bg-[#ECE8E0]" />
              <span className="text-[11px] uppercase tracking-wider text-[#9A9389]">
                or with email
              </span>
              <div className="h-px flex-1 bg-[#ECE8E0]" />
            </div>

            {/* Sign In / Create Account tabs */}
            <div className="grid grid-cols-2 rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] p-0.5">
              <button
                type="button"
                onClick={() => {
                  setMode("signin");
                  setError(null);
                }}
                className={`py-1.5 rounded-[6px] text-[12.5px] font-medium transition-colors cursor-pointer ${
                  mode === "signin"
                    ? "bg-[#FFFFFF] text-[#1C1917] border border-[#E3DFD6]"
                    : "text-[#6B655D] hover:text-[#1C1917] border border-transparent"
                }`}
              >
                Sign In
              </button>
              <button
                type="button"
                onClick={() => {
                  setMode("signup");
                  setError(null);
                }}
                className={`py-1.5 rounded-[6px] text-[12.5px] font-medium transition-colors cursor-pointer ${
                  mode === "signup"
                    ? "bg-[#FFFFFF] text-[#1C1917] border border-[#E3DFD6]"
                    : "text-[#6B655D] hover:text-[#1C1917] border border-transparent"
                }`}
              >
                Create Account
              </button>
            </div>

            {/* Email & Password Form */}
            <form onSubmit={handleEmailSubmit} className="space-y-3">
              {mode === "signup" && (
                <div>
                  <label className="block text-[11px] font-semibold uppercase tracking-wide text-[#6B655D] mb-1">
                    Full Name
                  </label>
                  <div className="flex items-center gap-2 rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] focus-within:border-[#E6A82E] focus-within:bg-[#FFFFFF] px-3 py-2">
                    <User className="w-3.5 h-3.5 text-[#9A9389]" />
                    <input
                      type="text"
                      required
                      value={fullName}
                      onChange={(e) => setFullName(e.target.value)}
                      placeholder="e.g. Rohan Verma"
                      className="w-full bg-transparent text-[13px] text-[#1C1917] placeholder:text-[#9A9389] focus:outline-none"
                    />
                  </div>
                </div>
              )}

              <div>
                <label className="block text-[11px] font-semibold uppercase tracking-wide text-[#6B655D] mb-1">
                  Email ID
                </label>
                <div className="flex items-center gap-2 rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] focus-within:border-[#E6A82E] focus-within:bg-[#FFFFFF] px-3 py-2">
                  <Mail className="w-3.5 h-3.5 text-[#9A9389]" />
                  <input
                    type="email"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="you@example.com"
                    className="w-full bg-transparent text-[13px] text-[#1C1917] placeholder:text-[#9A9389] focus:outline-none"
                  />
                </div>
              </div>

              <div>
                <label className="block text-[11px] font-semibold uppercase tracking-wide text-[#6B655D] mb-1">
                  Password
                </label>
                <div className="flex items-center gap-2 rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] focus-within:border-[#E6A82E] focus-within:bg-[#FFFFFF] px-3 py-2">
                  <Lock className="w-3.5 h-3.5 text-[#9A9389]" />
                  <input
                    type="password"
                    required
                    minLength={6}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder={
                      mode === "signup" ? "Minimum 6 characters" : "Your password"
                    }
                    className="w-full bg-transparent text-[13px] text-[#1C1917] placeholder:text-[#9A9389] focus:outline-none"
                  />
                </div>
              </div>

              <button
                type="submit"
                disabled={submitting}
                className="w-full inline-flex items-center justify-center gap-2 rounded-[8px] bg-[#E6A82E] hover:bg-[#D4961F] text-[#1C1917] font-semibold text-[13px] px-4 py-2.5 border border-[#D4961F] transition-colors disabled:opacity-60 cursor-pointer"
              >
                {submitting ? (
                  <Loader2 className="w-4 h-4 animate-spin" />
                ) : (
                  <>
                    <span>
                      {mode === "signin"
                        ? "Sign In & Continue"
                        : "Create Account & Start Guide"}
                    </span>
                    <ArrowRight className="w-4 h-4" />
                  </>
                )}
              </button>
            </form>
          </div>
        </div>
      </div>

      {/* Footer note */}
      <div className="mx-auto w-full max-w-[1040px] pt-4 border-t border-[#E3DFD6] flex flex-wrap items-center justify-between gap-2 text-[11.5px] text-[#9A9389]">
        <span>All profile data, resume text, and job logs stay strictly local on your machine.</span>
        <span className="font-mono">http://localhost:3000</span>
      </div>
    </div>
  );
}

export default function WelcomePage() {
  return (
    <Suspense
      fallback={
        <div className="min-h-screen bg-[#F5F3EE] flex items-center justify-center text-[13px] text-[#6B655D]">
          Loading workspace...
        </div>
      }
    >
      <WelcomeContent />
    </Suspense>
  );
}
