"use client";

import React, { useEffect, useLayoutEffect, useRef, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Briefcase,
  Check,
  Clock,
  Home,
  Inbox,
  FolderKanban,
  Loader2,
  Play,
  Square,
  Settings,
  SlidersHorizontal,
  User,
  X,
  Zap,
} from "lucide-react";
import { useOffice } from "@/lib/office-context";
import { api } from "@/lib/api";
import { shortVersion, useAppVersion } from "@/lib/app-version";
import type { AgentOut, CLIModelInfo, CLIProvider } from "@/lib/types";
import { AgentAvatar } from "@/components/agents/AgentAvatar";

const FALLBACK_MODELS: Record<CLIProvider, CLIModelInfo[]> = {
  antigravity: [
    { id: "gemini-4-neon-medium", display_name: "Gemini 4 Neon (Medium)" },
    { id: "gemini-4-carbon-high", display_name: "Gemini 4 Carbon (High)" },
    { id: "gemini-4-carbon-low", display_name: "Gemini 4 Carbon (Low)" },
    { id: "claude-sonnet-5-5-medium", display_name: "Claude Sonnet 5.5 (Medium)" },
    { id: "claude-opus-5-5-medium", display_name: "Claude Opus 5.5 (Medium)" },
  ],
  claude_code: [
    { id: "sonnet", display_name: "Claude Sonnet (alias)" },
    { id: "opus", display_name: "Claude Opus (alias)" },
    { id: "haiku", display_name: "Claude Haiku (alias)" },
  ],
  gemini_api: [
    { id: "gemini-2.5-flash", display_name: "Gemini 2.5 Flash" },
    { id: "gemini-2.5-pro", display_name: "Gemini 2.5 Pro" },
    { id: "gemini-2.0-flash", display_name: "Gemini 2.0 Flash" },
  ],
  openai_api: [
    { id: "gpt-4o-mini", display_name: "GPT-4o mini" },
    { id: "gpt-4o", display_name: "GPT-4o" },
    { id: "o4-mini", display_name: "o4-mini" },
  ],
  anthropic_api: [
    { id: "claude-sonnet-4-5", display_name: "Claude Sonnet 4.5" },
    { id: "claude-haiku-4-5", display_name: "Claude Haiku 4.5" },
  ],
};

const ROLE_BADGE_STYLES: Record<string, string> = {
  orchestrator: "bg-[#FEF3DC] text-[#9A6300]",
  scraper: "bg-[#EAF6EE] text-[#1E7A44]",
  assistant: "bg-[#EAF2FB] text-[#1D4E89]",
};

const STATUS_DOT_COLOR: Record<string, string> = {
  working: "bg-[#22A055]",
  sleeping: "bg-[#A8A29E]",
  attention: "bg-[#E6A82E]",
  error: "bg-[#D92D20]",
};

function shortProviderLabel(provider: CLIProvider): string {
  switch (provider) {
    case "antigravity":
      return "agy";
    case "claude_code":
      return "claude";
    case "gemini_api":
      return "gemini";
    case "openai_api":
      return "openai";
    case "anthropic_api":
      return "anthropic";
    default:
      return provider;
  }
}

