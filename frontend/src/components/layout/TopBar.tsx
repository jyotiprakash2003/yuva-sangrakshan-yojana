"use client";

import React, { useEffect, useState } from "react";
import { usePathname } from "next/navigation";
import { Activity, Clock, Moon, Radio, Sun } from "lucide-react";
import { useOffice } from "@/lib/office-context";
import { parseUtcDate } from "@/lib/format";

const PAGE_TITLES: Record<string, string> = {
  "/": "Office Overview",
  "/jobs": "Jobs Ledger",
  "/inbox": "Inbox / Ask Me",
  "/automations": "Automations",
  "/profile": "Profile & Memory",
  "/settings": "Settings",
};

function getPageTitle(pathname: string): string {
  if (PAGE_TITLES[pathname]) return PAGE_TITLES[pathname];
  for (const [prefix, title] of Object.entries(PAGE_TITLES)) {
    if (prefix !== "/" && pathname.startsWith(prefix)) {
      return title;
    }
  }
  return "Yuva Sangrakshan Yojana";
}

function formatHuntTimestamp(iso?: string | null): string {
  const dt = parseUtcDate(iso);
  if (!dt) return "No hunt yet";
  return dt.toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function TopBar() {
  const pathname = usePathname();
  const {
    theme,
    toggleTheme,
    summary,
    agents,
    harnessStatus,
    sseConnected,
    activeHunt,
  } = useOffice();
  const [clockText, setClockText] = useState<string>("--:--:--");

  useEffect(() => {
    const update = () => {
      setClockText(
        new Date().toLocaleTimeString(undefined, {
          hour: "2-digit",
          minute: "2-digit",
          second: "2-digit",
          hour12: false,
        })
      );
    };
    update();
    const timer = setInterval(update, 1000);
    return () => clearInterval(timer);
  }, []);

  const agyReady =
    harnessStatus?.antigravity?.installed ??
    summary?.harness?.antigravity_ready ??
    false;
  const claudeReady =
    harnessStatus?.claude_code?.installed ??
    summary?.harness?.claude_code_ready ??
    false;
  const apiReady = Boolean(
    harnessStatus?.gemini_api?.installed ||
      harnessStatus?.openai_api?.installed ||
      harnessStatus?.anthropic_api?.installed ||
      summary?.harness?.gemini_api_ready ||
      summary?.harness?.openai_api_ready ||
      summary?.harness?.anthropic_api_ready
  );

  const workingAgents = agents.filter((a) => a.status === "working");
  const isHuntActive = activeHunt?.status === "running";

  const lastHuntTime =
    activeHunt?.finished_at ??
    activeHunt?.started_at ??
    summary?.latest_hunt?.finished_at ??
    summary?.latest_hunt?.started_at ??
    null;

  return (
    <header className="h-[52px] shrink-0 bg-[#FAF9F5] border-b border-[#E3DFD6] px-5 flex items-center justify-between gap-4">
      {/* Left: Page Title + Last Hunt */}
      <div className="flex items-center gap-3 min-w-0">
        <h1 className="text-[15px] font-semibold text-[#1C1917] tracking-[-0.01em] truncate">
          {getPageTitle(pathname)}
        </h1>

        <span className="hidden sm:inline-block h-4 w-px bg-[#E3DFD6]" />

        <div className="hidden sm:flex items-center gap-1.5 text-[11.5px] text-[#6B655D] truncate">
          <Clock className="w-3.5 h-3.5 text-[#9A9389] shrink-0" />
          <span>Last hunt:</span>
          <span className="font-mono text-[#1C1917]">
            {formatHuntTimestamp(lastHuntTime)}
          </span>
        </div>
      </div>

      {/* Right: Working indicator + CLI Pills + Live Clock */}
      <div className="flex items-center gap-2 shrink-0">
        {(workingAgents.length > 0 || isHuntActive) && (
          <div className="hidden md:flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-[#EAF6EE] border border-[#C9E8D4] text-[#1E7A44] text-[11.5px] font-medium max-w-[280px]">
            <Activity className="w-3.5 h-3.5 shrink-0" />
            <span className="truncate">
              {workingAgents.length > 0
                ? `${workingAgents[0].display_name}${
                    workingAgents[0].current_task
                      ? `: ${workingAgents[0].current_task}`
                      : " working"
                  }`
                : `Morning Hunt: ${activeHunt?.current_step || "running"}`}
            </span>
            {workingAgents.length > 1 && (
              <span className="shrink-0 font-mono text-[10.5px] px-1.5 py-0.25 rounded-full bg-[#FFFFFF] border border-[#C9E8D4] text-[#1E7A44]">
                +{workingAgents.length - 1}
              </span>
            )}
          </div>
        )}

        {/* agy CLI pill */}
        <span
          className={`inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full text-[11px] font-mono border ${
            agyReady
              ? "bg-[#EAF6EE] border-[#C9E8D4] text-[#1E7A44]"
              : "bg-[#F1EFEA] border-[#E3DFD6] text-[#78716C]"
          }`}
          title={
            harnessStatus?.antigravity?.version
              ? `Antigravity ${harnessStatus.antigravity.version}`
              : "Antigravity CLI"
          }
        >
          <span
            className={`w-1.5 h-1.5 rounded-full ${
              agyReady ? "bg-[#22A055]" : "bg-[#A8A29E]"
            }`}
          />
          agy {agyReady ? "Ready" : "Offline"}
        </span>

        {/* claude CLI pill */}
        <span
          className={`inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full text-[11px] font-mono border ${
            claudeReady
              ? "bg-[#EAF6EE] border-[#C9E8D4] text-[#1E7A44]"
              : "bg-[#F1EFEA] border-[#E3DFD6] text-[#78716C]"
          }`}
          title={
            harnessStatus?.claude_code?.version
              ? `Claude Code ${harnessStatus.claude_code.version}`
              : "Claude Code CLI"
          }
        >
          <span
            className={`w-1.5 h-1.5 rounded-full ${
              claudeReady ? "bg-[#22A055]" : "bg-[#A8A29E]"
            }`}
          />
          claude {claudeReady ? "Ready" : "Offline"}
        </span>

        {apiReady && (
          <span
            className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full text-[11px] font-mono border bg-[#EAF6EE] border-[#C9E8D4] text-[#1E7A44]"
            title="Direct HTTPS API key configured"
          >
            <span className="w-1.5 h-1.5 rounded-full bg-[#22A055]" />
            API Ready
          </span>
        )}

        {/* Theme Toggle */}
        <button
          type="button"
          onClick={toggleTheme}
          className="p-1.5 rounded-[7px] border border-[#E3DFD6] bg-[#FFFFFF] hover:bg-[#EFECE5] text-[#6B655D] hover:text-[#1C1917] transition-colors cursor-pointer"
          title={theme === "dark" ? "Switch to Light Mode" : "Switch to Dark Mode"}
          aria-label={theme === "dark" ? "Switch to Light Mode" : "Switch to Dark Mode"}
        >
          {theme === "dark" ? (
            <Sun className="w-3.5 h-3.5 text-[#E6A82E]" />
          ) : (
            <Moon className="w-3.5 h-3.5" />
          )}
        </button>

        {/* SSE live indicator + Clock */}
        <div
          className="flex items-center gap-1.5 pl-2 ml-0.5 border-l border-[#E3DFD6] text-[12px] font-mono text-[#6B655D]"
          title={sseConnected ? "Live SSE connected" : "SSE reconnecting"}
        >
          <Radio
            className={`w-3.5 h-3.5 ${
              sseConnected ? "text-[#22A055]" : "text-[#A8A29E]"
            }`}
          />
          <span className="tabular-nums text-[#1C1917]">{clockText}</span>
        </div>
      </div>
    </header>
  );
}
