"use client";

// v7 Daftar UI: rubber stamps. Every decision lands on the file as a stamp.
// Colours are the semantic text colours that already have dark-theme overrides in globals.css.

import React from "react";

export type StampKind =
  | "priority"
  | "prepare"
  | "saved"
  | "filed"
  | "applied"
  | "replied"
  | "interview"
  | "fraud"
  | "ghost"
  | "rejected"
  | "sanctioned";

const STAMP: Record<StampKind, { label: string; tone: string; rot: string }> = {
  priority: { label: "Priority", tone: "text-[#9A6300]", rot: "-5deg" },
  prepare: { label: "Prepare", tone: "text-[#1E7A44]", rot: "-4deg" },
  saved: { label: "Saved", tone: "text-[#1D4E89]", rot: "3deg" },
  filed: { label: "Filed", tone: "text-[#78716C]", rot: "4deg" },
  applied: { label: "Applied", tone: "text-[#1D4E89]", rot: "-3deg" },
  replied: { label: "Replied", tone: "text-[#1E7A44]", rot: "3deg" },
  interview: { label: "Interview", tone: "text-[#1E7A44]", rot: "-4deg" },
  fraud: { label: "Fraud", tone: "text-[#B42318]", rot: "-6deg" },
  ghost: { label: "Ghost?", tone: "text-[#78716C]", rot: "5deg" },
  rejected: { label: "Not selected", tone: "text-[#B42318]", rot: "4deg" },
  sanctioned: { label: "Sanctioned", tone: "text-[#1E7A44]", rot: "-6deg" },
};

const SIZE = {
  xs: "px-1.5 py-px text-[9px] border tracking-[0.12em]",
  sm: "px-2 py-0.5 text-[10.5px] border-2 tracking-[0.14em]",
  md: "px-3 py-1 text-[14px] border-2 tracking-[0.16em]",
  lg: "px-5 py-2 text-[30px] border-[3px] tracking-[0.18em]",
} as const;

export function Stamp({
  kind,
  size = "sm",
  press = false,
  className = "",
}: {
  kind: StampKind;
  size?: keyof typeof SIZE;
  press?: boolean;
  className?: string;
}) {
  const s = STAMP[kind];
  return (
    <span
      className={`ysy-stamp ${press ? "ysy-stamp-press" : ""} inline-flex select-none items-center rounded-[4px] border-current font-serif font-bold uppercase leading-none ${s.tone} ${SIZE[size]} ${className}`}
      style={{ ["--ysy-stamp-rot" as string]: s.rot, opacity: 0.88 }}
      aria-hidden="true"
    >
      <span className="rounded-[2px] border border-current px-1.5 py-0.5" style={{ borderStyle: size === "xs" ? "none" : "solid" }}>
        {s.label}
      </span>
    </span>
  );
}

export function stampLabel(kind: StampKind): string {
  return STAMP[kind].label;
}

/** Pixel confetti for an offer: 14 squares in the palette, no glow. Hidden with reduced motion. */
export function PixelConfetti() {
  const colours = ["#E6A82E", "#22A055", "#1D4E89", "#D92D20", "#9A6300"];
  return (
    <span className="pointer-events-none absolute inset-0 overflow-hidden" aria-hidden="true">
      {Array.from({ length: 14 }).map((_, i) => (
        <span
          key={i}
          className="ysy-confetti absolute h-2 w-2"
          style={{
            left: `${6 + ((i * 37) % 88)}%`,
            top: `${10 + ((i * 13) % 30)}%`,
            backgroundColor: colours[i % colours.length],
            animationDelay: `${(i % 5) * 60}ms`,
          }}
        />
      ))}
    </span>
  );
}
