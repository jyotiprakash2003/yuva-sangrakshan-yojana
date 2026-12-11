"use client";

import React from "react";
import { AgentAvatar } from "@/components/agents/AgentAvatar";
import type { AgentOut } from "@/lib/types";

interface ActiveAgentsCardProps {
  agents: AgentOut[];
  sseConnected: boolean;
}

const ROLE_TAG_STYLES: Record<string, { bg: string; text: string }> = {
  orchestrator: { bg: "#FEF3DC", text: "#9A6300" },
  scraper: { bg: "#EAF6EE", text: "#1E7A44" },
  assistant: { bg: "#EAF2FB", text: "#1D4E89" },
};

const STATUS_STYLES: Record<string, { bg: string; text: string; dot: string; label: string }> = {
  working: { bg: "#EAF6EE", text: "#1E7A44", dot: "#22A055", label: "Working" },
  sleeping: { bg: "#F1EFEA", text: "#78716C", dot: "#A8A29E", label: "Idle" },
  attention: { bg: "#FEF3DC", text: "#9A6300", dot: "#E6A82E", label: "Needs Review" },
  error: { bg: "#FDECEC", text: "#B42318", dot: "#D92D20", label: "Error" },
};

export function ActiveAgentsCard({ agents, sseConnected }: ActiveAgentsCardProps) {
  const workingCount = agents.filter((a) => a.status === "working").length;
  const activeAgents = agents.filter(
    (a) => a.status === "working" || a.status === "attention" || a.status === "error"
  );
  const idleAgents = agents.filter((a) => a.status === "sleeping");

  return (
    <section
      className="flex flex-col justify-between rounded-[10px] border border-[#E3DFD6] bg-[#FFFFFF] p-5"
      aria-label="Active agents"
    >
      <div>
        <div className="flex items-center justify-between border-b border-[#ECE8E0] pb-3">
          <div className="flex items-center gap-2">
            <h2 className="text-[15px] font-semibold tracking-[-0.01em] text-[#1C1917]">
              Active now
            </h2>
            <span
              className="inline-flex items-center gap-1.5 rounded-full px-2 py-0.5 text-[11px] font-medium"
              style={
                sseConnected
                  ? { backgroundColor: "#EAF6EE", color: "#1E7A44" }
                  : { backgroundColor: "#F1EFEA", color: "#78716C" }
              }
            >
              <span
                className="h-1.5 w-1.5 rounded-full"
                style={{ backgroundColor: sseConnected ? "#22A055" : "#A8A29E" }}
              />
              Live
            </span>
          </div>
          <span className="font-mono text-[11px] text-[#9A9389] tabular-nums">
            {workingCount}/{agents.length || 3} busy
          </span>
        </div>

        {activeAgents.length > 0 ? (
          <div className="mt-3.5 space-y-2.5">
            {activeAgents.map((agent) => {
              const roleStyle = ROLE_TAG_STYLES[agent.role_badge] ?? {
                bg: "#F1EFEA",
                text: "#6B655D",
              };
              const st = STATUS_STYLES[agent.status] ?? STATUS_STYLES.working;
              return (
                <div
                  key={agent.id}
                  className="flex items-start gap-3 rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] p-3"
                >
                  <AgentAvatar agentId={agent.id} status={agent.status} size="md" />
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span className="text-[13.5px] font-semibold text-[#1C1917]">
                        {agent.display_name}
                      </span>
                      <span
                        className="rounded-full px-2 py-0.5 text-[10.5px] font-medium"
                        style={{ backgroundColor: roleStyle.bg, color: roleStyle.text }}
                      >
                        {agent.role}
                      </span>
                      <span
                        className="ml-auto inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10.5px] font-medium"
                        style={{ backgroundColor: st.bg, color: st.text }}
                      >
                        <span
                          className="h-1.5 w-1.5 rounded-full"
                          style={{ backgroundColor: st.dot }}
                        />
                        {st.label}
                      </span>
                    </div>
                    <p className="mt-1 truncate text-[12.5px] text-[#6B655D]">
                      {agent.current_task || agent.last_error || "Working on office duties..."}
                    </p>
                    <div className="mt-1 font-mono text-[11px] text-[#9A9389]">
                      {agent.cli_provider === "claude_code" ? "Claude Code" : "Antigravity"} ·{" "}
                      {agent.model_id}
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        ) : (
          <div className="mt-4 flex flex-col items-center justify-center rounded-[8px] border border-dashed border-[#E3DFD6] bg-[#FAF9F5] px-4 py-6 text-center">
            <div className="flex items-center gap-3">
              {agents.map((agent) => (
                <AgentAvatar
                  key={agent.id}
                  agentId={agent.id}
                  status="sleeping"
                  size="sm"
                />
              ))}
            </div>
            <p className="mt-3 text-[13px] font-medium text-[#1C1917]">
              Office is calm right now
            </p>
            <p className="mt-0.5 text-[12px] text-[#6B655D]">
              All officers are resting at their desks until the next hunt or request.
            </p>
          </div>
        )}
      </div>

      {/* v7 Lokpal: always on duty, rule-based, uses no AI tokens */}
      <div className="mt-3 flex items-center gap-2.5 rounded-[8px] border border-[#ECE8E0] bg-[#FAF9F5] px-3 py-2">
        <AgentAvatar agentId="lokpal" size="sm" />
        <div className="min-w-0 flex-1">
          <div className="text-[12.5px] font-semibold text-[#1C1917]">Lokpal</div>
          <div className="truncate text-[11.5px] text-[#6B655D]">Checks every job for scams and ghost postings · rule-based, no AI</div>
        </div>
        <span className="rounded-full border border-[#C9E8D4] bg-[#EAF6EE] px-2 py-0.5 text-[10.5px] font-medium text-[#1E7A44]">
          On duty
        </span>
      </div>

      {/* Footer: Not working list */}
      <div className="mt-4 border-t border-[#ECE8E0] pt-3 text-[12px] text-[#6B655D]">
        {idleAgents.length > 0 ? (
          <div className="flex flex-wrap items-center gap-1.5">
            <span className="font-medium text-[#9A9389]">Not working:</span>
            <span>
              {idleAgents.map((a) => a.display_name).join(", ")} idle
            </span>
          </div>
        ) : (
          <div className="text-[#1E7A44]">All office officers are currently active.</div>
        )}
      </div>
    </section>
  );
}
