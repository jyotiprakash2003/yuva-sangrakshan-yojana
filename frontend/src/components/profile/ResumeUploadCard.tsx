"use client";

import React, { useRef, useState } from "react";
import { api } from "@/lib/api";
import type { UserProfile } from "@/lib/types";

interface ResumeUploadCardProps {
  resumeFilename: string;
  resumeText: string;
  onResumeTextChange: (text: string) => void;
  onUploaded: (profile: UserProfile) => void;
}

export function ResumeUploadCard({
  resumeFilename,
  resumeText,
  onResumeTextChange,
  onUploaded,
}: ResumeUploadCardProps) {
  const inputRef = useRef<HTMLInputElement | null>(null);
  const [dragging, setDragging] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function processFile(file: File | null | undefined) {
    if (!file) return;
    setUploading(true);
    setError(null);
    setNotice(null);
    try {
      const updated = await api.uploadResume(file);
      onUploaded(updated);
      setNotice(
        `Parsed "${updated.resume_filename || file.name}" (${updated.resume_text.length.toLocaleString()} chars).`
      );
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to parse resume file");
    } finally {
      setUploading(false);
    }
  }

  return (
    <section className="rounded-[10px] border border-[#E3DFD6] bg-[#FFFFFF] p-5">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#ECE8E0] pb-3">
        <div>
          <h2 className="text-[15px] font-semibold text-[#1C1917]">Resume &amp; Parsed Context</h2>
          <p className="text-[12px] text-[#6B655D]">
            Upload .pdf, .docx, .txt, or .md. Both Vidhayak Ji and PA Sir read this directly.
          </p>
        </div>
        {resumeFilename && (
          <span className="rounded-full bg-[#EAF6EE] px-2.5 py-0.5 font-mono text-[11px] font-medium text-[#1E7A44]">
            {resumeFilename}
          </span>
        )}
      </div>

      {/* Dropzone */}
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragging(false);
          const file = e.dataTransfer.files?.[0];
          processFile(file);
        }}
        onClick={() => inputRef.current?.click()}
        className={`mt-4 flex cursor-pointer flex-col items-center justify-center rounded-[8px] border border-dashed px-4 py-6 text-center transition-colors ${
          dragging
            ? "border-[#E6A82E] bg-[#FDF6E3]"
            : "border-[#E3DFD6] bg-[#FAF9F5] hover:border-[#D4961F]"
        }`}
      >
        <input
          ref={inputRef}
          type="file"
          accept=".pdf,.docx,.txt,.md"
          className="hidden"
          onChange={(e) => {
            processFile(e.target.files?.[0]);
            e.target.value = "";
          }}
        />
        <p className="text-[13px] font-semibold text-[#1C1917]">
          {uploading ? "Parsing resume…" : "Drop your resume here or click to browse"}
        </p>
        <p className="mt-0.5 font-mono text-[11px] text-[#9A9389]">
          Supported: PDF, DOCX, TXT, MD
        </p>
      </div>

      {notice && (
        <div className="mt-3 rounded-[8px] border border-[#C5E8D1] bg-[#EAF6EE] px-3 py-2 text-[12px] text-[#1E7A44]">
          {notice}
        </div>
      )}
      {error && (
        <div className="mt-3 rounded-[8px] border border-[#F3C6C6] bg-[#FDECEC] px-3 py-2 text-[12px] text-[#B42318]">
          {error}
        </div>
      )}

      {/* Editable parsed resume text */}
      <div className="mt-4">
        <div className="mb-1.5 flex items-center justify-between gap-2">
          <label className="text-[11.5px] font-medium uppercase tracking-[0.05em] text-[#6B655D]">
            Parsed Resume Text (Editable)
          </label>
          <span className="font-mono text-[11px] text-[#9A9389] tabular-nums">
            {resumeText.length.toLocaleString()} chars
          </span>
        </div>
        <textarea
          rows={9}
          value={resumeText}
          onChange={(e) => onResumeTextChange(e.target.value)}
          placeholder="Upload a resume above or paste plain-text resume content here…"
          className="w-full rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] p-3 font-mono text-[12px] leading-relaxed text-[#1C1917] placeholder:text-[#9A9389] focus:border-[#E6A82E] focus:bg-[#FFFFFF] focus:outline-none"
        />
        <p className="mt-1.5 text-[11.5px] text-[#6B655D]">
          File uploads save immediately. Manual edits to the text above are saved when you click{" "}
          <strong className="font-semibold text-[#1C1917]">Save Profile</strong> below.
        </p>
      </div>
    </section>
  );
}
