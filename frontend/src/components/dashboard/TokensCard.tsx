"use client";

import React from "react";
import type { AgentId, AgentOut, DashboardSummary } from "@/lib/types";

interface TokensCardProps {
  tokens: DashboardSummary["tokens"] | null;
  agents: AgentOut[];
  /** v6.1.0: one-line secondary strip for Home Office (the hunt results lead the page). */
  compact?: boolean;
}

function TokensStrip({ tokens, agents }: { tokens: DashboardSummary["tokens"] | null; agents: AgentOut[] }) {
  const perAgent = tokens?.per_agent ?? { vidhayak_ji: 0, collector_sahab: 0, pa_sir: 0 };
  const perMinute = tokens?.per_minute ?? 0;
  const active = perMinute > 0 || agents.some((a) => a.status === "working");
  const agentMap = new Map(agents.map((a) => [a.id, a] as const));
  return (
    <section
      className="flex flex-wrap items-center gap-x-5 gap-y-2 rounded-[10px] border border-[#E3DFD6] bg-[#FFFFFF] px-4 py-2.5"
      aria-label="Token usage"
    >
      <div className="flex items-center gap-2">
        <span
          className="inline-block h-2 w-2 rounded-full"
          style={{ backgroundColor: active ? "#22A055" : "#A8A29E" }}
        />
        <span className="text-[12.5px] font-semibold text-[#1C1917]">Tokens</span>
        <span className="font-mono text-[11px] text-[#9A9389]">
          {tokens === null ? "Loading…" : active ? `${perMinute.toFixed(1)}/min` : "idle"}
        </span>
      </div>
      <div className="flex items-baseline gap-1.5 text-[12px]">
        <span className="text-[#9A9389]">Today</span>
        <span className="font-mono font-medium tabular-nums text-[#1C1917]">{formatNumber(tokens?.today)}</span>
      </div>
      <div className="flex items-baseline gap-1.5 text-[12px]">
        <span className="text-[#9A9389]">This week</span>
        <span className="font-mono font-medium tabular-nums text-[#1C1917]">{formatNumber(tokens?.this_week)}</span>
      </div>
      <div className="ml-auto flex flex-wrap items-center gap-3 text-[11.5px] text-[#6B655D]">
        {AGENT_ORDER.map(({ id, fallbackName, dotColor }) => (
          <span key={id} className="inline-flex items-center gap-1.5">
            <span
              className="h-1.5 w-1.5 rounded-full"
              style={{ backgroundColor: agentMap.get(id)?.status === "working" ? dotColor : "#A8A29E" }}
            />
            {agentMap.get(id)?.display_name ?? fallbackName}
            <span className="font-mono tabular-nums text-[#1C1917]">{formatNumber(perAgent[id] ?? 0)}</span>
          </span>
        ))}
      </div>
    </section>
  );
}

const AGENT_ORDER: { id: AgentId; fallbackName: string; dotColor: string }[] = [
  { id: "vidhayak_ji", fallbackName: "Vidhayak Ji", dotColor: "#E6A82E" },
  { id: "collector_sahab", fallbackName: "Collector Sahab", dotColor: "#22A055" },
  { id: "pa_sir", fallbackName: "PA Sir", dotColor: "#1D4E89" },
];

function formatNumber(n: number | undefined | null): string {
  if (typeof n !== "number" || Number.isNaN(n)) return "0";
  return n.toLocaleString("en-US");
}

function getCellStyle(tokens: number, maxTokens: number, agentId: string | null): React.CSSProperties {
  if (!tokens || tokens <= 0) {
    return { backgroundColor: "var(--ysy-muted-surface)", borderColor: "var(--ysy-border)" };
  }
  const intensity = maxTokens > 0 ? Math.min(1, tokens / maxTokens) : 1;
  if (agentId === "collector_sahab") {
    return {
      backgroundColor: intensity > 0.6 ? "#22A055" : intensity > 0.25 ? "#6AC48B" : "#C5E8D1",
      borderColor: "#1E7A44",
    };
  }
  if (agentId === "pa_sir") {
    return {
      backgroundColor: intensity > 0.6 ? "#1D4E89" : intensity > 0.25 ? "#5D8BC2" : "#C6DAF2",
      borderColor: "#1D4E89",
    };
  }
  return {
    backgroundColor: intensity > 0.6 ? "#D4961F" : intensity > 0.25 ? "#E6A82E" : "#F6DC9E",
    borderColor: "#D4961F",
  };
}

