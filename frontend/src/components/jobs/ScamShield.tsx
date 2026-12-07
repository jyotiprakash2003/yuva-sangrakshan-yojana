"use client";

// v6 Scam shield: ledger badge + drawer warning panel

import React from "react";
import { ShieldAlert, TriangleAlert } from "lucide-react";
import type { ScamRisk } from "@/lib/types";

export const NEVER_PAY_NOTE =
  "Never pay to get a job. Real employers don't charge registration, training or security fees.";

export function ScamBadge({ risk, flags }: { risk?: ScamRisk | string; flags?: string[] }) {
  if (risk !== "high" && risk !== "caution") return null;
  const high = risk === "high";
  const title = (flags && flags.length > 0 ? flags.join("\n") : "") || (high ? "Possible scam" : "Check carefully");
  return (
    <span
      title={title}
      aria-label={high ? "Possible scam" : "Scam caution"}
      className={`inline-flex shrink-0 items-center gap-1 rounded-full border px-1.5 py-0.5 text-[10px] font-semibold ${
        high
          ? "border-[#F6C8C5] bg-[#FDECEC] text-[#B42318]"
          : "border-[#EED9A4] bg-[#FDF6E3] text-[#9A6300]"
      }`}
    >
      {high ? <ShieldAlert className="h-3 w-3" /> : <TriangleAlert className="h-3 w-3" />}
      {high ? "Scam risk" : "Caution"}
    </span>
  );
}

export function ScamWarningPanel({ risk, flags }: { risk?: ScamRisk | string; flags?: string[] }) {
  if (risk !== "high" && risk !== "caution") return null;
  const high = risk === "high";
  return (
    <section
      role="alert"
      className={`rounded-[10px] border p-3.5 ${
        high ? "border-[#F6C8C5] bg-[#FDECEC]" : "border-[#EED9A4] bg-[#FDF6E3]"
      }`}
    >
      <div className={`flex items-center gap-2 text-[13px] font-semibold ${high ? "text-[#B42318]" : "text-[#9A6300]"}`}>
        {high ? <ShieldAlert className="h-4 w-4" /> : <TriangleAlert className="h-4 w-4" />}
        {high ? "Scam shield: this posting looks like a scam" : "Scam shield: check this posting carefully"}
      </div>
      {flags && flags.length > 0 && (
        <ul className="mt-2 space-y-1 text-[12.5px] text-[#1C1917]">
          {flags.map((f, i) => (
            <li key={i} className="flex gap-1.5">
              <span aria-hidden className={high ? "text-[#B42318]" : "text-[#9A6300]"}>
                •
              </span>
              <span>{f}</span>
            </li>
          ))}
        </ul>
      )}
      <p className={`mt-2 text-[12px] font-medium ${high ? "text-[#B42318]" : "text-[#9A6300]"}`}>{NEVER_PAY_NOTE}</p>
      <p className="mt-1 text-[11.5px] text-[#6B655D]">
        Verify the company on its official website, apply only through official links, and never share OTPs or bank
        details. Report fraud at cybercrime.gov.in or call 1930.
      </p>
    </section>
  );
}
