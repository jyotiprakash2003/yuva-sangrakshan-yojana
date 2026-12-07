"use client";

// v6 ATS: "Paste any job" modal: a job link or raw text (WhatsApp forward, email, PDF copy).
import React, { useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { PastedJob } from "@/lib/types-ats";

interface PasteJobModalProps {
  open: boolean;
  onClose: () => void;
  onCreated: (job: PastedJob) => void;
}

export function PasteJobModal({ open, onClose, onCreated }: PasteJobModalProps) {
  const [mode, setMode] = useState<"url" | "text">("url");
  const [url, setUrl] = useState("");
  const [text, setText] = useState("");
  const [title, setTitle] = useState("");
  const [company, setCompany] = useState("");
  const [location, setLocation] = useState("");
  const [showDetails, setShowDetails] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!open) return;
    setError(null);
    function onKey(e: KeyboardEvent) {
      if (e.key === "Escape" && !submitting) onClose();
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, submitting, onClose]);

  if (!open) return null;

  const canSubmit = mode === "url" ? url.trim().length > 8 : text.trim().length > 20;

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!canSubmit || submitting) return;
    setSubmitting(true);
    setError(null);
    try {
      const job = await api.pasteJob({
        url: mode === "url" ? url.trim() : undefined,
        text: mode === "text" ? text.trim() : undefined,
        title: title.trim() || undefined,
        company: company.trim() || undefined,
        location: location.trim() || undefined,
      });
      setUrl("");
      setText("");
      setTitle("");
      setCompany("");
      setLocation("");
      onCreated(job);
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Could not add this job";
      setError(msg);
      // A page we couldn't read: nudge to the text tab.
      if (mode === "url" && /paste/i.test(msg)) setMode("text");
    } finally {
      setSubmitting(false);
    }
  }

  const inputCls =
    "w-full rounded-[8px] border border-[#E3DFD6] bg-[#FFFFFF] px-3 py-2 text-[13px] text-[#1C1917] placeholder:text-[#9A9389] focus:border-[#E6A82E] focus:outline-none";

  return (
    <div
      className="fixed inset-0 z-[60] flex items-center justify-center bg-[#1C1917]/30 p-4"
      role="dialog"
      aria-modal="true"
      aria-label="Paste a job"
      onClick={() => {
        if (!submitting) onClose();
      }}
    >
      <form
        onSubmit={handleSubmit}
        onClick={(e) => e.stopPropagation()}
        className="w-full max-w-[560px] rounded-[12px] border border-[#E3DFD6] bg-[#FFFFFF] p-5 shadow-xl"
      >
        <div className="flex items-start justify-between gap-3">
          <div>
            <h2 className="text-[16px] font-semibold text-[#1C1917]">Paste a job</h2>
            <p className="text-[12px] text-[#6B655D]">
              Got a job from WhatsApp, email or a website? Add it to your ledger to see your Job Fit and tailor your resume.
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            disabled={submitting}
            aria-label="Close"
            className="rounded-[8px] border border-[#E3DFD6] bg-[#FFFFFF] px-2.5 py-1 text-[12px] text-[#6B655D] hover:bg-[#EFECE5]"
          >
            ✕
          </button>
        </div>

        <div className="mt-4 inline-flex rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] p-0.5" role="tablist">
          {(["url", "text"] as const).map((m) => (
            <button
              key={m}
              type="button"
              role="tab"
              aria-selected={mode === m}
              onClick={() => setMode(m)}
              className={`rounded-[6px] px-3 py-1 text-[12.5px] font-medium ${
                mode === m ? "bg-[#1C1917] text-[#FFFFFF]" : "text-[#6B655D] hover:text-[#1C1917]"
              }`}
            >
              {m === "url" ? "Job link" : "Job text"}
            </button>
          ))}
        </div>

        <div className="mt-3">
          {mode === "url" ? (
            <input
              type="url"
              autoFocus
              value={url}
              onChange={(e) => setUrl(e.target.value)}
              placeholder="https://www.naukri.com/job-listings-…"
              className={inputCls}
            />
          ) : (
            <textarea
              autoFocus
              value={text}
              onChange={(e) => setText(e.target.value)}
              rows={9}
              placeholder={"Paste the full job post here, e.g. a WhatsApp forward:\nCompany: …\nRole: …\nLocation: Bhubaneswar\nSkills: …"}
              className={`${inputCls} font-mono text-[12px] leading-relaxed`}
            />
          )}
          {mode === "url" && (
            <p className="mt-1 text-[11.5px] text-[#9A9389]">
              Some sites need a login and can&apos;t be read. If that happens, copy the description and use Job text.
            </p>
          )}
        </div>

        <button
          type="button"
          onClick={() => setShowDetails((v) => !v)}
          className="mt-3 text-[12px] font-medium text-[#6B655D] underline"
        >
          {showDetails ? "Hide details" : "Add title / company / location (optional)"}
        </button>
        {showDetails && (
          <div className="mt-2 grid grid-cols-1 gap-2 sm:grid-cols-3">
            <input value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Job title" className={inputCls} />
            <input value={company} onChange={(e) => setCompany(e.target.value)} placeholder="Company" className={inputCls} />
            <input value={location} onChange={(e) => setLocation(e.target.value)} placeholder="Location" className={inputCls} />
          </div>
        )}

        {error && (
          <div className="mt-3 rounded-[8px] border border-[#F3C6C6] bg-[#FDECEC] px-3 py-2 text-[12.5px] text-[#B42318]">
            {error}
          </div>
        )}

        <div className="mt-4 flex items-center justify-end gap-2">
          <button
            type="button"
            onClick={onClose}
            disabled={submitting}
            className="rounded-[8px] border border-[#E3DFD6] bg-[#FFFFFF] px-3 py-1.5 text-[12.5px] font-medium text-[#1C1917] hover:bg-[#EFECE5]"
          >
            Cancel
          </button>
          <button
            type="submit"
            disabled={!canSubmit || submitting}
            className="rounded-[8px] bg-[#E6A82E] px-4 py-1.5 text-[12.5px] font-semibold text-[#1C1917] hover:bg-[#D4961F] disabled:opacity-50"
          >
            {submitting ? (mode === "url" ? "Reading page…" : "Adding…") : "Add job & check fit"}
          </button>
        </div>
      </form>
    </div>
  );
}