export function TokensCard({ tokens, agents, compact = false }: TokensCardProps) {
  if (compact) return <TokensStrip tokens={tokens} agents={agents} />;
  if (tokens === null) {
    return (
      <section
        className="rounded-[10px] border border-[#E3DFD6] bg-[#FFFFFF] p-5"
        aria-label="Tokens usage loading"
      >
        <div className="flex flex-wrap items-baseline justify-between gap-2 border-b border-[#ECE8E0] pb-3">
          <div>
            <h2 className="text-[15px] font-semibold tracking-[-0.01em] text-[#1C1917]">
              Tokens
            </h2>
            <p className="text-[12px] text-[#6B655D]">
              Fastest first. Each cell is one minute.
            </p>
          </div>
          <span className="font-mono text-[11px] text-[#9A9389]">Loading…</span>
        </div>
        <div className="mt-4 grid grid-cols-1 gap-5 md:grid-cols-[minmax(0,1fr)_240px]">
          <div className="space-y-4">
            <div className="h-10 w-56 rounded-[8px] bg-[#EFECE5]" />
            <div className="flex flex-wrap gap-2">
              <div className="h-8 w-36 rounded-[8px] bg-[#EFECE5]" />
              <div className="h-8 w-36 rounded-[8px] bg-[#EFECE5]" />
              <div className="h-8 w-28 rounded-[8px] bg-[#EFECE5]" />
            </div>
          </div>
          <div className="h-28 rounded-[8px] bg-[#EFECE5]" />
        </div>
      </section>
    );
  }

  const today = tokens.today ?? 0;
  const fiveHours = tokens.five_hours ?? 0;
  const thisWeek = tokens.this_week ?? 0;
  const perMinute = tokens.per_minute ?? 0;
  const perAgent = tokens.per_agent ?? { vidhayak_ji: 0, collector_sahab: 0, pa_sir: 0 };
  const cells =
    tokens.timeline_cells && tokens.timeline_cells.length > 0
      ? tokens.timeline_cells.slice(-30)
      : Array.from({ length: 30 }, (_, i) => ({
          minute_label: `-${30 - i}m`,
          tokens: 0,
          agent_id: null,
        }));

  const maxCellTokens = cells.reduce((acc, c) => (c.tokens > acc ? c.tokens : acc), 0);
  const anyActiveTokens = maxCellTokens > 0 || perMinute > 0;

  const agentMap = new Map<string, AgentOut>();
  for (const a of agents) {
    agentMap.set(a.id, a);
  }

  return (
    <section
      className="rounded-[10px] border border-[#E3DFD6] bg-[#FFFFFF] p-5"
      aria-label="Tokens usage"
    >
      <div className="flex flex-wrap items-baseline justify-between gap-2 border-b border-[#ECE8E0] pb-3">
        <div>
          <h2 className="text-[15px] font-semibold tracking-[-0.01em] text-[#1C1917]">
            Tokens
          </h2>
          <p className="text-[12px] text-[#6B655D]">
            Fastest first. Each cell is one minute.
          </p>
        </div>
        <div className="flex items-center gap-2 text-[11px] font-mono text-[#6B655D]">
          <span
            className="inline-block h-2 w-2 rounded-full"
            style={{ backgroundColor: anyActiveTokens ? "#22A055" : "#A8A29E" }}
          />
          <span>{anyActiveTokens ? `${perMinute.toFixed(1)} tok/min` : "Idle"}</span>
        </div>
      </div>

      <div className="mt-4 grid grid-cols-1 gap-5 md:grid-cols-[minmax(0,1fr)_240px]">
        {/* Left: Primary counter + secondary metrics + per-agent breakdown */}
        <div className="flex flex-col justify-between gap-4">
          <div className="flex flex-wrap items-end gap-x-8 gap-y-3">
            <div>
              <div className="text-[11px] font-medium uppercase tracking-[0.06em] text-[#9A9389]">
                Today
              </div>
              <div className="mt-0.5 font-mono text-[32px] font-semibold leading-none tracking-[-0.02em] text-[#1C1917] tabular-nums">
                {formatNumber(today)}
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-6 pb-0.5">
              <div>
                <div className="text-[11px] text-[#9A9389]">5 hours</div>
                <div className="font-mono text-[14px] font-medium text-[#1C1917] tabular-nums">
                  {formatNumber(fiveHours)}
                </div>
              </div>
              <div className="h-6 w-px bg-[#ECE8E0]" />
              <div>
                <div className="text-[11px] text-[#9A9389]">This week</div>
                <div className="font-mono text-[14px] font-medium text-[#1C1917] tabular-nums">
                  {formatNumber(thisWeek)}
                </div>
              </div>
              <div className="h-6 w-px bg-[#ECE8E0]" />
              <div>
                <div className="text-[11px] text-[#9A9389]">Now /min</div>
                <div className="font-mono text-[14px] font-medium text-[#1C1917] tabular-nums">
                  {perMinute.toFixed(1)}
                </div>
              </div>
            </div>
          </div>

          {/* Per-agent quiet/active breakdown */}
          <div className="flex flex-wrap items-center gap-2 pt-1">
            {AGENT_ORDER.map(({ id, fallbackName, dotColor }) => {
              const agent = agentMap.get(id);
              const count = perAgent[id] ?? 0;
              const isWorking = agent?.status === "working";
              return (
                <div
                  key={id}
                  className="inline-flex items-center gap-2 rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] px-2.5 py-1.5 text-[12px]"
                >
                  <span
                    className="h-2 w-2 rounded-full"
                    style={{ backgroundColor: isWorking ? dotColor : "#A8A29E" }}
                  />
                  <span className="font-medium text-[#1C1917]">
                    {agent?.display_name ?? fallbackName}
                  </span>
                  <span className="font-mono text-[11.5px] text-[#6B655D] tabular-nums">
                    {formatNumber(count)}
                  </span>
                  <span
                    className="rounded-full px-1.5 py-0.5 text-[10px] font-medium"
                    style={
                      isWorking
                        ? { backgroundColor: "#EAF6EE", color: "#1E7A44" }
                        : { backgroundColor: "#F1EFEA", color: "#78716C" }
                    }
                  >
                    {isWorking ? "active" : "quiet"}
                  </span>
                </div>
              );
            })}
          </div>
        </div>

        {/* Right: 30-cell minimalist timeline grid */}
        <div className="flex flex-col justify-between rounded-[8px] border border-[#ECE8E0] bg-[#FAF9F5] p-3">
          <div className="flex items-center justify-between text-[11px] text-[#9A9389]">
            <span>Last 30 min</span>
            <span className="font-mono">{cells[cells.length - 1]?.minute_label ?? "now"}</span>
          </div>

          {!anyActiveTokens ? (
            <div className="my-2">
              <div className="grid grid-cols-10 gap-1.5" aria-hidden="true">
                {cells.map((cell, idx) => (
                  <div
                    key={`${cell.minute_label}-${idx}`}
                    title={`${cell.minute_label}: 0 tokens`}
                    className="h-3.5 w-full rounded-[3px] border border-[#E3DFD6] bg-[#EFECE5]"
                  />
                ))}
              </div>
              <p className="mt-2.5 text-center text-[11.5px] text-[#6B655D]">
                No agent is using tokens right now.
              </p>
            </div>
          ) : (
            <div className="my-2">
              <div className="grid grid-cols-10 gap-1.5">
                {cells.map((cell, idx) => (
                  <div
                    key={`${cell.minute_label}-${idx}`}
                    title={`${cell.minute_label}: ${formatNumber(cell.tokens)} tokens${
                      cell.agent_id ? ` (${cell.agent_id})` : ""
                    }`}
                    className="h-4 w-full rounded-[3px] border transition-colors"
                    style={getCellStyle(cell.tokens, maxCellTokens, cell.agent_id)}
                  />
                ))}
              </div>
              <div className="mt-2 flex items-center justify-between font-mono text-[10px] text-[#9A9389]">
                <span>{cells[0]?.minute_label ?? "-30m"}</span>
                <span>peak {formatNumber(maxCellTokens)}/m</span>
              </div>
            </div>
          )}
        </div>
      </div>
    </section>
  );
}