function AgentModelPopover({
  agent,
  triggerEl,
  onClose,
}: {
  agent: AgentOut;
  triggerEl: HTMLButtonElement | null;
  onClose: () => void;
}) {
  const { harnessStatus, updateAgentModel } = useOffice();
  const [provider, setProvider] = useState<CLIProvider>(agent.cli_provider);
  const [modelId, setModelId] = useState<string>(agent.model_id);
  const [saving, setSaving] = useState(false);
  const [pinging, setPinging] = useState(false);
  const [feedback, setFeedback] = useState<{
    ok: boolean;
    text: string;
  } | null>(null);
  const [topPx, setTopPx] = useState<number>(120);

  const popoverRef = useRef<HTMLDivElement>(null);

  // Sync local state if agent config changes externally (e.g. via SSE or Settings)
  useEffect(() => {
    setProvider(agent.cli_provider);
    setModelId(agent.model_id);
  }, [agent.cli_provider, agent.model_id]);

  // Anchor to trigger button rect and clamp cleanly within viewport bounds
  useLayoutEffect(() => {
    const reposition = () => {
      const popoverHeight = popoverRef.current?.offsetHeight || 280;
      const viewportH = window.innerHeight;
      const maxTop = Math.max(12, viewportH - popoverHeight - 12);

      if (triggerEl) {
        const rect = triggerEl.getBoundingClientRect();
        const idealTop = rect.top + rect.height / 2 - popoverHeight / 2;
        setTopPx(Math.max(12, Math.min(idealTop, maxTop)));
      } else {
        setTopPx(Math.max(12, Math.min(120, maxTop)));
      }
    };

    reposition();
    window.addEventListener("resize", reposition);
    window.addEventListener("scroll", reposition, true);
    return () => {
      window.removeEventListener("resize", reposition);
      window.removeEventListener("scroll", reposition, true);
    };
  }, [triggerEl, feedback]);

  useEffect(() => {
    const handleOutside = (e: MouseEvent) => {
      const target = e.target as Node;
      if (popoverRef.current?.contains(target)) return;
      if (triggerEl?.contains(target)) return;
      onClose();
    };
    const handleEsc = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    document.addEventListener("mousedown", handleOutside);
    document.addEventListener("keydown", handleEsc);
    return () => {
      document.removeEventListener("mousedown", handleOutside);
      document.removeEventListener("keydown", handleEsc);
    };
  }, [onClose, triggerEl]);

  const rawModels =
    harnessStatus?.[provider]?.models &&
    harnessStatus[provider].models.length > 0
      ? harnessStatus[provider].models
      : FALLBACK_MODELS[provider];

  const models: CLIModelInfo[] = rawModels.some((m) => m.id === modelId)
    ? rawModels
    : [{ id: modelId, display_name: modelId }, ...rawModels];

  const handleProviderChange = (nextProvider: CLIProvider) => {
    setProvider(nextProvider);
    setFeedback(null);
    const nextList =
      harnessStatus?.[nextProvider]?.models &&
      harnessStatus[nextProvider].models.length > 0
        ? harnessStatus[nextProvider].models
        : FALLBACK_MODELS[nextProvider];
    if (nextList.length > 0 && !nextList.some((m) => m.id === modelId)) {
      setModelId(nextList[0].id);
    }
  };

  const handleSave = async () => {
    setSaving(true);
    setFeedback(null);
    try {
      await updateAgentModel(agent.id, provider, modelId);
      setFeedback({ ok: true, text: "Model updated" });
    } catch (err) {
      setFeedback({
        ok: false,
        text: err instanceof Error ? err.message : "Failed to save",
      });
    } finally {
      setSaving(false);
    }
  };

  const handlePing = async () => {
    setPinging(true);
    setFeedback(null);
    try {
      if (provider !== agent.cli_provider || modelId !== agent.model_id) {
        await updateAgentModel(agent.id, provider, modelId);
      }
      const res = await api.pingAgent(agent.id);
      if (res.ok) {
        setFeedback({
          ok: true,
          text: `${res.latency_ms}ms · ${res.reply.slice(0, 48)}`,
        });
      } else {
        setFeedback({
          ok: false,
          text: res.error || "Ping failed",
        });
      }
    } catch (err) {
      setFeedback({
        ok: false,
        text: err instanceof Error ? err.message : "Ping failed",
      });
    } finally {
      setPinging(false);
    }
  };

  return (
    <div
      ref={popoverRef}
      className="fixed left-[256px] z-50 w-[276px] rounded-[10px] border border-[#E3DFD6] bg-[#FFFFFF] p-3"
      style={{ top: `${topPx}px` }}
    >
      <div className="flex items-center justify-between pb-2 mb-2.5 border-b border-[#ECE8E0]">
        <div className="flex items-center gap-2 min-w-0">
          <AgentAvatar agentId={agent.id} status={agent.status} size="xs" />
          <div className="min-w-0">
            <div className="text-[12.5px] font-semibold text-[#1C1917] truncate">
              {agent.display_name}
            </div>
            <div className="text-[11px] text-[#6B655D] truncate">
              Switch CLI &amp; Model
            </div>
          </div>
        </div>
        <button
          type="button"
          onClick={onClose}
          className="p-1 rounded-[6px] text-[#6B655D] hover:bg-[#EFECE5] hover:text-[#1C1917] cursor-pointer"
          aria-label="Close model switcher"
        >
          <X className="w-3.5 h-3.5" />
        </button>
      </div>

      <div className="space-y-2.5">
        <div>
          <label className="block text-[11px] font-medium uppercase tracking-wide text-[#6B655D] mb-1">
            Provider
          </label>
          <select
            value={provider}
            onChange={(e) => handleProviderChange(e.target.value as CLIProvider)}
            className="w-full rounded-[7px] border border-[#E3DFD6] bg-[#FAF9F5] px-2.5 py-1.5 text-[12px] text-[#1C1917] focus:outline-none focus:border-[#E6A82E]"
          >
            <option value="antigravity">Antigravity CLI (agy)</option>
            <option value="claude_code">Claude Code (claude)</option>
            <option value="gemini_api">Gemini API (BYOK)</option>
            <option value="openai_api">OpenAI / Compatible API</option>
            <option value="anthropic_api">Anthropic API (BYOK)</option>
          </select>
        </div>

        <div>
          <label className="block text-[11px] font-medium uppercase tracking-wide text-[#6B655D] mb-1">
            Model
          </label>
          <select
            value={modelId}
            onChange={(e) => {
              setModelId(e.target.value);
              setFeedback(null);
            }}
            className="w-full rounded-[7px] border border-[#E3DFD6] bg-[#FAF9F5] px-2.5 py-1.5 text-[12px] font-mono text-[#1C1917] focus:outline-none focus:border-[#E6A82E]"
          >
            {models.map((m) => (
              <option key={m.id} value={m.id}>
                {m.display_name || m.id}
              </option>
            ))}
          </select>
        </div>

        <div className="flex items-center gap-1.5 pt-1">
          <button
            type="button"
            disabled={saving}
            onClick={() => void handleSave()}
            className="flex-1 inline-flex items-center justify-center gap-1.5 rounded-[7px] bg-[#E6A82E] hover:bg-[#D4961F] text-[#1C1917] font-medium text-[12px] px-2.5 py-1.5 disabled:opacity-60 cursor-pointer"
          >
            {saving ? (
              <Loader2 className="w-3.5 h-3.5 animate-spin" />
            ) : (
              <Check className="w-3.5 h-3.5" />
            )}
            Apply
          </button>
          <button
            type="button"
            disabled={pinging}
            onClick={() => void handlePing()}
            className="inline-flex items-center justify-center gap-1 rounded-[7px] border border-[#E3DFD6] bg-[#FAF9F5] hover:bg-[#EFECE5] text-[#1C1917] font-medium text-[12px] px-2.5 py-1.5 disabled:opacity-60 cursor-pointer"
          >
            {pinging ? (
              <Loader2 className="w-3.5 h-3.5 animate-spin" />
            ) : (
              <Zap className="w-3.5 h-3.5 text-[#9A6300]" />
            )}
            Ping
          </button>
        </div>

        {feedback && (
          <div
            className={`text-[11px] rounded-[6px] px-2 py-1.5 border ${
              feedback.ok
                ? "bg-[#EAF6EE] border-[#C9E8D4] text-[#1E7A44]"
                : "bg-[#FDECEC] border-[#F6C8C5] text-[#B42318]"
            }`}
          >
            {feedback.text}
          </div>
        )}
      </div>
    </div>
  );
}

