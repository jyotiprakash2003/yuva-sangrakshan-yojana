"use client";

// v7 Daftar UI: File Movement Register. Applications move between desks after Apply.

import React, { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { ChevronDown, ChevronRight, Search } from "lucide-react";
import { appsApi } from "@/lib/api-v7";
import { useOffice } from "@/lib/office-context";
import {
  CHANNEL_LABEL,
  DESK_LABEL,
  STAGE_LABEL,
  type Application,
  type ApplicationStats,
  type AppStage,
  type ApplyChannel,
  type Desk,
} from "@/lib/types-v7";
import { AgentAvatar } from "@/components/agents/AgentAvatar";
import { Stamp } from "@/components/daftar/Stamp";
import { stampForStage } from "@/components/applications/ApplicationPanel";
import { CheckinList } from "@/components/applications/CheckinList";
import { GhostBadge } from "@/components/jobs/GhostSignal";
import { ShareCardButton } from "@/components/share/ShareCardButton";
import { JobDrawer } from "@/components/drawers/JobDrawer";

const OPEN_DESKS: Desk[] = ["applied", "replied", "interview", "offer"];
const DROP_STAGE: Partial<Record<Desk, AppStage>> = { replied: "replied", interview: "interview", offer: "offer" };
const MOVE_OPTIONS: AppStage[] = ["replied", "assessment", "interview", "offer", "accepted", "rejected", "ghosted", "withdrawn"];

function pct(n: number): string {
  return `${Math.round(n * 100)}%`;
}

function Stat({ label, value, hint }: { label: string; value: string; hint?: string }) {
  return (
    <div className="rounded-[8px] border border-[#ECE8E0] bg-[#FAF9F5] px-3 py-2">
      <div className="text-[10.5px] font-medium uppercase tracking-[0.08em] text-[#9A9389]">{label}</div>
      <div className="mt-0.5 font-mono text-[20px] font-semibold leading-none text-[#1C1917]">{value}</div>
      {hint && <div className="mt-1 text-[11px] text-[#6B655D]">{hint}</div>}
    </div>
  );
}

function FileCard({
  app,
  onOpen,
  onMove,
  busy,
}: {
  app: Application;
  onOpen: () => void;
  onMove: (stage: AppStage) => void;
  busy: boolean;
}) {
  const stamp = stampForStage(app.stage);
  const days = app.days_in_stage ?? 0;
  return (
    <li
      draggable
      onDragStart={(e) => {
        e.dataTransfer.setData("text/ysy-job", app.job_id);
        e.dataTransfer.effectAllowed = "move";
      }}
      className="group cursor-grab rounded-[8px] border border-[#E3DFD6] bg-[#FFFFFF] p-2.5 active:cursor-grabbing"
    >
      <button type="button" onClick={onOpen} className="block w-full text-left">
        <div className="flex items-start justify-between gap-2">
          <div className="min-w-0">
            <div className="truncate text-[13px] font-semibold text-[#1C1917]">{app.company}</div>
            <div className="truncate text-[12px] text-[#6B655D]">{app.title}</div>
          </div>
          {stamp && app.desk !== "applied" && <Stamp kind={stamp} size="xs" className="shrink-0" />}
        </div>
        <div className="mt-1.5 text-[11.5px] text-[#6B655D]">
          {app.desk === "closed" ? (
            <>{STAGE_LABEL[app.stage ?? "applied"]}</>
          ) : app.desk === "applied" ? (
            <>
              With employer for <span className="font-mono font-semibold text-[#1C1917]">{days}</span> day{days === 1 ? "" : "s"}
            </>
          ) : (
            <>
              {STAGE_LABEL[app.stage ?? "applied"]} · {days === 0 ? "today" : `${days}d ago`}
            </>
          )}
          {app.applied_via && <> · {CHANNEL_LABEL[app.applied_via as ApplyChannel]}</>}
        </div>
      </button>
      <div className="mt-1.5 flex items-center justify-between gap-2">
        <div className="flex items-center gap-1">
          {app.checkin_due && (
            <span className="rounded-full border border-[#EED9A4] bg-[#FDF6E3] px-1.5 py-0.5 text-[10px] font-semibold text-[#9A6300]">
              Check in
            </span>
          )}
          <GhostBadge risk={app.ghost_risk} />
        </div>
        <select
          aria-label={`Move ${app.company} ${app.title} to`}
          value=""
          disabled={busy}
          onChange={(e) => {
            if (e.target.value) onMove(e.target.value as AppStage);
          }}
          className="rounded-[6px] border border-[#E3DFD6] bg-[#FAF9F5] px-1.5 py-0.5 text-[11px] text-[#6B655D] opacity-80 group-hover:opacity-100"
        >
          <option value="">Move to…</option>
          {MOVE_OPTIONS.filter((s) => s !== app.stage).map((s) => (
            <option key={s} value={s}>
              {STAGE_LABEL[s]}
            </option>
          ))}
        </select>
      </div>
    </li>
  );
}

export default function FileMovementPage() {
  const { refreshSummary } = useOffice();
  const [items, setItems] = useState<Application[]>([]);
  const [stats, setStats] = useState<ApplicationStats | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [q, setQ] = useState("");
  const [busy, setBusy] = useState(false);
  const [showClosed, setShowClosed] = useState(false);
  const [dragOver, setDragOver] = useState<Desk | null>(null);
  const [drawerJobId, setDrawerJobId] = useState<string | null>(null);
  const [checkinKey, setCheckinKey] = useState(0);

  const load = useCallback(async () => {
    setError(null);
    try {
      const [list, st] = await Promise.all([appsApi.list(), appsApi.stats()]);
      setItems(list.items ?? []);
      setStats(st);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not load your applications");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const filtered = useMemo(() => {
    const term = q.trim().toLowerCase();
    if (!term) return items;
    return items.filter((i) => i.company.toLowerCase().includes(term) || i.title.toLowerCase().includes(term));
  }, [items, q]);

  const byDesk = useMemo(() => {
    const m: Record<Desk, Application[]> = { applied: [], replied: [], interview: [], offer: [], closed: [] };
    filtered.forEach((i) => m[i.desk].push(i));
    return m;
  }, [filtered]);

  async function move(jobId: string, stage: AppStage) {
    setBusy(true);
    setError(null);
    try {
      await appsApi.addEvent(jobId, stage);
      await load();
      setCheckinKey((k) => k + 1);
      refreshSummary();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not move that file");
    } finally {
      setBusy(false);
    }
  }

  const empty = !loading && items.length === 0;

  return (
    <div className="mx-auto max-w-[1440px] space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-[20px] font-semibold tracking-[-0.02em] text-[#1C1917]">File Movement</h1>
          <p className="text-[12.5px] text-[#6B655D]">
            Every application is a file moving across desks. Drag a card, or use its Move menu.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <label className="relative">
            <Search className="pointer-events-none absolute left-2 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[#9A9389]" />
            <input
              value={q}
              onChange={(e) => setQ(e.target.value)}
              placeholder="Find a company or role"
              aria-label="Find a company or role"
              className="w-[220px] rounded-[8px] border border-[#E3DFD6] bg-[#FFFFFF] py-1.5 pl-7 pr-2.5 text-[12.5px] text-[#1C1917] placeholder:text-[#9A9389] focus:border-[#E6A82E] focus:outline-none"
            />
          </label>
          {stats && stats.offers > 0 && (
            <ShareCardButton
              label="Share my offer"
              filename="ysy-offer.png"
              spec={{ kind: "offer", applied: stats.applied_total, replies: stats.replied, offers: stats.offers }}
            />
          )}
        </div>
      </div>

      {stats && stats.applied_total > 0 && (
        <div className="grid grid-cols-2 gap-2 md:grid-cols-5">
          <Stat label="Applied" value={String(stats.applied_total)} />
          <Stat
            label="Replies"
            value={String(stats.replied)}
            hint={stats.applied_total ? `${pct(stats.reply_rate)} of applications` : undefined}
          />
          <Stat
            label="Time to reply"
            value={stats.median_days_to_reply == null ? "–" : `${stats.median_days_to_reply}d`}
            hint="median, first reply"
          />
          <Stat label="Tests & interviews" value={String(stats.interviews)} hint={`${stats.offers} offer${stats.offers === 1 ? "" : "s"}`} />
          <Stat
            label="Best channel"
            value={stats.best_channel ? CHANNEL_LABEL[stats.best_channel] : "–"}
            hint={stats.best_channel ? "most replies per application" : "needs 3+ applications per channel"}
          />
        </div>
      )}

      <CheckinList key={checkinKey} onOpenJob={setDrawerJobId} onChanged={() => void load()} title="Did they reply?" />

      {error && (
        <div className="rounded-[8px] border border-[#F3C6C6] bg-[#FDECEC] px-3.5 py-2 text-[12.5px] text-[#B42318]">{error}</div>
      )}

      {loading ? (
        <div className="grid grid-cols-1 gap-3 md:grid-cols-4">
          {OPEN_DESKS.map((d) => (
            <div key={d} className="h-[280px] rounded-[10px] bg-[#EFECE5]" />
          ))}
        </div>
      ) : empty ? (
        <section className="flex flex-col items-center gap-3 rounded-[10px] border border-[#E3DFD6] bg-[#FFFFFF] px-6 py-14 text-center">
          <AgentAvatar agentId="collector_sahab" status="sleeping" size="lg" />
          <h2 className="font-serif text-[20px] font-bold text-[#1C1917]">No files moving yet</h2>
          <p className="max-w-[440px] text-[12.5px] text-[#6B655D]">
            When you apply to a job, set its status to <span className="font-medium text-[#1C1917]">Applied</span>. YSY opens a file,
            asks whether they replied after 7, 14 and 30 days, and drafts a polite follow-up for you.
          </p>
          <Link
            href="/jobs?status=saved"
            className="rounded-[8px] bg-[#E6A82E] px-3 py-1.5 text-[12px] font-semibold text-[#1C1917] hover:bg-[#D4961F]"
          >
            Open saved jobs
          </Link>
        </section>
      ) : (
        <>
          <div className="grid grid-cols-1 gap-3 md:grid-cols-4">
            {OPEN_DESKS.map((desk) => {
              const dropStage = DROP_STAGE[desk];
              return (
                <section
                  key={desk}
                  aria-label={`${DESK_LABEL[desk]} desk`}
                  onDragOver={(e) => {
                    if (!dropStage) return;
                    e.preventDefault();
                    setDragOver(desk);
                  }}
                  onDragLeave={() => setDragOver((d) => (d === desk ? null : d))}
                  onDrop={(e) => {
                    setDragOver(null);
                    const jobId = e.dataTransfer.getData("text/ysy-job");
                    if (!jobId || !dropStage) return;
                    const app = items.find((i) => i.job_id === jobId);
                    if (app && app.desk !== desk) void move(jobId, dropStage);
                  }}
                  className={`flex min-h-[220px] flex-col rounded-[10px] border p-2.5 ${
                    dragOver === desk ? "border-[#E6A82E] bg-[#FDF6E3]" : "border-[#E3DFD6] bg-[#FAF9F5]"
                  }`}
                >
                  <div className="mb-2 flex items-center justify-between px-0.5">
                    <h2 className="text-[12px] font-semibold uppercase tracking-[0.08em] text-[#6B655D]">{DESK_LABEL[desk]}</h2>
                    <span className="font-mono text-[12px] font-semibold text-[#1C1917]">{byDesk[desk].length}</span>
                  </div>
                  {byDesk[desk].length === 0 ? (
                    <p className="px-1 text-[11.5px] text-[#9A9389]">
                      {desk === "applied" ? "Nothing waiting." : dropStage ? "Drop a file here." : ""}
                    </p>
                  ) : (
                    <ul className="space-y-2">
                      {byDesk[desk].map((app) => (
                        <FileCard
                          key={app.job_id}
                          app={app}
                          busy={busy}
                          onOpen={() => setDrawerJobId(app.job_id)}
                          onMove={(st) => void move(app.job_id, st)}
                        />
                      ))}
                    </ul>
                  )}
                </section>
              );
            })}
          </div>

          <section className="rounded-[10px] border border-[#E3DFD6] bg-[#FFFFFF]">
            <button
              type="button"
              onClick={() => setShowClosed((v) => !v)}
              aria-expanded={showClosed}
              className="flex w-full items-center justify-between px-4 py-2.5 text-left"
            >
              <span className="flex items-center gap-1.5 text-[13px] font-semibold text-[#1C1917]">
                {showClosed ? <ChevronDown className="h-4 w-4" /> : <ChevronRight className="h-4 w-4" />}
                Closed files
              </span>
              <span className="text-[11.5px] text-[#6B655D]">
                {byDesk.closed.length} · rejected, no reply, withdrawn or scam
              </span>
            </button>
            {showClosed && (
              <div className="border-t border-[#ECE8E0] p-3">
                {byDesk.closed.length === 0 ? (
                  <p className="text-[12px] text-[#9A9389]">No closed files.</p>
                ) : (
                  <ul className="grid grid-cols-1 gap-2 md:grid-cols-3">
                    {byDesk.closed.map((app) => (
                      <FileCard
                        key={app.job_id}
                        app={app}
                        busy={busy}
                        onOpen={() => setDrawerJobId(app.job_id)}
                        onMove={(st) => void move(app.job_id, st)}
                      />
                    ))}
                  </ul>
                )}
              </div>
            )}
          </section>
        </>
      )}

      <JobDrawer
        jobId={drawerJobId}
        initialTab="overview"
        onClose={() => {
          setDrawerJobId(null);
          void load();
          setCheckinKey((k) => k + 1);
        }}
        onStatusChanged={() => {
          refreshSummary();
        }}
      />
    </div>
  );
}
