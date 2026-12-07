"use client";

import React, { useState } from "react";

interface TagInputProps {
  label: string;
  values: string[];
  onChange: (next: string[]) => void;
  placeholder?: string;
}

export function TagInput({ label, values, onChange, placeholder }: TagInputProps) {
  const [draft, setDraft] = useState("");

  function addTags(raw: string) {
    const parts = raw
      .split(",")
      .map((p) => p.trim())
      .filter(Boolean);
    if (parts.length === 0) {
      setDraft("");
      return;
    }
    const next = [...values];
    for (const part of parts) {
      if (!next.some((v) => v.toLowerCase() === part.toLowerCase())) {
        next.push(part);
      }
    }
    if (next.length !== values.length) {
      onChange(next);
    }
    setDraft("");
  }

  function removeTag(idx: number) {
    onChange(values.filter((_, i) => i !== idx));
  }

  return (
    <div>
      <label className="mb-1.5 block text-[11.5px] font-medium uppercase tracking-[0.05em] text-[#6B655D]">
        {label}
      </label>
      <div className="rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] p-2 focus-within:border-[#E6A82E] focus-within:bg-[#FFFFFF]">
        <div className="flex flex-wrap gap-1.5">
          {values.map((tag, idx) => (
            <span
              key={`${tag}-${idx}`}
              className="inline-flex items-center gap-1 rounded-full border border-[#E3DFD6] bg-[#FFFFFF] px-2.5 py-0.5 text-[12px] text-[#1C1917]"
            >
              <span>{tag}</span>
              <button
                type="button"
                aria-label={`Remove ${tag}`}
                onClick={() => removeTag(idx)}
                className="text-[#9A9389] hover:text-[#B42318]"
              >
                ×
              </button>
            </span>
          ))}
          <input
            type="text"
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            onPaste={(e) => {
              const pasted = e.clipboardData.getData("text");
              if (pasted.includes(",")) {
                e.preventDefault();
                addTags(draft ? `${draft},${pasted}` : pasted);
              }
            }}
            onKeyDown={(e) => {
              if (e.key === "Enter" || e.key === ",") {
                e.preventDefault();
                addTags(draft);
              } else if (e.key === "Backspace" && !draft && values.length > 0) {
                removeTag(values.length - 1);
              }
            }}
            onBlur={() => {
              if (draft.trim()) addTags(draft);
            }}
            placeholder={placeholder || "Type and press Enter…"}
            className="min-w-[140px] flex-1 bg-transparent px-1 py-0.5 text-[12.5px] text-[#1C1917] placeholder:text-[#9A9389] focus:outline-none"
          />
        </div>
      </div>
    </div>
  );
}
