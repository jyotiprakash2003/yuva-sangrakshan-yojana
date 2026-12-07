"use client";

import React, { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";
import { parseUtcDate } from "@/lib/format";
import { useOffice } from "@/lib/office-context";
import type { AutomationTaskStatus, HuntRun } from "@/lib/types";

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
  const { activeHunt, huntTriggering, triggerMorningHunt } = useOffice();

  const [taskStatus, setTaskStatus] = useState<AutomationTaskStatus | null>(null);
  const [taskStatusError, setTaskStatusError] = useState<string | null>(null);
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
    const [statusRes, runsRes, settingsRes] = await Promise.allSettled([
      api.getTaskStatus(),
      api.getHuntRuns(),
      api.getSettings(),
    ]);

    if (statusRes.status === "fulfilled") {
      setTaskStatus(statusRes.value);
    } else {
      setTaskStatus(null);
      setTaskStatusError(
        statusRes.reason instanceof Error
          ? statusRes.reason.message
          : "Could not query Windows Task Scheduler status"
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

    setLoadingRuns(false);
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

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

  async function handleRegisterTask() {
    setRegistering(true);
    setTaskMsg(null);
    setTaskStatusError(null);
    setError(null);
    try {
      const updated = await api.registerTask(scheduleTime);
      setTaskStatus(updated);
      setTaskMsg(
        `Windows Scheduled Task "${updated.task_name}" updated for ${scheduleTime}.`
      );
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to register Windows Scheduled Task");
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
            Daily {scheduleTime} Windows Task Scheduler and complete Morning Hunt run ledger.
          </p>
        </div>
        <button
          type="button"
          onClick={handleRunNow}
          disabled={isRunning}
          className="rounded-[8px] bg-[#E6A82E] px-4 py-2 text-[13px] font-semibold text-[#1C1917] hover:bg-[#D4961F] disabled:cursor-not-allowed disabled:opacity-50"
        >
          {isRunning ? "Morning Hunt Running…" : "Run Morning Hunt Now"}
        </button>
      </div>

      {error && (
        <div className="rounded-[10px] border border-[#F3C6C6] bg-[#FDECEC] px-4 py-2.5 text-[13px] text-[#B42318]">
          {error}
        </div>
      )}

      {/* Windows Task Scheduler Card */}
      <section className="rounded-[10px] border border-[#E3DFD6] bg-[#FFFFFF] p-5">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#ECE8E0] pb-3">
          <div>
            <h2 className="text-[15px] font-semibold text-[#1C1917]">
              {scheduleTime} Windows Task Scheduler
            </h2>
            <p className="text-[12px] text-[#6B655D]">
              Runs the headless Morning Hunt script locally every morning at your chosen time.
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
                className="rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] px-3 py-1.5 font-mono text-[13px] text-[#1C1917] focus:border-[#E6A82E] focus:bg-[#FFFFFF] focus:outline-none"
              />
            </div>
            <button
              type="button"
              disabled={registering}
              onClick={handleRegisterTask}
              className="rounded-[8px] bg-[#E6A82E] px-3.5 py-2 text-[12.5px] font-semibold text-[#1C1917] hover:bg-[#D4961F] disabled:opacity-50"
            >
              {registering
                ? "Updating Task…"
                : `Install / Update ${scheduleTime} Windows Task`}
            </button>
          </div>
        </div>

        {taskStatus?.script_path && (
          <p className="mt-3 font-mono text-[11px] text-[#9A9389]">
            Script: {taskStatus.script_path}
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
                          style={statusPillStyle(run.status)}
                        >
                          {run.status}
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
