"use client";

// v6 ATS: small shared visuals (score ring, bars, pill colours) for ATS Readiness and Job Fit.
import React from "react";

export function scoreTone(score: number | null | undefined): "good" | "ok" | "low" | "none" {
  if (score === null || score === undefined) return "none";
  if (score >= 75) return "good";
  if (score >= 50) return "ok";
  return "low";
}

/** Pill classes reuse the app's existing badge palette (dark mode overrides apply). */
export function fitPillClass(score: number | null | undefined): string {
  switch (scoreTone(score)) {
    case "good":
      return "bg-[#EAF6EE] text-[#1E7A44]";
    case "ok":
      return "bg-[#FEF3DC] text-[#9A6300]";
    case "low":
      return "bg-[#FDECEC] text-[#B42318]";
    default:
      return "bg-[#F1EFEA] text-[#78716C]";
  }
}

/** Saturated stroke/fill colours that read on both the parchment and charcoal themes. */
export function toneColor(score: number | null | undefined): string {
  switch (scoreTone(score)) {
    case "good":
      return "#22A055";
    case "ok":
      return "#E6A82E";
    case "low":
      return "#D9534F";
    default:
      return "#9A9389";
  }
}

export function ScoreRing({
  score,
  size = 112,
  stroke = 10,
  caption,
}: {
  score: number;
  size?: number;
  stroke?: number;
  caption?: string;
}) {
  const r = (size - stroke) / 2;
  const c = 2 * Math.PI * r;
  const pct = Math.max(0, Math.min(100, score)) / 100;
  const color = toneColor(score);
  return (
    <div className="relative inline-flex shrink-0 items-center justify-center" style={{ width: size, height: size }}>
      <svg width={size} height={size} className="-rotate-90" aria-hidden="true">
        <circle
          cx={size / 2}
          cy={size / 2}
          r={r}
          fill="none"
          stroke="currentColor"
          strokeWidth={stroke}
          className="text-[#9A9389] opacity-20"
        />
        <circle
          cx={size / 2}
          cy={size / 2}
          r={r}
          fill="none"
          stroke={color}
          strokeWidth={stroke}
          strokeLinecap="round"
          strokeDasharray={`${c * pct} ${c}`}
          style={{ transition: "stroke-dasharray 400ms ease" }}
        />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center">
        <span
          className="font-mono text-[26px] font-semibold leading-none tabular-nums text-[#1C1917]"
          aria-label={`${score} out of 100`}
        >
          {score}
        </span>
        <span className="mt-0.5 text-[10.5px] text-[#9A9389]">{caption ?? "/ 100"}</span>
      </div>
    </div>
  );
}

export function ScoreBar({
  label,
  score,
  max,
  detail,
  onClick,
  expanded,
}: {
  label: string;
  score: number;
  max: number;
  detail?: string;
  onClick?: () => void;
  expanded?: boolean;
}) {
  const negative = score < 0;
  const pct = max > 0 ? Math.max(0, Math.min(100, (score / max) * 100)) : negative ? 100 : 0;
  const color = negative ? "#D9534F" : toneColor(max > 0 ? (score / max) * 100 : 0);
  const body = (
    <>
      <div className="flex items-center justify-between gap-2 text-[12.5px]">
        <span className="flex items-center gap-1.5 font-medium text-[#1C1917]">
          {onClick && (
            <span className="inline-block w-3 text-[10px] text-[#9A9389]" aria-hidden="true">
              {expanded ? "▾" : "▸"}
            </span>
          )}
          {label}
        </span>
        <span className="font-mono text-[12px] tabular-nums text-[#6B655D]">
          {negative ? score : `${score}/${max}`}
        </span>
      </div>
      <div className="mt-1 h-1.5 overflow-hidden rounded-full bg-[#EFECE5]">
        <div className="h-full rounded-full" style={{ width: `${pct}%`, background: color, transition: "width 400ms ease" }} />
      </div>
      {detail && <p className="mt-1 text-[11.5px] leading-snug text-[#6B655D]">{detail}</p>}
    </>
  );
  if (onClick) {
    return (
      <button
        type="button"
        onClick={onClick}
        aria-expanded={expanded}
        className="block w-full rounded-[8px] px-2 py-1.5 text-left hover:bg-[#FAF9F5] focus:outline-none focus-visible:bg-[#FAF9F5]"
      >
        {body}
      </button>
    );
  }
  return <div className="px-0.5 py-1">{body}</div>;
}
