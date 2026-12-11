"use client";

// v6.1.0 in-app updates: banner above the workspace + a one-time "What's new" after an update.
import React, { useCallback, useEffect, useRef, useState } from "react";
import { updateApi, type UpdateStatus } from "@/lib/api";

const IDLE_POLL_MS = 30 * 60 * 1000;

function mb(bytes: number): string {
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

const btnPrimary =
  "rounded-[8px] bg-[#1C1917] px-3 py-1 text-[12px] font-semibold text-white hover:bg-[#33302C] disabled:opacity-50 disabled:cursor-not-allowed cursor-pointer";
const btnGhost =
  "rounded-[8px] border border-[#E3DFD6] bg-[#FFFFFF] px-3 py-1 text-[12px] font-medium text-[#1C1917] hover:bg-[#EFECE5] cursor-pointer";
const btnLink = "text-[12px] font-medium text-[#6B655D] underline-offset-2 hover:underline cursor-pointer";

function WhatsNewModal({ status, onClose }: { status: UpdateStatus; onClose: () => void }) {
  return (
    <div className="fixed inset-0 z-[80] flex items-center justify-center bg-black/30 p-4" role="dialog" aria-modal="true">
      <div className="w-full max-w-[440px] rounded-[10px] border border-[#E3DFD6] bg-[#FFFFFF] p-5 shadow-xl">
        <div className="text-[11px] font-semibold uppercase tracking-wide text-[#9A6300]">Updated</div>
        <h2 className="mt-1 text-[16px] font-semibold text-[#1C1917]">
          You&apos;re on YSY v{status.just_installed}
        </h2>
        {status.highlights.length > 0 && status.latest === status.just_installed ? (
          <ul className="mt-3 list-disc space-y-1 pl-5 text-[13px] text-[#3D3833]">
            {status.highlights.map((h) => (
              <li key={h}>{h}</li>
            ))}
          </ul>
        ) : (
          <p className="mt-3 text-[13px] text-[#3D3833]">Your profile, jobs and settings were kept.</p>
        )}
        <div className="mt-4 flex items-center justify-end gap-3">
          {status.notes_url && (
            <a href={status.notes_url} target="_blank" rel="noopener noreferrer" className={btnLink}>
              Full release notes
            </a>
          )}
          <button type="button" className={btnPrimary} onClick={onClose}>
            Got it
          </button>
        </div>
      </div>
    </div>
  );
}

export function UpdateBanner() {
  const [status, setStatus] = useState<UpdateStatus | null>(null);
  const [later, setLater] = useState(false);
  const [showNotes, setShowNotes] = useState(false);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [whatsNewClosed, setWhatsNewClosed] = useState(false);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);

  const load = useCallback(async () => {
    try {
      setStatus(await updateApi.status());
    } catch {
      // not signed in yet or backend restarting; try again on the next tick
    }
  }, []);

  useEffect(() => {
    void load();
    // v7.0.1: the backend's first update check runs 60 s after launch, so ask again just after it,
    // and whenever the window comes back to the front (the idle poll is 30 min).
    const afterFirstCheck = setTimeout(() => void load(), 75_000);
    const onFocus = () => void load();
    const onVisible = () => {
      if (document.visibilityState === "visible") void load();
    };
    window.addEventListener("focus", onFocus);
    window.addEventListener("ysy-update-refresh", onFocus); // the Settings card found an update
    document.addEventListener("visibilitychange", onVisible);
    return () => {
      window.removeEventListener("ysy-update-refresh", onFocus);
      clearTimeout(afterFirstCheck);
      window.removeEventListener("focus", onFocus);
      document.removeEventListener("visibilitychange", onVisible);
    };
  }, [load]);

  // Poll fast while something is moving, slowly otherwise (the backend caches the manifest for 12 h)
  useEffect(() => {
    if (timer.current) clearTimeout(timer.current);
    const st = status?.state;
    const delay =
      st === "downloading" ? 1000 : st === "installing" || (st === "ready" && status?.hunt_running) ? 5000 : IDLE_POLL_MS;
    timer.current = setTimeout(() => void load(), delay);
    return () => {
      if (timer.current) clearTimeout(timer.current);
    };
  }, [status, load]);

  const closeWhatsNew = useCallback(() => {
    setWhatsNewClosed(true);
    void updateApi.whatsNewSeen().catch(() => undefined);
  }, []);

  if (!status) return null;

  const whatsNew =
    !whatsNewClosed && status.just_installed && status.just_installed === status.current ? (
      <WhatsNewModal status={status} onClose={closeWhatsNew} />
    ) : null;

  const failed = status.failed_version;
  const show = status.available && (status.mandatory || (!later && !status.skipped));
  if (!show) return whatsNew;

  const run = async (fn: () => Promise<unknown>) => {
    setBusy(true);
    setMessage("");
    try {
      await fn();
    } catch (e) {
      const reason = e instanceof Error ? e.message : String(e);
      setMessage(
        reason === "hunt_running"
          ? "A hunt is running. YSY will be ready to update when it finishes."
          : reason === "not_downloaded"
            ? "The download was missing or didn't verify. Please download it again."
            : `Couldn't do that: ${reason}`
      );
    } finally {
      setBusy(false);
      await load();
    }
  };

  const tone = status.mandatory
    ? "border-[#F3C6C6] bg-[#FDECEC]"
    : "border-[#EED9A4] bg-[#FDF6E3]";
  const inApp = status.install_mode === "in_app";
  const pct = status.total > 0 ? Math.min(100, Math.round((status.downloaded / status.total) * 100)) : 0;

  let body: React.ReactNode;
  if (inApp && status.state === "downloading") {
    body = (
      <div className="flex flex-1 items-center gap-3">
        <span className="text-[12.5px] text-[#3D3833]">Downloading v{status.latest}…</span>
        <div className="h-1.5 w-48 overflow-hidden rounded-full bg-[#EFE6CC]">
          <div className="h-full bg-[#E6A82E] transition-all" style={{ width: `${pct}%` }} />
        </div>
        <span className="text-[12px] tabular-nums text-[#6B655D]">
          {pct}% {status.total > 0 && `(${mb(status.downloaded)} of ${mb(status.total)})`}
        </span>
      </div>
    );
  } else if (inApp && status.state === "installing") {
    body = (
      <span className="flex-1 text-[12.5px] text-[#3D3833]">
        Installing v{status.latest}. YSY will close now and reopen in about a minute.
      </span>
    );
  } else if (inApp && status.state === "ready") {
    body = (
      <>
        <span className="flex-1 text-[12.5px] text-[#3D3833]">
          {status.hunt_running
            ? "v" + status.latest + " is downloaded. Finishing today's hunt first…"
            : `v${status.latest} is ready to install. YSY will close and reopen in about a minute; your data is kept.`}
        </span>
        <button
          type="button"
          className={btnPrimary}
          disabled={busy || status.hunt_running}
          onClick={() => void run(() => updateApi.install())}
        >
          Restart &amp; update
        </button>
      </>
    );
  } else {
    body = (
      <>
        <span className="flex-1 text-[12.5px] text-[#3D3833]">
          <span className="font-semibold text-[#1C1917]">YSY v{status.latest} is available</span>
          {status.mandatory && " · this update is required"}
          {status.highlights.length > 0 && (
            <>
              {" · "}
              <button type="button" className={btnLink} onClick={() => setShowNotes((v) => !v)}>
                {showNotes ? "Hide what's new" : "What's new"}
              </button>
            </>
          )}
          {!inApp && (
            <span className="block text-[11.5px] text-[#6B655D]">
              {status.platform === "mac"
                ? "Open the DMG and drag YSY into Applications, replacing the old one. Your data is kept."
                : "Install it over the old app; your data is kept."}
            </span>
          )}
          {status.state === "error" && status.error && (
            <span className="block text-[11.5px] text-[#B42318]">Download failed: {status.error}</span>
          )}
        </span>
        {inApp ? (
          <button type="button" className={btnPrimary} disabled={busy} onClick={() => void run(() => updateApi.download())}>
            {status.state === "error" ? "Try again" : "Update now"}
          </button>
        ) : (
          <a href={status.download_url || status.download_page} target="_blank" rel="noopener noreferrer" className={btnPrimary}>
            Download
          </a>
        )}
        {!status.mandatory && (
          <>
            <button type="button" className={btnGhost} onClick={() => setLater(true)}>
              Later
            </button>
            <button type="button" className={btnLink} onClick={() => void run(() => updateApi.skip(status.latest))}>
              Skip this version
            </button>
          </>
        )}
      </>
    );
  }

  return (
    <>
      <div className={`border-b px-5 py-2 ${tone}`} data-testid="update-banner">
        <div className="mx-auto flex w-full max-w-[1440px] flex-wrap items-center gap-3">{body}</div>
        {showNotes && status.highlights.length > 0 && (
          <ul className="mx-auto mt-1.5 w-full max-w-[1440px] list-disc space-y-0.5 pl-5 text-[12px] text-[#3D3833]">
            {status.highlights.map((h) => (
              <li key={h}>{h}</li>
            ))}
          </ul>
        )}
        {(message || failed) && (
          <div className="mx-auto mt-1 w-full max-w-[1440px] text-[11.5px] text-[#B42318]">
            {message ||
              `The last attempt to install v${failed} didn't finish. Try again, or download it from the website. Log: ${status.install_log}`}
          </div>
        )}
      </div>
      {whatsNew}
    </>
  );
}
