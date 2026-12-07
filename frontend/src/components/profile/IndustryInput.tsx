"use client";

import React, { useId } from "react";
import { INDUSTRY_SUGGESTIONS } from "@/lib/suggestions";

interface IndustryInputProps {
  value: string;
  onChange: (next: string) => void;
  /** Label style differs a little between onboarding and the profile page */
  labelClassName?: string;
  inputClassName?: string;
}

/** v6.0.1 (GitHub #5): free-text Industry / Field with one-click common picks. */
export function IndustryInput({ value, onChange, labelClassName, inputClassName }: IndustryInputProps) {
  const listId = useId();
  const current = (value || "").trim().toLowerCase();
  const picks = INDUSTRY_SUGGESTIONS.slice(0, 10);

  return (
    <div>
      <label
        className={
          labelClassName ||
          "block text-[11px] font-semibold uppercase tracking-wide text-[#6B655D] mb-1"
        }
      >
        Industry / Field
      </label>
      <input
        type="text"
        list={listId}
        value={value}
        maxLength={120}
        onChange={(e) => onChange(e.target.value)}
        placeholder="e.g. VFX & Animation, Healthcare, Banking… (type your own)"
        className={
          inputClassName ||
          "w-full rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] px-3 py-2 text-[13px] text-[#1C1917] focus:outline-none focus:border-[#E6A82E]"
        }
      />
      <datalist id={listId}>
        {INDUSTRY_SUGGESTIONS.map((s) => (
          <option key={s} value={s} />
        ))}
      </datalist>
      <div className="mt-1.5 flex flex-wrap gap-1.5">
        {picks.map((p) => {
          const active = p.toLowerCase() === current;
          return (
            <button
              key={p}
              type="button"
              onClick={() => onChange(active ? "" : p)}
              className={`px-2 py-0.5 rounded-[6px] text-[11.5px] border cursor-pointer ${
                active
                  ? "bg-[#FDF6E3] border-[#E6A82E] text-[#1C1917]"
                  : "bg-[#FAF9F5] border-[#E3DFD6] text-[#6B655D] hover:border-[#E6A82E]"
              }`}
            >
              {active ? "✓ " : ""}
              {p}
            </button>
          );
        })}
      </div>
      <p className="mt-1 text-[11.5px] text-[#8A8378]">
        Collector Sahab also searches the other titles your field uses for the same work
        (e.g. Paint Artist → Roto/Paint Artist, Cleanup Artist).
      </p>
    </div>
  );
}
