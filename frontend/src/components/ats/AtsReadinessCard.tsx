"use client";

// v6 ATS: ATS Readiness card for the Profile page.
import React, { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { AtsCheck, AtsReadiness } from "@/lib/types-ats";
import { ScoreBar, ScoreRing } from "./atsUi";
import { ShareCardButton } from "@/components/share/ShareCardButton"; // v7 Share cards

function CheckIcon({ check }: { check: AtsCheck }) {
  const map: Record<AtsCheck["status"], { sym: string; cls: string; title: string }> = {
    pass: { sym: "✓", cls: "bg-[#EAF6EE] text-[#1E7A44]", title: "Passed" },
    partial: { sym: "◐", cls: "bg-[#FEF3DC] text-[#9A6300]", title: "Partly passed" },
    fail: { sym: "✕", cls: "bg-[#FDECEC] text-[#B42318]", title: "Failed" },
    not_checked: { sym: "–", cls: "bg-[#F1EFEA] text-[#78716C]", title: "Not checked" },
  };
  const m = map[check.status] ?? map.not_checked;
  return (
    <span
      title={m.title}
      className={`mt-0.5 inline-flex h-5 w-5 shrink-0 items-center justify-center rounded-full text-[11px] font-bold ${m.cls}`}
    >
      {m.sym}
    </span>
  );
}

export function AtsReadinessCard({ refreshKey }: { refreshKey: string }) {
  const [data, setData] = useState<AtsReadiness | null>(null);
  const [loading, setLoading] = useState(true);
  const [rechecking, setRechecking] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [open, setOpen] = useState<Set<string>>(() => new Set());
  const [showAtsView, setShowAtsView] = useState(false);

  const load = useCallback(async (force: boolean) => {
    if (force) setRechecking(true);
    else setLoading(true);
    setError(null);
    try {
      const res = force ? await api.recomputeAtsReadiness() : await api.getAtsReadiness();
      setData(res);
    } catch (e) {
      setData(null);
      setError(e instanceof Error ? e.message : "Could not compute ATS Readiness");
    } finally {
      setLoading(false);
      setRechecking(false);
    }
  }, []);

  useEffect(() => {
    void load(false);
  }, [load, refreshKey]);

  function toggle(key: string) {
    setOpen((prev) => {
      const next = new Set(prev);
      if (next.has(key)) next.delete(key);
      else next.add(key);
      return next;
    });
  }

  return (
    <section className="rounded-[10px] border border-[#E3DFD6] bg-[#FFFFFF] p-5" data-ats="readiness-card">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#ECE8E0] pb-3">
        <div>
          <h2 className="text-[15px] font-semibold text-[#1C1917]">ATS Readiness</h2>
          <p className="text-[12px] text-[#6B655D]">
            How easily an applicant tracking system can read your resume. Every point maps to a check you can fix below.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            disabled={!data}
            onClick={() => setShowAtsView((v) => !v)}
            aria-pressed={showAtsView}
            className={`rounded-[8px] border px-3 py-1.5 text-[12px] font-medium disabled:cursor-not-allowed disabled:opacity-50 ${
              showAtsView
                ? "border-[#1C1917] bg-[#1C1917] text-[#FFFFFF]"
                : "border-[#E3DFD6] bg-[#FFFFFF] text-[#1C1917] hover:bg-[#EFECE5]"
            }`}
          >
            ATS View
          </button>
          <button
            type="button"
            disabled={rechecking || loading}
            onClick={() => void load(true)}
            className="rounded-[8px] bg-[#E6A82E] px-3 py-1.5 text-[12px] font-semibold text-[#1C1917] hover:bg-[#D4961F] disabled:opacity-50"
          >
            {rechecking ? "Checking…" : "Re-check"}
          </button>
        </div>
      </div>

      {loading ? (
        <div className="mt-4 flex gap-5">
          <div className="h-28 w-28 rounded-full bg-[#EFECE5]" />
          <div className="flex-1 space-y-3">
            {Array.from({ length: 4 }).map((_, i) => (
              <div key={i} className="h-7 rounded-[6px] bg-[#EFECE5]" />
            ))}
          </div>
        </div>
      ) : error ? (
        <p className="mt-4 rounded-[8px] border border-dashed border-[#E3DFD6] bg-[#FAF9F5] px-4 py-6 text-center text-[12.5px] text-[#6B655D]">
          {error}
        </p>
      ) : data ? (
        <div className="mt-4 space-y-4">
          <div className="flex flex-col gap-5 sm:flex-row sm:items-start">
            <div className="flex flex-col items-center gap-1.5">
              <ScoreRing score={data.score} />
              <span className="text-[11px] text-[#9A9389]">
                {data.source_file ? `Checked: ${data.source_file}` : "Checked: resume text"}
              </span>
              <ShareCardButton
                compact
                label="Share score"
                filename="ysy-ats-readiness.png"
                spec={{
                  kind: "ats",
                  score: data.score,
                  categories: data.breakdown.map((c) => ({ label: c.label, score: c.score, max: c.max })),
                }}
              />
            </div>
            <div className="min-w-0 flex-1 space-y-1">
              {data.breakdown.map((cat) => (
                <div key={cat.key}>
                  <ScoreBar
                    label={cat.label}
                    score={cat.score}
                    max={cat.max}
                    expanded={open.has(cat.key)}
                    onClick={() => toggle(cat.key)}
                  />
                  {open.has(cat.key) && (
                    <ul className="mb-2 ml-2 mt-1 space-y-2 border-l border-[#ECE8E0] pl-3">
                      {cat.checks.map((ch) => (
                        <li key={ch.id} className="flex gap-2">
                          <CheckIcon check={ch} />
                          <div className="min-w-0 flex-1">
                            <div className="flex items-baseline justify-between gap-2">
                              <span className="text-[12.5px] font-medium text-[#1C1917]">{ch.label}</span>
                              <span className="shrink-0 font-mono text-[11px] tabular-nums text-[#9A9389]">
                                {ch.status === "not_checked" ? "not checked" : `${ch.points}/${ch.max_points}`}
                              </span>
                            </div>
                            <p className="text-[11.5px] leading-snug text-[#6B655D]">{ch.detail}</p>
                            {ch.tip && ch.status !== "pass" && (
                              <p className="mt-0.5 text-[11.5px] leading-snug text-[#9A6300]">Tip: {ch.tip}</p>
                            )}
                          </div>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              ))}
            </div>
          </div>

          {data.tips.length > 0 && (
            <div className="rounded-[8px] border border-[#EED9A4] bg-[#FDF6E3] p-3">
              <div className="text-[11px] font-semibold uppercase tracking-[0.05em] text-[#9A6300]">Top fixes</div>
              <ul className="mt-1.5 list-disc space-y-1 pl-4 text-[12.5px] leading-snug text-[#1C1917]">
                {data.tips.map((t) => (
                  <li key={t}>{t}</li>
                ))}
              </ul>
            </div>
          )}

          {showAtsView && (
            <div>
              <p className="mb-1.5 text-[12px] text-[#6B655D]">
                This is what an applicant tracking system reads from your resume: plain text, top to bottom. Anything missing or jumbled here is invisible to the ATS.
              </p>
              <pre className="max-h-[420px] overflow-auto whitespace-pre-wrap break-words rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] p-3 font-mono text-[11.5px] leading-relaxed text-[#1C1917]">
                {data.ats_view_text || "(no text could be extracted)"}
              </pre>
            </div>
          )}
        </div>
      ) : null}
    </section>
  );
}
