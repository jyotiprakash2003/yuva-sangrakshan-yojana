"use client";

// v7 Share cards: preview, then save as PNG through the app's normal download (native Save dialog).

import React, { useEffect, useRef, useState } from "react";
import { Share2, X } from "lucide-react";
import { appsApi } from "@/lib/api-v7";
import { renderShareCard, SITE, type ShareCardSpec } from "@/lib/share-cards";

let featureCache: Promise<boolean> | null = null;
function shareCardsEnabled(): Promise<boolean> {
  if (!featureCache) {
    featureCache = appsApi
      .features()
      .then((f) => f.share_cards !== false)
      .catch(() => true);
  }
  return featureCache;
}

export function ShareCardButton({
  spec,
  filename,
  label = "Share",
  className = "",
  compact = false,
}: {
  spec: ShareCardSpec | null;
  filename: string;
  label?: string;
  className?: string;
  compact?: boolean;
}) {
  const [enabled, setEnabled] = useState(true);
  const [open, setOpen] = useState(false);
  const [dataUrl, setDataUrl] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);
  const closeRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    let alive = true;
    void shareCardsEnabled().then((on) => alive && setEnabled(on));
    return () => {
      alive = false;
    };
  }, []);

  useEffect(() => {
    if (!open) return;
    closeRef.current?.focus();
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setOpen(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open]);

  if (!enabled || !spec) return null;

  async function openPreview() {
    if (!spec) return;
    setOpen(true);
    setSaved(false);
    setError(null);
    setDataUrl(null);
    try {
      setDataUrl(await renderShareCard(spec));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not make the image.");
    }
  }

  async function save() {
    if (!dataUrl) return;
    setBusy(true);
    setError(null);
    try {
      const staged = await appsApi.stageShareImage(dataUrl, filename);
      const a = document.createElement("a");
      a.href = staged.url;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      setSaved(true);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not save the image.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <button
        type="button"
        onClick={openPreview}
        className={
          className ||
          `inline-flex items-center gap-1.5 rounded-[8px] border border-[#E3DFD6] bg-[#FFFFFF] ${
            compact ? "px-2 py-1 text-[11.5px]" : "px-2.5 py-1.5 text-[12px]"
          } font-medium text-[#1C1917] hover:bg-[#EFECE5]`
        }
      >
        <Share2 className="h-3.5 w-3.5" />
        {label}
      </button>
      {open && (
        <div
          className="fixed inset-0 z-[80] flex items-center justify-center bg-[#1C1917]/30 p-4"
          role="dialog"
          aria-modal="true"
          aria-label="Share image preview"
          onClick={(e) => {
            if (e.target === e.currentTarget) setOpen(false);
          }}
        >
          <div className="w-full max-w-[420px] rounded-[10px] border border-[#E3DFD6] bg-[#FFFFFF] p-4">
            <div className="mb-3 flex items-center justify-between">
              <h2 className="text-[14px] font-semibold text-[#1C1917]">Share image</h2>
              <button
                ref={closeRef}
                type="button"
                onClick={() => setOpen(false)}
                aria-label="Close"
                className="rounded-[6px] p-1 text-[#6B655D] hover:bg-[#EFECE5]"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="overflow-hidden rounded-[8px] border border-[#ECE8E0] bg-[#F5F3EE]">
              {dataUrl ? (
                // eslint-disable-next-line @next/next/no-img-element
                <img src={dataUrl} alt="Preview of the image you can share" className="block h-auto w-full" />
              ) : (
                <div className="flex aspect-[4/5] items-center justify-center text-[12.5px] text-[#6B655D]">
                  {error ? "" : "Drawing…"}
                </div>
              )}
            </div>
            <p className="mt-2.5 text-[11.5px] text-[#6B655D]">
              Only scores and counts: no resume text, email, phone number or job text. It links to {SITE}.
            </p>
            {error && (
              <div className="mt-2 rounded-[8px] border border-[#F3C6C6] bg-[#FDECEC] px-3 py-1.5 text-[12px] text-[#B42318]">
                {error}
              </div>
            )}
            <div className="mt-3 flex items-center justify-end gap-2">
              {saved && <span className="mr-auto text-[12px] text-[#1E7A44]">Saved. Post it anywhere you like.</span>}
              <button
                type="button"
                onClick={() => setOpen(false)}
                className="rounded-[8px] border border-[#E3DFD6] bg-[#FFFFFF] px-3 py-1.5 text-[12px] font-medium text-[#1C1917] hover:bg-[#EFECE5]"
              >
                Close
              </button>
              <button
                type="button"
                onClick={save}
                disabled={!dataUrl || busy}
                className="rounded-[8px] bg-[#E6A82E] px-3 py-1.5 text-[12px] font-semibold text-[#1C1917] hover:bg-[#D4961F] disabled:opacity-50"
              >
                {busy ? "Saving…" : "Save image"}
              </button>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
