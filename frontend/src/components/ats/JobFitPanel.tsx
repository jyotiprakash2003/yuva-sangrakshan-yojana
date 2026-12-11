"use client";

// v6 ATS: Job Fit section for the job drawer (score, breakdown, keywords, deep check, tailor -> re-score).
import React, { useCallback, useEffect, useRef, useState } from "react";
import { api } from "@/lib/api";
import type { JobFit } from "@/lib/types-ats";
import { fitPillClass, ScoreBar, ScoreRing } from "./atsUi";
import { ShareCardButton } from "@/components/share/ShareCardButton"; // v7 Share cards

interface JobFitPanelProps {
  jobId: string;
  jobTitle?: string; // v7: for the "Fit before -> after" share card
  tailoring: boolean;
  tailorError?: string | null;
  /** Runs the existing PA Sir "tailor resume" flow. */
  onTailor: () => Promise<void>;
  onOpenTailored: () => void;
  onFitScore?: (jobId: string, score: number) => void;
}

export function JobFitPanel({ jobId, jobTitle, tailoring, tailorError, onTailor, onOpenTailored, onFitScore }: JobFitPanelProps) {
  const [fit, setFit] = useState<JobFit | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [deepRunning, setDeepRunning] = useState(false);
  const [warning, setWarning] = useState<string | null>(null);
  const [beforeAfter, setBeforeAfter] = useState<{ before: number; after: number } | null>(null);
  const [showAllMissing, setShowAllMissing] = useState(false);
  const [openTip, setOpenTip] = useState<string | null>(null);
  // Parent callbacks are often inline arrows; keep them out of effect deps to avoid refetch loops.
  const onFitScoreRef = useRef(onFitScore);
  onFitScoreRef.current = onFitScore;

  const load = useCallback(async () => {
    setError(null);
    try {
      const res = await api.getJobFit(jobId);
      setFit(res);
      if (typeof res.quick_score === "number") onFitScoreRef.current?.(jobId, res.quick_score);
      return res;
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not compute Job Fit");
      return null;
    }
  }, [jobId]);

  useEffect(() => {
    let cancelled = false;
    setFit(null);
    setBeforeAfter(null);
    setWarning(null);
    setShowAllMissing(false);
    setLoading(true);
    void load().finally(() => {
      if (!cancelled) setLoading(false);
    });
    return () => {
      cancelled = true;
    };
  }, [load]);

  async function handleDeep() {
    setDeepRunning(true);
    setWarning(null);
    setError(null);
    try {
      const res = await api.runDeepJobFit(jobId);
      setFit(res);
      if (res.warning) setWarning(res.warning);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Deep check failed");
    } finally {
      setDeepRunning(false);
    }
  }

  async function handleTailor() {
    const before = fit?.score ?? null;
    await onTailor();
    const res = await load();
    if (res && before !== null && typeof res.tailored_score === "number") {
      setBeforeAfter({ before: res.score, after: res.tailored_score });
    }
  }

  const missing = fit?.missing_keywords ?? [];
  const shownMissing = showAllMissing ? missing : missing.slice(0, 8);
  const delta = beforeAfter ? beforeAfter.after - beforeAfter.before : null;

  return (
    <div className="rounded-[10px] border border-[#E3DFD6] bg-[#FFFFFF] p-4" data-ats="job-fit">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <div className="flex items-center gap-2">
            <span className="text-[13px] font-semibold text-[#1C1917]">Job Fit</span>
            {fit && (
              <span className="rounded-full border border-[#E3DFD6] bg-[#FAF9F5] px-2 py-0.5 text-[10.5px] font-medium text-[#6B655D]">
                {fit.deep ? "Deep check" : "Quick check · no AI used"}
              </span>
            )}
          </div>
          <p className="text-[11.5px] text-[#6B655D]">
            Your resume against this JD. Same resume + same JD always gives the same score.
          </p>
        </div>
        <div className="flex items-center gap-1.5">
          <button
            type="button"
            disabled={!fit || deepRunning || fit.deep}
            onClick={() => void handleDeep()}
            title="Vidhayak Ji reads the JD once to pull out must-have vs nice-to-have requirements. The score itself stays rule-based."
            className="rounded-[7px] border border-[#E3DFD6] bg-[#FFFFFF] px-2.5 py-1 text-[11.5px] font-medium text-[#1C1917] hover:bg-[#EFECE5] disabled:cursor-not-allowed disabled:opacity-50"
          >
            {deepRunning ? "Reading JD…" : fit?.deep ? "Deep check ✓" : "Deep check"}
          </button>
          <button
            type="button"
            disabled={!fit || tailoring}
            onClick={() => void handleTailor()}
            className="rounded-[7px] bg-[#E6A82E] px-2.5 py-1 text-[11.5px] font-semibold text-[#1C1917] hover:bg-[#D4961F] disabled:opacity-50"
          >
            {tailoring ? "Tailoring…" : "Tailor for this job"}
          </button>
        </div>
      </div>

      {loading ? (
        <div className="mt-3 flex gap-4">
          <div className="h-24 w-24 rounded-full bg-[#EFECE5]" />
          <div className="flex-1 space-y-2.5">
            {Array.from({ length: 4 }).map((_, i) => (
              <div key={i} className="h-6 rounded-[6px] bg-[#EFECE5]" />
            ))}
          </div>
        </div>
      ) : error && !fit ? (
        <p className="mt-3 rounded-[8px] border border-dashed border-[#E3DFD6] bg-[#FAF9F5] px-3 py-4 text-center text-[12.5px] text-[#6B655D]">
          {error}
        </p>
      ) : fit ? (
        <div className="mt-3 space-y-3">
          {(warning || error) && (
            <div className="rounded-[8px] border border-[#EED9A4] bg-[#FDF6E3] px-3 py-2 text-[12px] text-[#9A6300]">
              {warning || error}
            </div>
          )}
          {tailorError && (
            <div className="rounded-[8px] border border-[#F3C6C6] bg-[#FDECEC] px-3 py-2 text-[12px] text-[#B42318]">
              {tailorError}
            </div>
          )}

          {(beforeAfter || typeof fit.tailored_score === "number") && (
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-[8px] border border-[#C5E8D1] bg-[#EAF6EE] px-3 py-2">
              <div className="flex items-center gap-2 text-[12.5px] text-[#1C1917]">
                <span className="font-medium">Tailored resume:</span>
                <span className={`rounded-full px-2 py-0.5 font-mono text-[12px] font-semibold tabular-nums ${fitPillClass(fit.score)}`}>
                  {beforeAfter?.before ?? fit.score}
                </span>
                <span aria-hidden="true">→</span>
                <span
                  className={`rounded-full px-2 py-0.5 font-mono text-[12px] font-semibold tabular-nums ${fitPillClass(
                    beforeAfter?.after ?? fit.tailored_score ?? 0
                  )}`}
                >
                  {beforeAfter?.after ?? fit.tailored_score}
                </span>
                {(() => {
                  const d = delta ?? (typeof fit.tailored_score === "number" ? fit.tailored_score - fit.score : 0);
                  return (
                    <span className={`font-mono text-[12px] font-semibold ${d >= 0 ? "text-[#1E7A44]" : "text-[#B42318]"}`}>
                      {d >= 0 ? `+${d}` : d}
                    </span>
                  );
                })()}
              </div>
              <div className="flex items-center gap-2">
                {(() => {
                  const before = beforeAfter?.before ?? fit.score;
                  const after = beforeAfter?.after ?? fit.tailored_score;
                  return typeof after === "number" && after > before ? (
                    <ShareCardButton
                      compact
                      label="Share"
                      filename="ysy-job-fit.png"
                      spec={{ kind: "fit", role: jobTitle ?? "", before, after }}
                    />
                  ) : null;
                })()}
                <button
                  type="button"
                  onClick={onOpenTailored}
                  className="text-[11.5px] font-medium text-[#1E7A44] underline hover:opacity-80"
                >
                  Review &amp; export
                </button>
              </div>
            </div>
          )}

          <div className="flex flex-col gap-4 sm:flex-row sm:items-start">
            <div className="flex flex-col items-center">
              <ScoreRing score={fit.score} size={96} stroke={9} />
              {fit.deep && typeof fit.quick_score === "number" && fit.quick_score !== fit.score && (
                <span className="mt-1 text-[10.5px] text-[#9A9389]">Quick: {fit.quick_score}</span>
              )}
            </div>
            <div className="min-w-0 flex-1 space-y-0.5">
              {fit.breakdown.map((b) => (
                <ScoreBar key={b.key} label={b.label} score={b.score} max={b.max} detail={b.detail} />
              ))}
            </div>
          </div>

          {fit.matched_keywords.length > 0 && (
            <div>
              <div className="text-[11px] font-medium uppercase tracking-[0.05em] text-[#9A9389]">
                Matched ({fit.matched_keywords.length})
              </div>
              <div className="mt-1.5 flex flex-wrap gap-1.5">
                {fit.matched_keywords.map((k) => (
                  <span key={k} className="rounded-full border border-[#C5E8D1] bg-[#EAF6EE] px-2.5 py-0.5 text-[11.5px] text-[#1E7A44]">
                    ✓ {k}
                  </span>
                ))}
              </div>
            </div>
          )}

          {missing.length > 0 && (
            <div>
              <div className="text-[11px] font-medium uppercase tracking-[0.05em] text-[#9A9389]">
                Missing ({missing.length}) · click for a tip
              </div>
              <div className="mt-1.5 flex flex-wrap gap-1.5">
                {shownMissing.map((m) => (
                  <button
                    type="button"
                    key={`${m.importance}-${m.keyword}`}
                    onClick={() => setOpenTip((cur) => (cur === m.keyword ? null : m.keyword))}
                    aria-expanded={openTip === m.keyword}
                    className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-[11.5px] ${
                      m.importance === "must"
                        ? "border-[#F3C6C6] bg-[#FDECEC] text-[#B42318]"
                        : "border-[#EED9A4] bg-[#FDF6E3] text-[#9A6300]"
                    }`}
                  >
                    <span>{m.keyword}</span>
                    <span className="rounded-full bg-[#FFFFFF] px-1.5 text-[9.5px] font-semibold uppercase">
                      {m.importance}
                    </span>
                  </button>
                ))}
                {missing.length > 8 && (
                  <button
                    type="button"
                    onClick={() => setShowAllMissing((v) => !v)}
                    className="text-[11.5px] font-medium text-[#6B655D] underline"
                  >
                    {showAllMissing ? "Show fewer" : `+${missing.length - 8} more`}
                  </button>
                )}
              </div>
              {openTip && (
                <p className="mt-2 rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] px-3 py-2 text-[12px] leading-snug text-[#1C1917]">
                  {missing.find((m) => m.keyword === openTip)?.tip}
                </p>
              )}
            </div>
          )}

          {fit.tips.length > 0 && (
            <ul className="list-disc space-y-1 pl-4 text-[12px] leading-snug text-[#6B655D]">
              {fit.tips.slice(0, 4).map((t) => (
                <li key={t}>{t}</li>
              ))}
            </ul>
          )}
        </div>
      ) : null}
    </div>
  );
}
