"use client";

import React, { useEffect, useId, useMemo, useRef, useState } from "react";
import { Plus, Sparkles } from "lucide-react";

interface TagInputProps {
  label: string;
  values: string[];
  onChange: (next: string[]) => void;
  placeholder?: string;
  suggestions?: string[];
  quickPicks?: string[];
  resumeSuggestions?: string[];
  suggestionAliases?: Record<string, string[]>;
  /** v6 India: one-click presets that add several values at once */
  presets?: { id: string; label: string; values: string[] }[];
}

export function TagInput({
  label,
  values,
  onChange,
  placeholder,
  suggestions = [],
  quickPicks = [],
  resumeSuggestions = [],
  suggestionAliases = {},
  presets = [],
}: TagInputProps) {
  const [draft, setDraft] = useState("");
  const [dropdownOpen, setDropdownOpen] = useState(false);
  const [highlightedIdx, setHighlightedIdx] = useState(0);

  const containerRef = useRef<HTMLDivElement>(null);
  const listboxId = useId();

  const aliasLookup = useMemo(() => {
    const exactMap = new Map<string, string>();
    for (const [canonical, aliases] of Object.entries(suggestionAliases)) {
      exactMap.set(canonical.toLowerCase(), canonical);
      for (const al of aliases) {
        const key = al.trim().toLowerCase();
        if (key && !exactMap.has(key)) {
          exactMap.set(key, canonical);
        }
      }
    }
    return exactMap;
  }, [suggestionAliases]);

  const suggestionLookup = useMemo(() => {
    const m = new Map<string, string>();
    for (const s of suggestions) m.set(s.toLowerCase(), s);
    return m;
  }, [suggestions]);

  function resolveCanonicalTag(rawTag: string): string {
    const clean = rawTag.trim();
    if (!clean) return "";
    // A real suggestion ("Odisha", "New Delhi", "UK"...) is always kept as picked;
    // shortcuts like "bbsr" -> "Bhubaneswar" only apply to text that isn't a suggestion itself.
    const asSuggestion = suggestionLookup.get(clean.toLowerCase());
    if (asSuggestion) return asSuggestion;
    return aliasLookup.get(clean.toLowerCase()) ?? clean;
  }

  function addSingleTag(rawTag: string) {
    const clean = resolveCanonicalTag(rawTag);
    if (!clean) return;
    if (values.some((v) => v.toLowerCase() === clean.toLowerCase())) {
      setDraft("");
      return;
    }
    onChange([...values, clean]);
    setDraft("");
    setHighlightedIdx(0);
  }

  function addTags(raw: string) {
    const parts = raw
      .split(",")
      .map((p) => resolveCanonicalTag(p))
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
    setHighlightedIdx(0);
  }

  // v6 India: add every value of a preset, skipping ones already present
  function addPreset(presetValues: string[]) {
    const next = [...values];
    for (const v of presetValues) {
      if (!next.some((x) => x.toLowerCase() === v.toLowerCase())) next.push(v);
    }
    if (next.length !== values.length) onChange(next);
  }

  function presetApplied(presetValues: string[]): boolean {
    return presetValues.every((v) => values.some((x) => x.toLowerCase() === v.toLowerCase()));
  }

  function removeTag(idx: number) {
    onChange(values.filter((_, i) => i !== idx));
  }

  const filteredSuggestions = useMemo(() => {
    if (!suggestions.length) return [];
    const unselected = suggestions.filter(
      (item) => !values.some((v) => v.toLowerCase() === item.toLowerCase())
    );
    const q = draft.trim().toLowerCase();
    if (!q) {
      return unselected.slice(0, 8);
    }
    const exactAliasMatches: string[] = [];
    const prefixMatches: string[] = [];
    const substringMatches: string[] = [];
    const aliasSubstringMatches: string[] = [];

    for (const item of unselected) {
      const low = item.toLowerCase();
      const aliases = (suggestionAliases[item] ?? []).map((a) => a.toLowerCase());
      if (aliases.some((a) => a === q || a.startsWith(q))) {
        exactAliasMatches.push(item);
      } else if (low.startsWith(q)) {
        prefixMatches.push(item);
      } else if (low.includes(q)) {
        substringMatches.push(item);
      } else if (aliases.some((a) => a.includes(q))) {
        aliasSubstringMatches.push(item);
      }
    }
    return [
      ...prefixMatches,
      ...exactAliasMatches,
      ...substringMatches,
      ...aliasSubstringMatches,
    ].slice(0, 10);
  }, [suggestions, suggestionAliases, values, draft]);

  const unselectedResume = useMemo(
    () =>
      resumeSuggestions
        .filter((s) => !values.some((v) => v.toLowerCase() === s.toLowerCase()))
        .slice(0, 8),
    [resumeSuggestions, values]
  );

  const unselectedQuickPicks = useMemo(
    () =>
      quickPicks
        .filter(
          (s) =>
            !values.some((v) => v.toLowerCase() === s.toLowerCase()) &&
            !unselectedResume.some((r) => r.toLowerCase() === s.toLowerCase())
        )
        .slice(0, 8),
    [quickPicks, values, unselectedResume]
  );

  useEffect(() => {
    setHighlightedIdx(0);
  }, [draft, filteredSuggestions.length]);

  useEffect(() => {
    const onDocClick = (e: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setDropdownOpen(false);
      }
    };
    document.addEventListener("mousedown", onDocClick);
    return () => document.removeEventListener("mousedown", onDocClick);
  }, []);

  const showMenu = dropdownOpen && filteredSuggestions.length > 0;

  return (
    <div ref={containerRef} className="space-y-1.5">
      <label className="block text-[11.5px] font-medium uppercase tracking-[0.05em] text-[#6B655D]">
        {label}
      </label>

      <div className="relative">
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
                  className="text-[#9A9389] hover:text-[#B42318] cursor-pointer"
                >
                  ×
                </button>
              </span>
            ))}
            <input
              type="text"
              role="combobox"
              aria-expanded={showMenu}
              aria-controls={showMenu ? listboxId : undefined}
              aria-autocomplete="list"
              value={draft}
              onFocus={() => setDropdownOpen(true)}
              onChange={(e) => {
                setDraft(e.target.value);
                setDropdownOpen(true);
              }}
              onPaste={(e) => {
                const pasted = e.clipboardData.getData("text");
                if (pasted.includes(",")) {
                  e.preventDefault();
                  addTags(draft ? `${draft},${pasted}` : pasted);
                }
              }}
              onKeyDown={(e) => {
                if (showMenu && e.key === "ArrowDown") {
                  e.preventDefault();
                  setHighlightedIdx((idx) => (idx + 1) % filteredSuggestions.length);
                  return;
                }
                if (showMenu && e.key === "ArrowUp") {
                  e.preventDefault();
                  setHighlightedIdx((idx) =>
                    (idx - 1 + filteredSuggestions.length) % filteredSuggestions.length
                  );
                  return;
                }
                if (e.key === "Escape") {
                  if (dropdownOpen) {
                    e.preventDefault();
                    setDropdownOpen(false);
                  }
                  return;
                }
                if (e.key === "Tab" && showMenu && draft.trim()) {
                  e.preventDefault();
                  addSingleTag(filteredSuggestions[highlightedIdx] ?? filteredSuggestions[0]);
                  return;
                }
                if (e.key === "Enter" || e.key === ",") {
                  e.preventDefault();
                  if (
                    e.key === "Enter" &&
                    showMenu &&
                    draft.trim() &&
                    filteredSuggestions[highlightedIdx]
                  ) {
                    const exactMatch = filteredSuggestions.find(
                      (s) => s.toLowerCase() === draft.trim().toLowerCase()
                    );
                    addSingleTag(exactMatch ?? filteredSuggestions[highlightedIdx]);
                  } else {
                    addTags(draft);
                  }
                  return;
                }
                if (e.key === "Backspace" && !draft && values.length > 0) {
                  removeTag(values.length - 1);
                }
              }}
              onBlur={() => {
                setDropdownOpen(false);
                if (draft.trim()) addTags(draft);
              }}
              placeholder={placeholder || "Type to search or press Enter…"}
              className="min-w-[160px] flex-1 bg-transparent px-1 py-0.5 text-[12.5px] text-[#1C1917] placeholder:text-[#9A9389] focus:outline-none"
            />
          </div>
        </div>

        {showMenu && (
          <ul
            id={listboxId}
            role="listbox"
            className="absolute left-0 right-0 z-30 mt-1 max-h-[220px] overflow-y-auto rounded-[8px] border border-[#E3DFD6] bg-[#FFFFFF] py-1 shadow-sm"
          >
            {filteredSuggestions.map((option, idx) => {
              const active = idx === highlightedIdx;
              return (
                <li
                  key={option}
                  role="option"
                  aria-selected={active}
                  onMouseDown={(e) => {
                    e.preventDefault();
                    addSingleTag(option);
                  }}
                  onMouseEnter={() => setHighlightedIdx(idx)}
                  className={`flex cursor-pointer items-center justify-between px-3 py-1.5 text-[12.5px] transition-colors ${
                    active
                      ? "bg-[#FDF6E3] font-medium text-[#1C1917]"
                      : "text-[#1C1917] hover:bg-[#FAF9F5]"
                  }`}
                >
                  <span>{option}</span>
                  <span className="inline-flex items-center gap-1 text-[11px] text-[#9A9389]">
                    <Plus className="h-3 w-3" />
                    Add
                  </span>
                </li>
              );
            })}
          </ul>
        )}
      </div>

      {/* v6 India: location presets */}
      {presets.length > 0 && (
        <div className="flex flex-wrap items-center gap-1.5 pt-0.5">
          <span className="text-[11px] font-medium text-[#6B655D]">Presets:</span>
          {presets.map((preset) => {
            const applied = presetApplied(preset.values);
            return (
              <button
                key={`preset-${preset.id}`}
                type="button"
                disabled={applied}
                onClick={() => addPreset(preset.values)}
                title={preset.values.join(", ")}
                className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[11px] font-medium ${
                  applied
                    ? "border-[#C9E8D4] bg-[#EAF6EE] text-[#1E7A44] cursor-default"
                    : "border-[#EED9A4] bg-[#FDF6E3] text-[#9A6300] hover:bg-[#FAF0D1] cursor-pointer"
                }`}
              >
                {applied ? <span aria-hidden>✓</span> : <Plus className="h-2.5 w-2.5" />}
                <span>{preset.label}</span>
              </button>
            );
          })}
        </div>
      )}

      {/* Resume-derived clickable suggestions */}
      {unselectedResume.length > 0 && (
        <div className="flex flex-wrap items-center gap-1.5 pt-0.5">
          <span className="inline-flex items-center gap-1 text-[11px] font-medium text-[#9A6300]">
            <Sparkles className="h-3 w-3" />
            Suggested from your resume:
          </span>
          {unselectedResume.map((item) => (
            <button
              key={`resume-${item}`}
              type="button"
              onClick={() => addSingleTag(item)}
              className="inline-flex items-center gap-1 rounded-full border border-[#EED9A4] bg-[#FDF6E3] px-2 py-0.5 text-[11px] font-medium text-[#9A6300] hover:bg-[#FAF0D1] cursor-pointer"
            >
              <Plus className="h-2.5 w-2.5" />
              <span>{item}</span>
            </button>
          ))}
        </div>
      )}

      {/* Curated quick-pick chips */}
      {unselectedQuickPicks.length > 0 && (
        <div className="flex flex-wrap items-center gap-1.5 pt-0.5">
          <span className="text-[11px] text-[#9A9389]">Popular:</span>
          {unselectedQuickPicks.map((item) => (
            <button
              key={`quick-${item}`}
              type="button"
              onClick={() => addSingleTag(item)}
              className="inline-flex items-center gap-1 rounded-full border border-[#E3DFD6] bg-[#FAF9F5] px-2 py-0.5 text-[11px] text-[#6B655D] hover:bg-[#EFECE5] hover:text-[#1C1917] cursor-pointer"
            >
              <Plus className="h-2.5 w-2.5" />
              <span>{item}</span>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
