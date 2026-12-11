"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useOffice } from "@/lib/office-context";
import { TokensCard } from "@/components/dashboard/TokensCard";
import { MorningGazette } from "@/components/dashboard/MorningGazette"; // v7 Daftar UI
import { ActiveAgentsCard } from "@/components/dashboard/ActiveAgentsCard";
import { HuntPipelineCard } from "@/components/dashboard/HuntPipelineCard";
import { AskMePanel } from "@/components/dashboard/AskMePanel";
import { JobDrawer, type DrawerTab } from "@/components/drawers/JobDrawer";

export default function HomeOfficePage() {
  const {
    summary,
    agents,
    sseConnected,
    activeHunt,
    huntTriggering,
    triggerMorningHunt,
    refreshSummary,
  } = useOffice();

  const [drawerJobId, setDrawerJobId] = useState<string | null>(null);
  const [drawerTab, setDrawerTab] = useState<DrawerTab>("pa_sir");
  const [askMeRefresh, setAskMeRefresh] = useState(0);

  const latestHunt = activeHunt ?? summary?.latest_hunt ?? null;
  const profileConfigured = summary ? summary.profile_configured : true;

  return (
    <div className="mx-auto max-w-[1440px] space-y-5">
      {/* Compact warm-mustard notice bar when profile/resume is not yet configured */}
      {summary && !profileConfigured && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-[10px] border border-[#E6A82E] bg-[#FDF6E3] px-4 py-2.5">
          <div className="flex items-center gap-2.5 text-[13px] text-[#1C1917]">
            <span className="inline-block h-2 w-2 shrink-0 rounded-full bg-[#E6A82E]" />
            <span>
              <strong className="font-semibold">Resume not uploaded yet.</strong> Upload your resume in{" "}
              <span className="font-medium">Profile &amp; Memory</span> so Vidhayak Ji and PA Sir can score roles accurately.
            </span>
          </div>
          <Link
            href="/profile"
            className="shrink-0 rounded-[8px] bg-[#E6A82E] px-3 py-1 text-[12px] font-semibold text-[#1C1917] hover:bg-[#D4961F]"
          >
            Go to Profile &amp; Memory →
          </Link>
        </div>
      )}

      {/* Compact office summary strip */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-[20px] font-semibold tracking-[-0.02em] text-[#1C1917]">
            Home Office
          </h1>
          <p className="text-[12.5px] text-[#6B655D]">
            Yuva Sangrakshan Yojana · Your job-hunt daftar
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2 text-[12px]">
          <Link
            href="/jobs"
            className="inline-flex items-center gap-1.5 rounded-[8px] border border-[#E3DFD6] bg-[#FFFFFF] px-3 py-1.5 text-[#1C1917] hover:bg-[#EFECE5]"
          >
            <span className="text-[#6B655D]">Jobs</span>
            <span className="font-mono font-semibold tabular-nums">
              {summary?.counts.jobs_total ?? 0}
            </span>
          </Link>
          <Link
            href="/jobs?window=today"
            className="inline-flex items-center gap-1.5 rounded-[8px] border border-[#E3DFD6] bg-[#FFFFFF] px-3 py-1.5 text-[#1C1917] hover:bg-[#EFECE5]"
          >
            <span className="text-[#6B655D]">Today</span>
            <span className="font-mono font-semibold text-[#1E7A44] tabular-nums">
              {summary?.counts.jobs_today ?? 0}
            </span>
          </Link>
          <Link
            href="/jobs?status=saved"
            className="inline-flex items-center gap-1.5 rounded-[8px] border border-[#E3DFD6] bg-[#FFFFFF] px-3 py-1.5 text-[#1C1917] hover:bg-[#EFECE5]"
          >
            <span className="text-[#6B655D]">Saved</span>
            <span className="font-mono font-semibold text-[#9A6300] tabular-nums">
              {summary?.counts.jobs_saved ?? 0}
            </span>
          </Link>
        </div>
      </div>

      {/* Main 2-column desktop control-room layout */}
      <div className="grid grid-cols-1 gap-5 xl:grid-cols-[minmax(0,1fr)_380px]">
        {/* Left / Center Column */}
        <div className="space-y-5">
          {/* v6.1.0: the hunt's results lead; token usage is a secondary strip */}
          <div data-tour="home-tokens" className="space-y-3">
            <MorningGazette
              summary={summary}
              activeHunt={activeHunt}
              huntTriggering={huntTriggering}
              onRunHunt={() => {
                void triggerMorningHunt().catch(() => undefined);
              }}
              onOpenJob={(jobId) => {
                setDrawerTab("overview");
                setDrawerJobId(jobId);
              }}
            />
            <TokensCard compact tokens={summary?.tokens ?? null} agents={agents} />
          </div>

          {/* Lower Split: 2 cards side-by-side */}
          <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
            <ActiveAgentsCard agents={agents} sseConnected={sseConnected} />
            <div data-tour="home-hunt">
              <HuntPipelineCard
                latestHunt={latestHunt}
                triggering={huntTriggering}
                onRunHunt={triggerMorningHunt}
              />
            </div>
          </div>
        </div>

        {/* Right Tall Column: Ask me Panel */}
        <div data-tour="home-askme">
          <AskMePanel
            refreshSignal={askMeRefresh}
            pendingCount={summary?.counts.ask_me_pending ?? 0}
            onOpenJob={(jobId, tab = "pa_sir") => {
              setDrawerTab(tab);
              setDrawerJobId(jobId);
            }}
            onResolved={() => {
              refreshSummary();
            }}
          />
        </div>
      </div>

      {/* Slide-over PA Sir Job Drawer */}
      <JobDrawer
        jobId={drawerJobId}
        initialTab={drawerTab}
        onClose={() => setDrawerJobId(null)}
        onStatusChanged={() => {
          setAskMeRefresh((n) => n + 1);
          refreshSummary();
        }}
      />
    </div>
  );
}