export function Sidebar() {
  const appVersion = useAppVersion();
  const pathname = usePathname();
  const {
    summary,
    agents,
    userProfile,
    authUser,
    activeHunt,
    huntStopping,
    stopMorningHunt,
    huntTriggering,
    triggerMorningHunt,
  } = useOffice();

  const [openPopoverAgentId, setOpenPopoverAgentId] = useState<string | null>(
    null
  );
  const [huntNotice, setHuntNotice] = useState<string | null>(null);

  const agentButtonRefs = useRef<Record<string, HTMLButtonElement | null>>({});

  const isHuntRunning = huntTriggering || activeHunt?.status === "running";

  const handleRunHunt = async () => {
    setHuntNotice(null);
    try {
      await triggerMorningHunt();
    } catch (err) {
      setHuntNotice(
        err instanceof Error ? err.message : "Could not start Morning Hunt"
      );
    }
  };

  const navItems = [
    {
      href: "/",
      label: "Home",
      icon: Home,
      badge: undefined as number | undefined,
    },
    {
      href: "/jobs",
      label: "Jobs Ledger",
      icon: Briefcase,
      badge: summary?.counts.jobs_today,
    },
    {
      href: "/applications", // v7 File Movement
      label: "File Movement",
      icon: FolderKanban,
      badge: summary?.counts.checkins_due || undefined,
      highlightBadge: (summary?.counts.checkins_due ?? 0) > 0,
    },
    {
      href: "/inbox",
      label: "Inbox / Ask Me",
      icon: Inbox,
      badge: summary?.counts.ask_me_pending,
      highlightBadge: (summary?.counts.ask_me_pending ?? 0) > 0,
    },
    {
      href: "/automations",
      label: "Automations",
      icon: Clock,
      badge: undefined as number | undefined,
    },
    {
      href: "/profile",
      label: "Profile & Memory",
      icon: User,
      badge: undefined as number | undefined,
    },
    {
      href: "/settings",
      label: "Settings",
      icon: Settings,
      badge: undefined as number | undefined,
    },
  ];

  const rawProfileName = userProfile?.full_name?.trim() || "";
  const cleanProfileName =
    rawProfileName.toLowerCase() === "director" ? "" : rawProfileName;
  const displayName =
    cleanProfileName || authUser?.full_name?.trim() || "Job Seeker";
  const cleanSublineEmail =
    authUser?.email && authUser.email !== "local@ysy.desktop"
      ? authUser.email.trim()
      : "";
  const displaySubline =
    (userProfile?.target_roles && userProfile.target_roles.length > 0
      ? userProfile.target_roles[0]
      : "") ||
    cleanSublineEmail ||
    "Configure target role";

  return (
    <aside className="w-[248px] shrink-0 h-screen bg-[#FAF9F5] border-r border-[#E3DFD6] flex flex-col select-none">
      {/* Brand header */}
      <div className="px-3.5 py-3 border-b border-[#ECE8E0] flex items-center gap-2.5">
        <AgentAvatar agentId="ysy_logo" size="sm" />
        <div className="min-w-0 flex-1">
          <div className="text-[13px] font-semibold text-[#1C1917] leading-tight truncate">
            Yuva Sangrakshan Yojana
          </div>
          <div className="flex items-center gap-1.5 mt-0.5">
            <span className="text-[10.5px] font-mono px-1.5 py-0.5 rounded-full bg-[#EFECE5] text-[#6B655D] border border-[#E3DFD6]">
              {shortVersion(appVersion) || "…"}
            </span>
            <span className="text-[11px] text-[#9A9389] truncate">
              Local Office
            </span>
          </div>
        </div>
      </div>

      {/* Primary Morning Hunt CTA */}
      <div className="px-3 pt-3 pb-2">
        <div className="flex items-stretch gap-1.5">
        <button
          type="button"
          onClick={() => void handleRunHunt()}
          disabled={isHuntRunning}
          className="min-w-0 flex-1 inline-flex items-center justify-center gap-2 rounded-[8px] bg-[#E6A82E] hover:bg-[#D4961F] text-[#1C1917] font-semibold text-[13px] px-3 py-2 border border-[#D4961F] transition-colors disabled:opacity-75 cursor-pointer"
        >
          {isHuntRunning ? (
            <>
              <Loader2 className="w-3.5 h-3.5 animate-spin" />
              <span>
                {activeHunt?.current_step
                  ? `Hunt: ${activeHunt.current_step}`
                  : "Running Hunt..."}
              </span>
            </>
          ) : (
            <>
              <Play className="w-3.5 h-3.5 fill-current" />
              <span>Run Morning Hunt</span>
            </>
          )}
        </button>
        {activeHunt?.status === "running" && (
          <button
            type="button"
            onClick={() => void stopMorningHunt()}
            disabled={huntStopping}
            title="Stop this hunt (jobs found so far are kept)"
            aria-label="Stop the running hunt"
            className="shrink-0 inline-flex items-center justify-center gap-1 rounded-[8px] border border-[#F3C6C6] bg-[#FDECEC] px-2.5 text-[12px] font-semibold text-[#B42318] hover:bg-[#F9DADA] disabled:opacity-60 cursor-pointer"
          >
            {huntStopping ? (
              <Loader2 className="w-3.5 h-3.5 animate-spin" />
            ) : (
              <Square className="w-3 h-3 fill-current" />
            )}
            <span>{huntStopping ? "Stopping" : "Stop"}</span>
          </button>
        )}
        </div>
        {huntNotice && (
          <p className="mt-1.5 text-[11px] text-[#B42318] bg-[#FDECEC] border border-[#F6C8C5] rounded-[6px] px-2 py-1">
            {huntNotice}
          </p>
        )}
      </div>

      {/* Navigation */}
      <nav className="px-2.5 py-1.5 space-y-0.5">
        {navItems.map((item) => {
          const Icon = item.icon;
          const isActive =
            item.href === "/"
              ? pathname === "/"
              : pathname.startsWith(item.href);

          return (
            <Link
              key={item.href}
              href={item.href}
              className={`flex items-center justify-between gap-2 px-2.5 py-1.5 rounded-[8px] text-[13px] transition-colors ${
                isActive
                  ? "bg-[#EFECE5] text-[#1C1917] font-semibold"
                  : "text-[#6B655D] hover:bg-[#EFECE5] hover:text-[#1C1917] font-medium"
              }`}
            >
              <span className="flex items-center gap-2.5 min-w-0">
                <Icon
                  className={`w-4 h-4 shrink-0 ${
                    isActive ? "text-[#1C1917]" : "text-[#6B655D]"
                  }`}
                />
                <span className="truncate">{item.label}</span>
              </span>
              {typeof item.badge === "number" && item.badge > 0 && (
                <span
                  className={`shrink-0 text-[11px] font-mono font-semibold px-1.5 py-0.5 rounded-full ${
                    item.highlightBadge
                      ? "bg-[#FEF3DC] text-[#9A6300] border border-[#E6A82E]"
                      : "bg-[#FFFFFF] text-[#6B655D] border border-[#E3DFD6]"
                  }`}
                >
                  {item.badge}
                </span>
              )}
            </Link>
          );
        })}
        {/* v6 ats: Paste any job entry point */}
        <Link
          href="/jobs?paste=1"
          className="flex items-center gap-2.5 px-2.5 py-1.5 rounded-[8px] text-[13px] font-medium text-[#9A6300] hover:bg-[#FDF6E3]"
        >
          <span className="w-4 text-center text-[15px] leading-none" aria-hidden="true">+</span>
          <span className="truncate">Paste a job</span>
        </Link>
      </nav>

      {/* MAIN OFFICE agents list */}
      <div
        className="mt-2 pt-2.5 px-2.5 border-t border-[#ECE8E0] flex-1 overflow-y-auto"
        data-tour="sidebar-agents"
      >
        <div className="px-2 mb-2 flex items-center justify-between">
          <span className="text-[11px] font-semibold uppercase tracking-[0.06em] text-[#9A9389]">
            MAIN OFFICE
          </span>
          <span className="text-[10.5px] font-mono text-[#9A9389]">
            {agents.filter((a) => a.status === "working").length}/
            {agents.length} active
          </span>
        </div>

        <div className="space-y-1">
          {agents.map((agent) => {
            const roleBadgeClass =
              ROLE_BADGE_STYLES[agent.role_badge] ??
              "bg-[#EFECE5] text-[#6B655D]";
            const dotClass =
              STATUS_DOT_COLOR[agent.status] ?? "bg-[#A8A29E]";
            const isPopoverOpen = openPopoverAgentId === agent.id;

            return (
              <div key={agent.id} className="relative">
                <button
                  ref={(el) => {
                    agentButtonRefs.current[agent.id] = el;
                  }}
                  type="button"
                  onClick={() =>
                    setOpenPopoverAgentId(isPopoverOpen ? null : agent.id)
                  }
                  className={`w-full text-left flex items-center gap-2.5 px-2 py-2 rounded-[8px] border transition-colors cursor-pointer ${
                    isPopoverOpen
                      ? "bg-[#FDF6E3] border-[#E6A82E]"
                      : "bg-transparent border-transparent hover:bg-[#EFECE5]"
                  }`}
                  title="Click to switch CLI provider or model"
                >
                  <AgentAvatar
                    agentId={agent.id}
                    status={agent.status}
                    size="sm"
                  />
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center justify-between gap-1">
                      <span className="text-[12.5px] font-semibold text-[#1C1917] truncate">
                        {agent.display_name}
                      </span>
                      <span className="flex items-center gap-1 shrink-0">
                        <span
                          className={`w-2 h-2 rounded-full ${dotClass}`}
                          title={agent.status}
                        />
                        <SlidersHorizontal className="w-3 h-3 text-[#9A9389]" />
                      </span>
                    </div>
                    <div className="flex items-center gap-1.5 mt-0.5">
                      <span
                        className={`text-[10px] font-medium px-1.5 py-0.5 rounded-full leading-tight ${roleBadgeClass}`}
                      >
                        {agent.role_badge}
                      </span>
                    </div>
                    <div className="text-[10.5px] font-mono text-[#6B655D] truncate mt-0.5">
                      {shortProviderLabel(agent.cli_provider)} ·{" "}
                      {agent.model_id}
                    </div>
                  </div>
                </button>

                {isPopoverOpen && (
                  <AgentModelPopover
                    agent={agent}
                    triggerEl={agentButtonRefs.current[agent.id] ?? null}
                    onClose={() => setOpenPopoverAgentId(null)}
                  />
                )}
              </div>
            );
          })}
        </div>
      </div>

      {/* Bottom user card (links to Profile & Memory; no login wall on desktop) */}
      <div className="p-2.5 border-t border-[#ECE8E0]">
        <Link
          href="/profile"
          className="flex items-center gap-2.5 px-2.5 py-2 rounded-[8px] bg-[#FFFFFF] border border-[#E3DFD6] hover:bg-[#EFECE5] transition-colors"
        >
          <div className="w-7 h-7 rounded-[7px] bg-[#FDF6E3] border border-[#E6A82E] flex items-center justify-center text-[12px] font-semibold text-[#9A6300] shrink-0">
            {displayName.slice(0, 1).toUpperCase()}
          </div>
          <div className="min-w-0 flex-1">
            <div className="text-[12.5px] font-semibold text-[#1C1917] truncate">
              {displayName}
            </div>
            <div className="text-[11px] text-[#6B655D] truncate">
              {displaySubline}
            </div>
          </div>
        </Link>
      </div>
    </aside>
  );
}
