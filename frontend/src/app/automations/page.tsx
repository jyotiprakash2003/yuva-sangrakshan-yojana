"use client";

import React, { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";
import { formatScheduleTime, parseUtcDate } from "@/lib/format";
import { useOffice } from "@/lib/office-context";
import type { AutomationTaskStatus, BackgroundAutomationStatus, HuntRun } from "@/lib/types";
import { platformApi, usePlatformInfo } from "@/lib/platform";

function formatDateTime(iso: string | null | undefined): string {
  if (!iso) return "—";
  const d = parseUtcDate(iso);
  if (!d) return iso;
  return d.toLocaleString([], {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  });
}

function statusPillStyle(status: string): React.CSSProperties {
  if (status === "running") return { backgroundColor: "#EAF6EE", color: "#1E7A44" };
  if (status === "completed") return { backgroundColor: "#EAF6EE", color: "#1E7A44" };
  if (status === "partial") return { backgroundColor: "#FEF3DC", color: "#9A6300" };
  if (status === "failed") return { backgroundColor: "#FDECEC", color: "#B42318" };
  return { backgroundColor: "#F1EFEA", color: "#78716C" };
}

export default function AutomationsPage() {
  const { activeHunt, huntTriggering, triggerMorningHunt, stopMorningHunt, huntStopping } = useOffice();
  // v6 mac: OS-aware labels (Windows copy is the default) + morning digest toggle
  const plat = usePlatformInfo();
  const isMac = plat.platform === "macos";
  const taskNoun = isMac ? "macOS LaunchAgent" : "Windows Scheduled Task";
  const [digestOn, setDigestOn] = useState<boolean | null>(null);
  const [digestMsg, setDigestMsg] = useState<string | null>(null);
  const [unregistering, setUnregistering] = useState(false);

  const [taskStatus, setTaskStatus] = useState<AutomationTaskStatus | null>(null);
  const [taskStatusError, setTaskStatusError] = useState<string | null>(null);
  const [bgStatus, setBgStatus] = useState<BackgroundAutomationStatus | null>(null);
  const [bgSaving, setBgSaving] = useState(false);
  const [scheduleTime, setScheduleTime] = useState("08:00");
  const [registering, setRegistering] = useState(false);
  const [taskMsg, setTaskMsg] = useState<string | null>(null);

  const [runs, setRuns] = useState<HuntRun[]>([]);
  const [loadingRuns, setLoadingRuns] = useState(true);
  const [startingHunt, setStartingHunt] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadAll = useCallback(async () => {
    setError(null);
    setTaskStatusError(null);
    const [statusRes, runsRes, settingsRes, bgRes] = await Promise.allSettled([
      api.getTaskStatus(),
      api.getHuntRuns(),
      api.getSettings(),
      api.getBackgroundStatus(),
    ]);

    if (statusRes.status === "fulfilled") {
      setTaskStatus(statusRes.value);
    } else {
      setTaskStatus(null);
      setTaskStatusError(
        statusRes.reason instanceof Error
          ? statusRes.reason.message
          : "Could not query the daily scheduled task status"
      );
    }

    if (runsRes.status === "fulfilled") {
      setRuns(runsRes.value);
    } else {
      setError(
        runsRes.reason instanceof Error
          ? runsRes.reason.message
          : "Failed to load Hunt Run History"
      );
    }

    if (settingsRes.status === "fulfilled" && settingsRes.value.schedule_time) {
      setScheduleTime(settingsRes.value.schedule_time);
    }

    if (bgRes.status === "fulfilled") {
      setBgStatus(bgRes.value);
    }

    setLoadingRuns(false);
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  useEffect(() => {
    platformApi
      .getNotifications()
      .then((r) => setDigestOn(r.digest_notifications_enabled))
      .catch(() => setDigestOn(true));
  }, []);

  async function handleDigestToggle(enabled: boolean) {
    setDigestMsg(null);
    try {
      const r = await platformApi.setNotifications(enabled);
      setDigestOn(r.digest_notifications_enabled);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to update notification setting");
    }
  }

  async function handleTestNotification() {
    setDigestMsg(null);
    try {
      const r = await platformApi.sendTestNotification();
      setDigestMsg(r.sent ? "Test notification sent. Didn't see it? Check your notification settings." : "Notifications are not available on this system.");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to send a test notification");
    }
  }

  async function handleUnregisterTask() {
    setUnregistering(true);
    setTaskMsg(null);
    setError(null);
    try {
      await platformApi.unregisterTask();
      setTaskStatus(await api.getTaskStatus());
      setTaskMsg(`${taskNoun} removed. The in-app schedule still runs while the office is open.`);
    } catch (e) {
      setError(e instanceof Error ? e.message : `Failed to remove the ${taskNoun}`);
    } finally {
      setUnregistering(false);
    }
  }

  // Refresh run table when activeHunt transitions or live counts update
  useEffect(() => {
    if (!activeHunt) return;
    api
      .getHuntRuns()
      .then((list) => setRuns(list))
      .catch(() => {});
  }, [
    activeHunt?.id,
    activeHunt?.status,
    activeHunt?.current_step,
    activeHunt?.jobs_found,
    activeHunt?.jobs_new,
  ]);

  async function handleUpdateBackground(patch: {
    run_in_background?: boolean;
    start_on_boot?: boolean;
    auto_hunt_enabled?: boolean;
    schedule_time?: string;
  }) {
    setBgSaving(true);
    setError(null);
    setTaskMsg(null);
    try {
      const updated = await api.updateBackgroundConfig(patch);
      setBgStatus(updated);
      setTaskMsg("Background office & daily schedule updated.");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to update background automation settings");
    } finally {
      setBgSaving(false);
    }
  }

  async function handleRegisterTask() {
    setRegistering(true);
    setTaskMsg(null);
    setTaskStatusError(null);
    setError(null);
    try {
      const updated = await api.registerTask(scheduleTime);
      setTaskStatus(updated);
      setTaskMsg(
        `${taskNoun} "${updated.task_name}" updated for ${formatScheduleTime(scheduleTime)}.`
      );
    } catch (e) {
      setError(e instanceof Error ? e.message : `Failed to register ${taskNoun}`);
    } finally {
      setRegistering(false);
    }
  }

  async function handleRunNow() {
    setStartingHunt(true);
    setError(null);
    try {
      await triggerMorningHunt();
      const updated = await api.getHuntRuns();
      setRuns(updated);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to start Morning Hunt");
    } finally {
      setStartingHunt(false);
    }
  }

  const isRunning =
    activeHunt?.status === "running" ||
    runs[0]?.status === "running" ||
    startingHunt ||
    huntTriggering;

  return (
    <div className="mx-auto max-w-[1360px] space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-[20px] font-semibold tracking-[-0.02em] text-[#1C1917]">
            Automations
          </h1>
          <p className="text-[12.5px] text-[#6B655D]">
            Daily hunt at {formatScheduleTime(scheduleTime)}, the optional {plat.task_label}, and the complete Morning Hunt run ledger.
          </p>
        </div>
        <div className="flex items-center gap-2">
          {(activeHunt?.status === "running" || runs[0]?.status === "running") && (
            <button
              type="button"
              disabled={huntStopping}
              onClick={async () => {
                await stopMorningHunt();
                try {
                  setRuns(await api.getHuntRuns());
                } catch {
                  // table refreshes on the next live update anyway
                }
              }}
              title="Stop this hunt (jobs found so far are kept)"
              className="rounded-[8px] border border-[#F3C6C6] bg-[#FDECEC] px-4 py-2 text-[13px] font-semibold text-[#B42318] hover:bg-[#F9DADA] disabled:opacity-60"
            >
              {huntStopping ? "Stopping…" : "Stop Hunt"}
            </button>
          )}
          <button
            type="button"
            onClick={handleRunNow}
            disabled={isRunning}
            className="rounded-[8px] bg-[#E6A82E] px-4 py-2 text-[13px] font-semibold text-[#1C1917] hover:bg-[#D4961F] disabled:cursor-not-allowed disabled:opacity-50"
          >
            {isRunning ? "Morning Hunt Running…" : "Run Morning Hunt Now"}
          </button>
        </div>
      </div>

      {error && (
        <div className="rounded-[10px] border border-[#F3C6C6] bg-[#FDECEC] px-4 py-2.5 text-[13px] text-[#B42318]">
          {error}
        </div>
      )}

      {/* Background Office & Windows Startup Card */}
      <section className="rounded-[10px] border border-[#E3DFD6] bg-[#FFFFFF] p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#ECE8E0] pb-3">
          <div>
            <h2 className="text-[15px] font-semibold text-[#1C1917]">
              Background Office &amp; Auto-Startup
            </h2>
            <p className="text-[12px] text-[#6B655D]">
              Runs quietly in the {plat.tray_label} when closed and automatically starts your daily hunt on schedule.
            </p>
          </div>
          <span
            className={`rounded-full px-2.5 py-0.5 font-mono text-[11px] font-semibold ${
              bgStatus?.run_in_background && bgStatus?.auto_hunt_enabled
                ? "bg-[#EAF6EE] text-[#1E7A44]"
                : "bg-[#FEF3DC] text-[#9A6300]"
            }`}
          >
            {bgStatus?.run_in_background && bgStatus?.auto_hunt_enabled
              ? "Tray Automation Active"
              : "Tray Automation Custom"}
          </span>
        </div>

        <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
          <label className="flex cursor-pointer items-start gap-2.5 rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] p-3 text-[12.5px] text-[#1C1917]">
            <input
              type="checkbox"
              disabled={bgSaving || !bgStatus}
              checked={bgStatus?.run_in_background ?? true}
              onChange={(e) =>
                void handleUpdateBackground({ run_in_background: e.target.checked })
              }
              className="mt-0.5 h-4 w-4 accent-[#E6A82E]"
            />
            <div>
              <div className="font-semibold">Keep running when closed</div>
              <div className="mt-0.5 text-[11.5px] text-[#6B655D]">
                Hides to the {plat.tray_label} instead of shutting down when you {isMac ? "close the window" : "click X"}.
              </div>
            </div>
          </label>

          <label className="flex cursor-pointer items-start gap-2.5 rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] p-3 text-[12.5px] text-[#1C1917]">
            <input
              type="checkbox"
              disabled={bgSaving || !bgStatus || !bgStatus.startup?.supported}
              checked={bgStatus ? bgStatus.startup.effective_enabled : true}
              onChange={(e) =>
                void handleUpdateBackground({ start_on_boot: e.target.checked })
              }
              className="mt-0.5 h-4 w-4 accent-[#E6A82E]"
            />
            <div>
              <div className="font-semibold">{isMac ? plat.startup_label : "Start on Windows boot"}</div>
              <div className="mt-0.5 text-[11.5px] text-[#6B655D]">
                {isMac
                  ? `Starts quietly in the menu bar when you log in. ${plat.startup_hint}`
                  : "Starts silently in tray on login (controllable in Task Manager → Startup apps)."}
              </div>
              {bgStatus?.startup?.task_manager_disabled && (
                <div className="mt-1 rounded bg-[#FEF3DC] px-2 py-0.5 text-[11px] font-medium text-[#9A6300]">
                  Disabled in Task Manager — check to re-enable.
                </div>
              )}
            </div>
          </label>

          <label className="flex cursor-pointer items-start gap-2.5 rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] p-3 text-[12.5px] text-[#1C1917]">
            <input
              type="checkbox"
              disabled={bgSaving || !bgStatus}
              checked={bgStatus?.auto_hunt_enabled ?? true}
              onChange={(e) =>
                void handleUpdateBackground({ auto_hunt_enabled: e.target.checked })
              }
              className="mt-0.5 h-4 w-4 accent-[#E6A82E]"
            />
            <div>
              <div className="font-semibold">In-app daily auto-hunt</div>
              <div className="mt-0.5 text-[11.5px] text-[#6B655D]">
                Scheduled for <span className="font-mono">{formatScheduleTime(scheduleTime)}</span> daily (change it below).
                {bgStatus?.last_auto_hunt_date ? ` Last auto-run: ${bgStatus.last_auto_hunt_date}` : ""}
              </div>
            </div>
          </label>
        </div>
      </section>

      {/* v6 digest: Morning digest notification */}
      <section className="rounded-[10px] border border-[#E3DFD6] bg-[#FFFFFF] p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <label className="flex cursor-pointer items-start gap-2.5 text-[12.5px] text-[#1C1917]">
            <input
              type="checkbox"
              disabled={digestOn === null}
              checked={digestOn ?? true}
              onChange={(e) => void handleDigestToggle(e.target.checked)}
              className="mt-0.5 h-4 w-4 accent-[#E6A82E]"
            />
            <div>
              <div className="text-[15px] font-semibold">Morning digest notification</div>
              <div className="mt-0.5 text-[11.5px] text-[#6B655D]">
                After each Morning Hunt that finds new jobs, show a desktop notification: &ldquo;N new matches today&rdquo; with your top 5 by fit score.
              </div>
            </div>
          </label>
          <button
            type="button"
            onClick={() => void handleTestNotification()}
            className="rounded-[8px] border border-[#E3DFD6] bg-[#FFFFFF] px-2.5 py-1 text-[12px] font-medium text-[#6B655D] hover:bg-[#EFECE5] hover:text-[#1C1917]"
          >
            Send test notification
          </button>
        </div>
        {digestMsg && (
          <div className="mt-3 rounded-[8px] border border-[#C5E8D1] bg-[#EAF6EE] px-3 py-2 text-[12.5px] text-[#1E7A44]">
            {digestMsg}
          </div>
        )}
      </section>

      {/* Windows Task Scheduler Card */}
      <section className="rounded-[10px] border border-[#E3DFD6] bg-[#FFFFFF] p-5">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#ECE8E0] pb-3">
          <div>
            <h2 className="text-[15px] font-semibold text-[#1C1917]">
              {plat.scheduler_label} ({formatScheduleTime(scheduleTime)})
            </h2>
            <p className="text-[12px] text-[#6B655D]">
              Runs the headless Morning Hunt {isMac ? "even when the office is closed" : "script locally"} every morning at your chosen time.
            </p>
          </div>
          <span
            className="rounded-full px-2.5 py-0.5 font-mono text-[11px] font-semibold"
            style={
              taskStatusError
                ? { backgroundColor: "#FDECEC", color: "#B42318" }
                : taskStatus?.registered
                ? { backgroundColor: "#EAF6EE", color: "#1E7A44" }
                : { backgroundColor: "#FEF3DC", color: "#9A6300" }
            }
          >
            {taskStatusError
              ? "Check Failed"
              : taskStatus?.registered
              ? taskStatus.state || "Registered"
              : "Not Registered"}
          </span>
        </div>

        {taskStatusError && (
          <div className="mt-3 rounded-[8px] border border-[#F3C6C6] bg-[#FDECEC] px-3 py-2 text-[12px] text-[#B42318]">
            {taskStatusError}
          </div>
        )}

        <div className="mt-4 grid grid-cols-1 gap-4 lg:grid-cols-[minmax(0,1fr)_auto] lg:items-end">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <div className="rounded-[8px] border border-[#ECE8E0] bg-[#FAF9F5] p-3">
              <div className="text-[10.5px] font-medium uppercase tracking-[0.05em] text-[#9A9389]">
                Task Name
              </div>
              <div className="mt-1 truncate font-mono text-[12px] font-medium text-[#1C1917]">
                {taskStatus?.task_name || "YuvaSangrakshanYojana_8AM_Hunt"}
              </div>
            </div>
            <div className="rounded-[8px] border border-[#ECE8E0] bg-[#FAF9F5] p-3">
              <div className="text-[10.5px] font-medium uppercase tracking-[0.05em] text-[#9A9389]">
                Next Run
              </div>
              <div className="mt-1 font-mono text-[12px] text-[#1C1917]">
                {taskStatus?.next_run_time || "—"}
              </div>
            </div>
            <div className="rounded-[8px] border border-[#ECE8E0] bg-[#FAF9F5] p-3">
              <div className="text-[10.5px] font-medium uppercase tracking-[0.05em] text-[#9A9389]">
                Last Run
              </div>
              <div className="mt-1 font-mono text-[12px] text-[#1C1917]">
                {taskStatus?.last_run_time || "—"}
              </div>
            </div>
          </div>

          <div className="flex flex-wrap items-end gap-2.5">
            <div>
              <label className="mb-1 block text-[11px] font-medium uppercase tracking-[0.05em] text-[#6B655D]">
                Daily Time
              </label>
              <input
                type="time"
                value={scheduleTime}
                onChange={(e) => {
                  setScheduleTime(e.target.value);
                  setTaskMsg(null);
                }}
                onBlur={(e) => {
                  // Saving the time updates the in-app scheduler and moves an installed Windows Task too
                  if (/^([01]\d|2[0-3]):([0-5]\d)$/.test(e.target.value)) {
                    void handleUpdateBackground({ schedule_time: e.target.value });
                  }
                }}
                className="rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] px-3 py-1.5 font-mono text-[13px] text-[#1C1917] focus:border-[#E6A82E] focus:bg-[#FFFFFF] focus:outline-none"
              />
            </div>
            <button
              type="button"
              disabled={registering}
              onClick={async () => {
                await handleUpdateBackground({ schedule_time: scheduleTime });
                await handleRegisterTask();
              }}
              className="rounded-[8px] bg-[#E6A82E] px-3.5 py-2 text-[12.5px] font-semibold text-[#1C1917] hover:bg-[#D4961F] disabled:opacity-50"
            >
              {registering
                ? "Updating Task…"
                : `Install / Update ${plat.task_label} (${formatScheduleTime(scheduleTime)})`}
            </button>
            {taskStatus?.registered && (
              <button
                type="button"
                disabled={unregistering || registering}
                onClick={() => void handleUnregisterTask()}
                className="rounded-[8px] border border-[#E3DFD6] bg-[#FFFFFF] px-3 py-2 text-[12.5px] font-medium text-[#6B655D] hover:bg-[#EFECE5] hover:text-[#1C1917] disabled:opacity-50"
              >
                {unregistering ? "Removing…" : "Remove"}
              </button>
            )}
          </div>
        </div>

        {taskStatus?.script_path && (
          <p className="mt-3 font-mono text-[11px] text-[#9A9389]">
            {isMac ? "LaunchAgent" : "Script"}: {taskStatus.script_path}
          </p>
        )}

        {taskMsg && (
          <div className="mt-3 rounded-[8px] border border-[#C5E8D1] bg-[#EAF6EE] px-3 py-2 text-[12.5px] text-[#1E7A44]">
            {taskMsg}
          </div>
        )}
      </section>

      {/* Hunt Run History Table */}
      <section className="rounded-[10px] border border-[#E3DFD6] bg-[#FFFFFF] p-5">
        <div className="flex items-center justify-between border-b border-[#ECE8E0] pb-3">
          <div>
            <h2 className="text-[15px] font-semibold text-[#1C1917]">Hunt Run History</h2>
            <p className="text-[12px] text-[#6B655D]">
              Every scheduled and manual scraping + classification run.
            </p>
          </div>
          <button
            type="button"
            onClick={loadAll}
            className="rounded-[8px] border border-[#E3DFD6] bg-[#FFFFFF] px-2.5 py-1 text-[12px] font-medium text-[#6B655D] hover:bg-[#EFECE5] hover:text-[#1C1917]"
          >
            Refresh
          </button>
        </div>

        <div className="mt-4 overflow-x-auto">
          {loadingRuns ? (
            <div className="h-32 rounded-[8px] bg-[#EFECE5]" />
          ) : runs.length === 0 ? (
            <div className="rounded-[8px] border border-dashed border-[#E3DFD6] bg-[#FAF9F5] py-10 text-center text-[13px] text-[#6B655D]">
              No Morning Hunt runs recorded yet. Click &ldquo;Run Morning Hunt Now&rdquo; above to launch your first run.
            </div>
          ) : (
            <table className="w-full min-w-[980px] border-collapse text-left text-[12.5px]">
              <thead>
                <tr className="border-b border-[#ECE8E0] bg-[#FAF9F5] text-[11px] font-semibold uppercase tracking-[0.05em] text-[#9A9389]">
                  <th className="px-3 py-2">Run ID</th>
                  <th className="px-3 py-2">Trigger</th>
                  <th className="px-3 py-2">Status</th>
                  <th className="px-3 py-2">Step</th>
                  <th className="px-3 py-2">Found / New / Dupes</th>
                  <th className="px-3 py-2">Source Breakdown</th>
                  <th className="px-3 py-2">Warnings</th>
                  <th className="px-3 py-2">Started / Finished</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#ECE8E0]">
                {runs.map((run) => {
                  const ext = run as HuntRun & {
                    source_counts?: Record<string, number>;
                    error_message?: string;
                  };
                  const sourceEntries = Object.entries(ext.source_counts ?? {});
                  const warnings = run.warnings ?? [];
                  const errorMsg = ext.error_message || run.error || "";
                  return (
                    <tr key={run.id} className="align-top">
                      <td className="px-3 py-3 font-mono text-[11.5px] text-[#1C1917]">
                        {run.id.slice(0, 12)}
                      </td>
                      <td className="px-3 py-3 font-mono text-[11.5px] text-[#6B655D]">
                        {run.trigger_type || "manual"}
                      </td>
                      <td className="px-3 py-3">
                        <span
                          className="rounded-full px-2 py-0.5 font-mono text-[11px] font-medium uppercase"
                          style={statusPillStyle(run.current_step === "stopped" ? "stopped" : run.status)}
                        >
                          {run.current_step === "stopped" ? "stopped" : run.status}
                        </span>
                      </td>
                      <td className="px-3 py-3 font-mono text-[11.5px] text-[#6B655D]">
                        {run.current_step || "—"}
                      </td>
                      <td className="px-3 py-3 font-mono text-[12px] tabular-nums">
                        <span className="font-semibold text-[#1C1917]">{run.jobs_found}</span>
                        <span className="text-[#9A9389]"> / </span>
                        <span className="font-semibold text-[#1E7A44]">{run.jobs_new}</span>
                        <span className="text-[#9A9389]"> / </span>
                        <span className="text-[#6B655D]">{run.duplicates_skipped}</span>
                      </td>
                      <td className="max-w-[220px] px-3 py-3">
                        {sourceEntries.length > 0 ? (
                          <div className="flex flex-wrap gap-1">
                            {sourceEntries.map(([src, cnt]) => (
                              <span
                                key={src}
                                className="rounded border border-[#E3DFD6] bg-[#FAF9F5] px-1.5 py-0.5 font-mono text-[10.5px] text-[#6B655D]"
                              >
                                {src}: {cnt}
                              </span>
                            ))}
                          </div>
                        ) : (
                          <span className="text-[#9A9389]">—</span>
                        )}
                      </td>
                      <td className="max-w-[220px] px-3 py-3 text-[11.5px]">
                        {errorMsg ? (
                          <span className="text-[#B42318]">{errorMsg}</span>
                        ) : warnings.length > 0 ? (
                          <ul className="space-y-0.5 text-[#9A6300]">
                            {warnings.slice(0, 3).map((w, i) => (
                              <li key={i} className="truncate" title={w}>
                                • {w}
                              </li>
                            ))}
                            {warnings.length > 3 && (
                              <li className="font-mono text-[10.5px] text-[#9A9389]">
                                +{warnings.length - 3} more
                              </li>
                            )}
                          </ul>
                        ) : (
                          <span className="text-[#9A9389]">None</span>
                        )}
                      </td>
                      <td className="whitespace-nowrap px-3 py-3 font-mono text-[11px] text-[#6B655D]">
                        <div>{formatDateTime(run.started_at || run.created_at)}</div>
                        <div className="text-[#9A9389]">
                          {run.finished_at ? formatDateTime(run.finished_at) : "in progress"}
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          )}
        </div>
      </section>
    </div>
  );
}
