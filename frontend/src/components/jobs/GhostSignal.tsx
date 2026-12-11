"use client";

// v7 Ghost-job signals: ledger chip + drawer note (Lokpal's notice). Deterministic, never hides a job.

import React from "react";
import { Ghost } from "lucide-react";
import { AgentAvatar } from "@/components/agents/AgentAvatar";

export function GhostBadge({ risk, flags }: { risk?: string; flags?: string[] }) {
  if (risk !== "likely" && risk !== "maybe") return null;
  const likely = risk === "likely";
  return (
    <span
      title={(flags && flags.join("\n")) || "Possible ghost job"}
      aria-label={likely ? "Likely ghost job" : "Possible ghost job"}
      className={`inline-flex shrink-0 items-center gap-1 rounded-full border px-1.5 py-0.5 text-[10px] font-semibold ${
        likely ? "border-[#EED9A4] bg-[#FDF6E3] text-[#9A6300]" : "border-[#E3DFD6] bg-[#F1EFEA] text-[#6B655D]"
      }`}
    >
      <Ghost className="h-3 w-3" />
      {likely ? "Likely ghost" : "Maybe ghost"}
    </span>
  );
}

export function GhostNotice({ risk, flags }: { risk?: string; flags?: string[] }) {
  if (risk !== "likely" && risk !== "maybe") return null;
  const likely = risk === "likely";
  return (
    <section
      className={`flex gap-3 rounded-[10px] border p-3.5 ${
        likely ? "border-[#EED9A4] bg-[#FDF6E3]" : "border-[#E3DFD6] bg-[#FAF9F5]"
      }`}
    >
      <AgentAvatar agentId="lokpal" size="sm" />
      <div className="min-w-0">
        <div className={`text-[13px] font-semibold ${likely ? "text-[#9A6300]" : "text-[#1C1917]"}`}>
          Lokpal: {likely ? "this may be a ghost job" : "this posting might not be a live opening"}
        </div>
        {flags && flags.length > 0 && (
          <ul className="mt-1.5 space-y-0.5 text-[12.5px] text-[#1C1917]">
            {flags.map((f, i) => (
              <li key={i}>• {f}</li>
            ))}
          </ul>
        )}
        <p className="mt-1.5 text-[11.5px] text-[#6B655D]">
          Ghost jobs stay listed without a real hire behind them. You can still apply; just don&apos;t wait on it. Check the
          company&apos;s own careers page, or ask someone there whether the role is open.
        </p>
      </div>
    </section>
  );
}
