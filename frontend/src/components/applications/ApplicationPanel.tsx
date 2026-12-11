"use client";

// v7 File Movement: the application's file inside the job drawer.

import React, { useCallback, useEffect, useState } from "react";
import { Copy, MessageSquareText, Undo2 } from "lucide-react";
import { appsApi } from "@/lib/api-v7";
import { useOffice } from "@/lib/office-context";
import { PixelConfetti, Stamp, type StampKind } from "@/components/daftar/Stamp";
import { ShareCardButton } from "@/components/share/ShareCardButton";
import {
  CHANNEL_LABEL,
  STAGE_LABEL,
  type Application,
  type ApplicationStats,
  type AppStage,
  type ApplyChannel,
} from "@/lib/types-v7";

export function stampForStage(stage: AppStage | null | undefined): StampKind | null {
  switch (stage) {
    case "applied":
      return "applied";
    case "replied":
      return "replied";
    case "assessment":
    case "interview":
      return "interview";
    case "offer":
    case "accepted":
      return "sanctioned";
    case "rejected":
      return "rejected";
    case "ghosted":
      return "ghost";
    case "scam":
      return "fraud";
    case "withdrawn":
      return "filed";
    default:
      return null;
  }
}

const NEXT_STAGES: AppStage[] = ["replied", "assessment", "interview", "offer", "accepted", "rejected", "ghosted", "withdrawn"];

function todayIso(): string {
  const d = new Date();
  const p = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`;
}

function fmtDate(iso: string | null | undefined): string {
  if (!iso) return "";
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? "" : d.toLocaleDateString("en-IN", { day: "numeric", month: "short" });
}

function CopyButton({ text, label }: { text: string; label: string }) {
  const [done, setDone] = useState(false);
  return (
    <button
      type="button"
      onClick={() => {
        void navigator.clipboard?.writeText(text).then(() => {
          setDone(true);
          window.setTimeout(() => setDone(false), 1500);
        });
      }}
      className="inline-flex items-center gap-1 rounded-[6px] border border-[#E3DFD6] bg-[#FFFFFF] px-2 py-0.5 text-[11px] font-medium text-[#1C1917] hover:bg-[#EFECE5]"
    >
      <Copy className="h-3 w-3" /> {done ? "Copied" : label}
    </button>
  );
}

export function ApplicationPanel({
  jobId,
  jobStatus,
  hasTailoredResume,
  onJobStatusChanged,
}: {
  jobId: string;
  jobStatus: string;
  hasTailoredResume: boolean;
  onJobStatusChanged?: (status: "applied") => void;
}) {
  const { sendChat, setChatTarget } = useOffice();
  const [app, setApp] = useState<Application | null>(null);
  const [loaded, setLoaded] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [date, setDate] = useState(todayIso());
  const [pressed, setPressed] = useState<StampKind | null>(null);
  const [celebrate, setCelebrate] = useState(false);
  const [followUp, setFollowUp] = useState<{ subject: string; body: string; used_ai?: boolean } | null>(null);
  const [followBusy, setFollowBusy] = useState(false);
  const [stats, setStats] = useState<ApplicationStats | null>(null);

  const load = useCallback(async () => {
    try {
      const res = await appsApi.get(jobId);
      setApp(res.application);
      if (res.application?.follow_up) setFollowUp(res.application.follow_up);
      else setFollowUp(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not load this application");
    } finally {
      setLoaded(true);
    }
  }, [jobId]);

  useEffect(() => {
    setApp(null);
    setLoaded(false);
    setError(null);
    setPressed(null);
    setCelebrate(false);
    void load();
  }, [load, jobStatus]);

  useEffect(() => {
    if (app && (app.stage === "offer" || app.stage === "accepted") && !stats) {
      void appsApi.stats().then(setStats).catch(() => undefined);
    }
  }, [app, stats]);

  async function record(stage: AppStage) {
    setBusy(true);
    setError(null);
    try {
      const res = await appsApi.addEvent(jobId, stage, date !== todayIso() ? date : undefined);
      setApp(res.application);
      const kind = stampForStage(stage);
      setPressed(kind);
      if (stage === "offer" || stage === "accepted") {
        setCelebrate(true);
        window.setTimeout(() => setCelebrate(false), 1200);
      }
      if (jobStatus !== "applied") onJobStatusChanged?.("applied");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not save that");
    } finally {
      setBusy(false);
    }
  }

  async function undo(eventId: string) {
    setBusy(true);
    setError(null);
    try {
      const res = await appsApi.deleteEvent(eventId);
      setApp(res.application);
      setPressed(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not undo");
    } finally {
      setBusy(false);
    }
  }

  async function setChannel(ch: ApplyChannel) {
    setError(null);
    try {
      const res = await appsApi.patchMeta(jobId, { applied_via: ch });
      setApp(res.application);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not save");
    }
  }

  async function setResumeVersion(v: "base" | "tailored") {
    setError(null);
    try {
      const res = await appsApi.patchMeta(jobId, { resume_version_id: v });
      setApp(res.application);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not save");
    }
  }

  async function draftFollowUp() {
    setFollowBusy(true);
    setError(null);
    try {
      const res = await appsApi.followUp(jobId);
      setFollowUp(res.follow_up);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not draft a follow-up");
    } finally {
      setFollowBusy(false);
    }
  }

  function prepInterview() {
    if (!app) return;
    setChatTarget("pa_sir");
    void sendChat(
      `Prep me for my ${app.stage === "assessment" ? "test or assignment" : "interview"} for the ${app.title} role at ${app.company}. ` +
        "Use the resume I sent for this job. Give me the 8 questions they're most likely to ask about my resume and this job, " +
        "how to answer each one honestly, and the 2 gaps they may probe with how to handle them.",
      jobId
    );
  }

  if (!loaded) return null;

  // Not applied yet: a small hint only.
  if (!app) {
    if (jobStatus === "dismissed") return null;
    return (
      <section className="rounded-[10px] border border-dashed border-[#E3DFD6] bg-[#FAF9F5] px-3.5 py-2.5 text-[12px] text-[#6B655D]">
        <span className="font-medium text-[#1C1917]">File Movement:</span> when you apply, set the status to{" "}
        <span className="font-medium text-[#1C1917]">Applied</span>. YSY then asks after 7, 14 and 30 days whether they replied, and
        drafts a follow-up for you.
      </section>
    );
  }

  const stamp = stampForStage(app.stage);
  const events = app.events ?? [];
  const waiting = app.stage === "applied" || app.stage === "replied";
  const interviewing = app.stage === "assessment" || app.stage === "interview";
  const isOffer = app.stage === "offer" || app.stage === "accepted";

  return (
    <section className="relative overflow-hidden rounded-[10px] border border-[#E3DFD6] bg-[#FFFFFF] p-4" aria-label="File Movement">
      {celebrate && <PixelConfetti />}
      <div className="flex items-start justify-between gap-3">
        <div>
          <div className="text-[10.5px] font-semibold uppercase tracking-[0.14em] text-[#9A9389]">File Movement</div>
          <div className="mt-0.5 text-[13px] text-[#1C1917]">
            Applied {app.days_since_applied === 0 ? "today" : `${app.days_since_applied} day${app.days_since_applied === 1 ? "" : "s"} ago`}
            {app.stage && app.stage !== "applied" && (
              <>
                {" "}
                · {STAGE_LABEL[app.stage]} {app.days_in_stage === 0 ? "today" : `${app.days_in_stage}d ago`}
              </>
            )}
          </div>
          {app.checkin_due && (
            <div className="mt-1 text-[12px] font-medium text-[#9A6300]">
              Check-in: did {app.company} reply? Record it below.
            </div>
          )}
        </div>
        {stamp && <Stamp key={`${stamp}-${events.length}`} kind={stamp} size="md" press={pressed === stamp} />}
      </div>

      {/* How did you apply? */}
      <div className="mt-3">
        <div className="mb-1 text-[11.5px] font-medium text-[#6B655D]">
          {app.applied_via ? "Applied via" : "How did you apply? (helps you see which channel gets replies)"}
        </div>
        <div className="flex flex-wrap gap-1.5">
          {(Object.keys(CHANNEL_LABEL) as ApplyChannel[]).map((ch) => (
            <button
              key={ch}
              type="button"
              onClick={() => void setChannel(ch)}
              aria-pressed={app.applied_via === ch}
              className={`rounded-full border px-2 py-0.5 text-[11.5px] font-medium ${
                app.applied_via === ch
                  ? "border-[#EED9A4] bg-[#FDF6E3] text-[#9A6300]"
                  : "border-[#E3DFD6] bg-[#FAF9F5] text-[#6B655D] hover:bg-[#EFECE5]"
              }`}
            >
              {CHANNEL_LABEL[ch]}
            </button>
          ))}
        </div>
        <div className="mt-1.5 text-[11.5px] text-[#6B655D]">
          Resume sent:{" "}
          <span className="text-[#1C1917]">
            {app.resume_version_id ? "the tailored resume for this job" : "your base resume"}
          </span>
          {hasTailoredResume && (
            <button
              type="button"
              onClick={() => void setResumeVersion(app.resume_version_id ? "base" : "tailored")}
              className="ml-1.5 text-[11.5px] font-medium text-[#9A6300] hover:underline"
            >
              {app.resume_version_id ? "I sent my base resume" : "I sent the tailored one"}
            </button>
          )}
          {app.fit_score_at_apply != null && <> · Fit at apply time {app.fit_score_at_apply}</>}
        </div>
      </div>

      {/* Record what happened */}
      <div className="mt-3 rounded-[8px] border border-[#ECE8E0] bg-[#FAF9F5] p-2.5">
        <div className="mb-1.5 flex flex-wrap items-center justify-between gap-2">
          <span className="text-[12px] font-medium text-[#1C1917]">What happened?</span>
          <label className="flex items-center gap-1.5 text-[11.5px] text-[#6B655D]">
            On
            <input
              type="date"
              value={date}
              max={todayIso()}
              onChange={(e) => setDate(e.target.value || todayIso())}
              className="rounded-[6px] border border-[#E3DFD6] bg-[#FFFFFF] px-1.5 py-0.5 text-[11.5px] text-[#1C1917]"
            />
          </label>
        </div>
        <div className="flex flex-wrap gap-1.5">
          {NEXT_STAGES.filter((s) => s !== "accepted" || app.stage === "offer").map((s) => (
            <button
              key={s}
              type="button"
              disabled={busy || s === app.stage}
              onClick={() => void record(s)}
              className="rounded-[7px] border border-[#E3DFD6] bg-[#FFFFFF] px-2 py-1 text-[11.5px] font-medium text-[#1C1917] hover:bg-[#EFECE5] disabled:opacity-40"
            >
              {STAGE_LABEL[s]}
            </button>
          ))}
        </div>
      </div>

      {/* Timeline */}
      {events.length > 0 && (
        <ol className="mt-3 space-y-1">
          {events.map((ev, i) => (
            <li key={ev.id} className="flex items-center gap-2 text-[12px]">
              <span className="w-12 shrink-0 font-mono text-[11px] text-[#9A9389]">{fmtDate(ev.occurred_at)}</span>
              <span className="text-[#1C1917]">{STAGE_LABEL[ev.stage]}</span>
              {ev.source !== "user" && (
                <span className="text-[11px] text-[#9A9389]">{ev.source === "auto" ? "(automatic)" : "(via Claude)"}</span>
              )}
              {ev.note && <span className="truncate text-[11px] text-[#6B655D]">· {ev.note}</span>}
              {i === events.length - 1 && (
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => void undo(ev.id)}
                  className="ml-auto inline-flex items-center gap-1 rounded-[6px] px-1.5 py-0.5 text-[11px] text-[#6B655D] hover:bg-[#EFECE5]"
                  title="Undo this step"
                >
                  <Undo2 className="h-3 w-3" /> Undo
                </button>
              )}
            </li>
          ))}
        </ol>
      )}

      {/* Helpers by stage */}
      {waiting && (
        <div className="mt-3 border-t border-[#ECE8E0] pt-3">
          {!followUp ? (
            <button
              type="button"
              onClick={() => void draftFollowUp()}
              disabled={followBusy}
              className="inline-flex items-center gap-1.5 rounded-[8px] border border-[#E3DFD6] bg-[#FFFFFF] px-2.5 py-1.5 text-[12px] font-medium text-[#1C1917] hover:bg-[#EFECE5] disabled:opacity-60"
            >
              <MessageSquareText className="h-3.5 w-3.5" />
              {followBusy ? "PA Sir is writing…" : "Draft a polite follow-up (PA Sir)"}
            </button>
          ) : (
            <div className="space-y-1.5">
              <div className="flex items-center justify-between">
                <span className="text-[12px] font-medium text-[#1C1917]">Follow-up draft</span>
                <span className="flex gap-1.5">
                  <CopyButton text={followUp.subject} label="Copy subject" />
                  <CopyButton text={followUp.body} label="Copy email" />
                  <button
                    type="button"
                    onClick={() => void draftFollowUp()}
                    disabled={followBusy}
                    className="rounded-[6px] px-1.5 py-0.5 text-[11px] text-[#6B655D] hover:bg-[#EFECE5]"
                  >
                    {followBusy ? "…" : "Redo"}
                  </button>
                </span>
              </div>
              <div className="text-[12px] font-medium text-[#1C1917]">{followUp.subject}</div>
              <pre className="whitespace-pre-wrap rounded-[8px] border border-[#ECE8E0] bg-[#FAF9F5] p-2.5 font-sans text-[12px] text-[#1C1917]">
                {followUp.body}
              </pre>
              <p className="text-[11px] text-[#9A9389]">YSY never sends anything for you. Copy it into your email.</p>
            </div>
          )}
        </div>
      )}

      {interviewing && (
        <div className="mt-3 border-t border-[#ECE8E0] pt-3">
          <button
            type="button"
            onClick={prepInterview}
            className="inline-flex items-center gap-1.5 rounded-[8px] bg-[#E6A82E] px-3 py-1.5 text-[12px] font-semibold text-[#1C1917] hover:bg-[#D4961F]"
          >
            Prep me for this {app.stage === "assessment" ? "test" : "interview"} (PA Sir)
          </button>
          <p className="mt-1 text-[11px] text-[#6B655D]">PA Sir answers in the chat bar, using only what is in your resume.</p>
        </div>
      )}

      {isOffer && stats && (
        <div className="mt-3 flex items-center justify-between border-t border-[#ECE8E0] pt-3">
          <span className="text-[12.5px] font-medium text-[#1E7A44]">Congratulations! Your file was sanctioned.</span>
          <ShareCardButton
            compact
            label="Share the news"
            filename="ysy-offer.png"
            spec={{ kind: "offer", applied: stats.applied_total, replies: stats.replied, offers: Math.max(1, stats.offers) }}
          />
        </div>
      )}

      {error && (
        <div className="mt-2 rounded-[8px] border border-[#F3C6C6] bg-[#FDECEC] px-3 py-1.5 text-[12px] text-[#B42318]">{error}</div>
      )}
    </section>
  );
}
