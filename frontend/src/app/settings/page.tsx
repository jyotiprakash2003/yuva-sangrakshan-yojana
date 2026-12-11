"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import { api } from "@/lib/api";
import { formatScheduleTime } from "@/lib/format";
import { useAppVersion } from "@/lib/app-version";
import { AboutCard } from "@/components/settings/AboutCard"; // v7
import { useOffice } from "@/lib/office-context";
import { usePlatformInfo } from "@/lib/platform";
import { AgentAvatar } from "@/components/agents/AgentAvatar";
import { CliInstallGuideModal } from "@/components/settings/CliInstallGuideModal";
import { McpConnectCard } from "@/components/settings/McpConnectCard"; // v6 MCP
import { UpdatesCard } from "@/components/settings/UpdatesCard"; // v6.1.0 in-app updates
import type {
  AgentId,
  AgentOut,
  BackgroundAutomationStatus,
  CLIModelInfo,
  CLIProvider,
  HarnessStatusResponse,
  PingResult,
  SecretsStatus,
} from "@/lib/types";

interface AgentFormState {
  cli_provider: CLIProvider;
  model_id: string;
}

const DEFAULT_PROVIDER_MODELS: Record<CLIProvider, CLIModelInfo[]> = {
  antigravity: [],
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

const HARNESS_SETTING_KEYS = [
  "default_hours_old",
  "cli_timeout_sec",
  "vidhayak_review_mode",
  "agy_binary_path",
  "claude_binary_path",
] as const;

export default function SettingsPage() {
  const appVersion = useAppVersion();
  // v6 mac: OS-aware copy (Windows text unchanged)
  const plat = usePlatformInfo();
  const isMac = plat.platform === "macos";
  const {
    theme,
    setTheme,
    agents: contextAgents,
    agentsLoaded,
    harnessStatus: contextHarness,
    refreshSummary,
    refreshHarness,
    startWalkthrough,
  } = useOffice();

  const [agents, setAgents] = useState<AgentOut[]>(contextAgents);
  const [agentForms, setAgentForms] = useState<Record<string, AgentFormState>>({});
  const [dirtyAgents, setDirtyAgents] = useState<Set<string>>(() => new Set());
  const dirtyAgentsRef = useRef<Set<string>>(new Set());

  const [savingAgent, setSavingAgent] = useState<string | null>(null);
  const [savedAgentMsg, setSavedAgentMsg] = useState<Record<string, string>>({});
  const [agentErrors, setAgentErrors] = useState<Record<string, string>>({});
  const [pingingAgent, setPingingAgent] = useState<string | null>(null);
  const [pingResults, setPingResults] = useState<Record<string, PingResult>>({});

  const [harness, setHarness] = useState<HarnessStatusResponse | null>(contextHarness);
  const [refreshingModels, setRefreshingModels] = useState(false);

  const [settings, setSettings] = useState<Record<string, string>>({
    default_hours_old: "24",
    cli_timeout_sec: "180",
    vidhayak_review_mode: "true",
    agy_binary_path: "",
    claude_binary_path: "",
  });
  const savedBinaryPathsRef = useRef<{ agy: string; claude: string }>({
    agy: "",
    claude: "",
  });
  const [savingSettings, setSavingSettings] = useState(false);
  const [settingsMsg, setSettingsMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const [secretsStatus, setSecretsStatus] = useState<SecretsStatus | null>(null);
  const [geminiKeyInput, setGeminiKeyInput] = useState("");
  const [openaiKeyInput, setOpenaiKeyInput] = useState("");
  const [anthropicKeyInput, setAnthropicKeyInput] = useState("");
  const [openaiBaseUrl, setOpenaiBaseUrl] = useState("https://api.openai.com/v1");
  const [savingSecrets, setSavingSecrets] = useState(false);
  const [secretsMsg, setSecretsMsg] = useState<string | null>(null);

  const [switchingProvider, setSwitchingProvider] = useState<CLIProvider | null>(null);
  const [switchMsg, setSwitchMsg] = useState<string | null>(null);
  const [switchErr, setSwitchErr] = useState<string | null>(null);

  const [cliGuideOpen, setCliGuideOpen] = useState(false);

  const [bgStatus, setBgStatus] = useState<BackgroundAutomationStatus | null>(null);
  const [bgSaving, setBgSaving] = useState(false);
  const [bgMsg, setBgMsg] = useState<string | null>(null);
  const [huntTimeDraft, setHuntTimeDraft] = useState("08:00");
  const [matchingModels, setMatchingModels] = useState(false);
  const [modelMatchMsg, setModelMatchMsg] = useState<string | null>(null);

  const [fbCategory, setFbCategory] = useState<"bug" | "feature" | "ux" | "other">("bug");
  const [fbMessage, setFbMessage] = useState("");
  const [fbIncludeVersion, setFbIncludeVersion] = useState(true);
  const [fbSending, setFbSending] = useState(false);
  const [fbResult, setFbResult] = useState<{ ok: boolean; text: string } | null>(null);

  const syncAgentForms = useCallback((list: AgentOut[]) => {
    setAgents(list);
    setAgentForms((prev) => {
      const next = { ...prev };
      for (const a of list) {
        if (!dirtyAgentsRef.current.has(a.id)) {
          next[a.id] = {
            cli_provider: a.cli_provider,
            model_id: a.model_id,
          };
        }
      }
      return next;
    });
  }, []);

  useEffect(() => {
    if (agentsLoaded && contextAgents.length > 0) {
      syncAgentForms(contextAgents);
    }
  }, [agentsLoaded, contextAgents, syncAgentForms]);

  useEffect(() => {
    if (contextHarness) setHarness(contextHarness);
  }, [contextHarness]);

  useEffect(() => {
    let cancelled = false;
    Promise.all([
      api.getAgents(),
      api.getHarnessStatus(false),
      api.getSettings(),
      api.getSecretsStatus(),
      api.getBackgroundStatus(),
    ])
      .then(([ag, hs, st, sec, bg]) => {
        if (cancelled) return;
        syncAgentForms(ag);
        setHarness(hs);
        setSecretsStatus(sec);
        setBgStatus(bg);
        if (bg?.schedule_time) setHuntTimeDraft(bg.schedule_time);
        setOpenaiBaseUrl(sec.openai_base_url || "https://api.openai.com/v1");
        const picked: Record<string, string> = {};
        for (const key of HARNESS_SETTING_KEYS) {
          if (st[key] !== undefined) {
            picked[key] = st[key];
          }
        }
        setSettings((prev) => ({ ...prev, ...picked }));
        savedBinaryPathsRef.current = {
          agy: st.agy_binary_path ?? "",
          claude: st.claude_binary_path ?? "",
        };
      })
      .catch((e) => {
        if (!cancelled) {
          setError(e instanceof Error ? e.message : "Failed to load settings");
        }
      });
    return () => {
      cancelled = true;
    };
  }, [syncAgentForms]);

  async function handleRefreshModels() {
    setRefreshingModels(true);
    setError(null);
    try {
      await refreshHarness(true);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to refresh CLI models");
    } finally {
      setRefreshingModels(false);
    }
  }

  async function handleMatchModelsToPlan() {
    setMatchingModels(true);
    setError(null);
    setModelMatchMsg(null);
    try {
      const res = await api.autoConfigureModels();
      // syncAgentForms keeps any unsaved model edits the user is in the middle of
      syncAgentForms(res.agents);
      await refreshSummary();
      setModelMatchMsg(
        res.changes.length
          ? `Updated: ${res.changes.map((c) => `${c.agent_id.replace("_", " ")} → ${c.new}`).join(", ")}`
          : "Your agents already use the best models your plan allows (hand-picked models are kept)."
      );
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not match models to your plan");
    } finally {
      setMatchingModels(false);
    }
  }

  function markDirty(agentId: string) {
    if (!dirtyAgentsRef.current.has(agentId)) {
      const next = new Set(dirtyAgentsRef.current);
      next.add(agentId);
      dirtyAgentsRef.current = next;
      setDirtyAgents(next);
    }
  }

  function clearDirty(agentId: string) {
    if (dirtyAgentsRef.current.has(agentId)) {
      const next = new Set(dirtyAgentsRef.current);
      next.delete(agentId);
      dirtyAgentsRef.current = next;
      setDirtyAgents(next);
    }
  }

  function updateForm(agentId: string, partial: Partial<AgentFormState>) {
    markDirty(agentId);
    setSavedAgentMsg((prev) => (prev[agentId] ? { ...prev, [agentId]: "" } : prev));
    setAgentErrors((prev) => (prev[agentId] ? { ...prev, [agentId]: "" } : prev));
    setAgentForms((prev) => {
      const cur = prev[agentId] ?? { cli_provider: "antigravity" as CLIProvider, model_id: "" };
      return { ...prev, [agentId]: { ...cur, ...partial } };
    });
  }

  function updateSettingField(key: (typeof HARNESS_SETTING_KEYS)[number], value: string) {
    setSettingsMsg(null);
    setSettings((prev) => ({ ...prev, [key]: value }));
  }

  async function handleSaveAgent(agentId: AgentId) {
    const form = agentForms[agentId];
    const trimmedModel = form?.model_id.trim() ?? "";
    if (!form || !trimmedModel) {
      setAgentErrors((prev) => ({
        ...prev,
        [agentId]: "Please enter or select a Model ID before saving.",
      }));
      return;
    }
    setSavingAgent(agentId);
    setError(null);
    setAgentErrors((prev) => ({ ...prev, [agentId]: "" }));
    setSavedAgentMsg((prev) => ({ ...prev, [agentId]: "" }));
    try {
      const updated = await api.updateAgent(agentId, {
        cli_provider: form.cli_provider,
        model_id: trimmedModel,
      });
      clearDirty(agentId);
      setAgents((prev) => prev.map((a) => (a.id === agentId ? updated : a)));
      setAgentForms((prev) => ({
        ...prev,
        [agentId]: {
          cli_provider: updated.cli_provider,
          model_id: updated.model_id,
        },
      }));
      setSavedAgentMsg((prev) => ({ ...prev, [agentId]: "Saved" }));
      refreshSummary();
    } catch (e) {
      setAgentErrors((prev) => ({
        ...prev,
        [agentId]: e instanceof Error ? e.message : `Failed to save ${agentId}`,
      }));
    } finally {
      setSavingAgent(null);
    }
  }

  async function handlePingAgent(agentId: AgentId) {
    const form = agentForms[agentId];
    const trimmedModel = form?.model_id.trim() ?? "";
    if (!form || !trimmedModel) {
      setAgentErrors((prev) => ({
        ...prev,
        [agentId]: "Please enter or select a Model ID before pinging.",
      }));
      return;
    }
    setPingingAgent(agentId);
    setError(null);
    setAgentErrors((prev) => ({ ...prev, [agentId]: "" }));
    try {
      // Save unsaved edits first if changed so ping tests the selected model
      const current = agents.find((a) => a.id === agentId);
      if (
        current &&
        (current.cli_provider !== form.cli_provider || current.model_id !== trimmedModel)
      ) {
        const updated = await api.updateAgent(agentId, {
          cli_provider: form.cli_provider,
          model_id: trimmedModel,
        });
        clearDirty(agentId);
        setAgents((prev) => prev.map((a) => (a.id === agentId ? updated : a)));
        setAgentForms((prev) => ({
          ...prev,
          [agentId]: {
            cli_provider: updated.cli_provider,
            model_id: updated.model_id,
          },
        }));
      }
      const res = await api.pingAgent(agentId);
      setPingResults((prev) => ({ ...prev, [agentId]: res }));
      refreshSummary();
    } catch (e) {
      setPingResults((prev) => ({
        ...prev,
        [agentId]: {
          ok: false,
          agent_id: agentId,
          cli_provider: form.cli_provider,
          model_id: trimmedModel,
          reply: "",
          latency_ms: 0,
          input_tokens: 0,
          output_tokens: 0,
          total_tokens: 0,
          estimated: false,
          error: e instanceof Error ? e.message : "Ping failed",
        },
      }));
    } finally {
      setPingingAgent(null);
    }
  }

  async function handleSaveSettings(e: React.FormEvent) {
    e.preventDefault();
    setSavingSettings(true);
    setSettingsMsg(null);
    setError(null);
    const payload: Record<string, string> = {
      default_hours_old: settings.default_hours_old ?? "24",
      cli_timeout_sec: settings.cli_timeout_sec ?? "180",
      vidhayak_review_mode: settings.vidhayak_review_mode ?? "true",
      agy_binary_path: (settings.agy_binary_path ?? "").trim(),
      claude_binary_path: (settings.claude_binary_path ?? "").trim(),
    };
    const binaryPathsChanged =
      payload.agy_binary_path !== savedBinaryPathsRef.current.agy ||
      payload.claude_binary_path !== savedBinaryPathsRef.current.claude;
    try {
      const updated = await api.updateSettings(payload);
      const picked: Record<string, string> = {};
      for (const key of HARNESS_SETTING_KEYS) {
        if (updated[key] !== undefined) {
          picked[key] = updated[key];
        }
      }
      setSettings((prev) => ({ ...prev, ...picked }));
      savedBinaryPathsRef.current = {
        agy: picked.agy_binary_path ?? payload.agy_binary_path,
        claude: picked.claude_binary_path ?? payload.claude_binary_path,
      };
      setSettingsMsg("Harness settings saved.");
      if (binaryPathsChanged) {
        await refreshHarness(true);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save settings");
    } finally {
      setSavingSettings(false);
    }
  }

  async function handleSaveSecrets(e: React.FormEvent) {
    e.preventDefault();
    setSavingSecrets(true);
    setSecretsMsg(null);
    setError(null);
    try {
      const payload: {
        gemini_api_key?: string;
        openai_api_key?: string;
        anthropic_api_key?: string;
        openai_base_url?: string;
      } = {
        openai_base_url: openaiBaseUrl.trim(),
      };
      if (geminiKeyInput.trim()) payload.gemini_api_key = geminiKeyInput.trim();
      if (openaiKeyInput.trim()) payload.openai_api_key = openaiKeyInput.trim();
      if (anthropicKeyInput.trim()) payload.anthropic_api_key = anthropicKeyInput.trim();

      const updated = await api.updateSecrets(payload);
      setSecretsStatus(updated);
      setGeminiKeyInput("");
      setOpenaiKeyInput("");
      setAnthropicKeyInput("");
      setSecretsMsg(
        updated.vault_encrypted
          ? `API keys encrypted with ${plat.vault_label} and saved locally.`
          : "API keys saved locally."
      );
      await refreshHarness(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save API keys");
    } finally {
      setSavingSecrets(false);
    }
  }

  async function handleClearSecret(key: "gemini_api_key" | "openai_api_key" | "anthropic_api_key") {
    setSavingSecrets(true);
    setSecretsMsg(null);
    try {
      const updated = await api.updateSecrets({ [key]: "" });
      setSecretsStatus(updated);
      setSecretsMsg("API key removed from local vault.");
      await refreshHarness(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to clear API key");
    } finally {
      setSavingSecrets(false);
    }
  }

  async function handleSwitchAll(provider: CLIProvider) {
    setSwitchingProvider(provider);
    setSwitchMsg(null);
    setSwitchErr(null);
    setError(null);
    try {
      const res = await api.switchAllAgentsProvider({ cli_provider: provider });
      const emptyDirty = new Set<string>();
      dirtyAgentsRef.current = emptyDirty;
      setDirtyAgents(emptyDirty);
      setAgentErrors({});
      setSavedAgentMsg({});
      syncAgentForms(res.agents);
      const labels: Record<CLIProvider, string> = {
        antigravity: "Antigravity CLI (agy)",
        claude_code: "Claude Code (claude)",
        gemini_api: "Gemini API (BYOK)",
        openai_api: "OpenAI / Compatible API (BYOK)",
        anthropic_api: "Anthropic API (BYOK)",
      };
      setSwitchMsg(`All 3 agents switched to ${labels[provider]}.`);
      await Promise.all([refreshSummary(), refreshHarness(false)]);
    } catch (err) {
      setSwitchErr(err instanceof Error ? err.message : "Failed to switch all agents");
    } finally {
      setSwitchingProvider(null);
    }
  }

  async function handleToggleBackgroundSetting(patch: {
    run_in_background?: boolean;
    start_on_boot?: boolean;
    auto_hunt_enabled?: boolean;
    schedule_time?: string;
  }) {
    setBgSaving(true);
    setBgMsg(null);
    setError(null);
    try {
      const updated = await api.updateBackgroundConfig(patch);
      setBgStatus(updated);
      setHuntTimeDraft(updated.schedule_time || "08:00");
      setBgMsg(
        patch.schedule_time
          ? `Daily hunt moved to ${formatScheduleTime(updated.schedule_time)}.`
          : "Background & startup preferences updated."
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update background settings");
    } finally {
      setBgSaving(false);
    }
  }

  async function handleSendFeedback(e: React.FormEvent) {
    e.preventDefault();
    const trimmed = fbMessage.trim();
    if (trimmed.length < 5) {
      setFbResult({ ok: false, text: "Please enter at least 5 characters." });
      return;
    }
    setFbSending(true);
    setFbResult(null);
    try {
      const res = await api.submitFeedback({
        category: fbCategory,
        message: trimmed,
        include_version: fbIncludeVersion,
      });
      setFbMessage("");
      setFbResult({
        ok: true,
        text: `Feedback sent anonymously${res.id ? ` (#${res.id})` : ""}. Thank you!`,
      });
    } catch (err) {
      setFbResult({
        ok: false,
        text: err instanceof Error ? err.message : "Could not send feedback.",
      });
    } finally {
      setFbSending(false);
    }
  }

  const agyProvider = harness?.antigravity;
  const claudeProvider = harness?.claude_code;

  const uniqueProviders = Array.from(new Set(agents.map((a) => a.cli_provider)));
  const providerDisplayNames: Record<CLIProvider, string> = {
    antigravity: "Antigravity CLI (agy)",
    claude_code: "Claude Code (claude)",
    gemini_api: "Gemini API (BYOK)",
    openai_api: "OpenAI / Compatible API (BYOK)",
    anthropic_api: "Anthropic API (BYOK)",
  };
  const currentModeSummary =
    agents.length === 0
      ? "Loading agents…"
      : uniqueProviders.length === 1
      ? `All 3 agents → ${providerDisplayNames[uniqueProviders[0]] ?? uniqueProviders[0]}`
      : "Custom per-agent mix";

  const hasSavedApiKeys = Boolean(
    secretsStatus?.gemini_api_key_set ||
      secretsStatus?.openai_api_key_set ||
      secretsStatus?.anthropic_api_key_set
  );

  return (
    <div className="mx-auto max-w-[1240px] space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-[20px] font-semibold tracking-[-0.02em] text-[#1C1917]">
            Settings &amp; CLI Harness
          </h1>
          <p className="text-[12.5px] text-[#6B655D]">
            Configure local Antigravity CLI and Claude Code models for each office agent.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => startWalkthrough()}
            className="rounded-[8px] border border-[#EED9A4] bg-[#FDF6E3] px-3.5 py-1.5 text-[12.5px] font-semibold text-[#9A6300] hover:bg-[#FAF0D1] cursor-pointer"
          >
            Replay App Walkthrough
          </button>
          <button
            type="button"
            disabled={refreshingModels}
            onClick={handleRefreshModels}
            className="rounded-[8px] border border-[#E3DFD6] bg-[#FFFFFF] px-3.5 py-1.5 text-[12.5px] font-medium text-[#1C1917] hover:bg-[#EFECE5] disabled:opacity-50"
          >
            {refreshingModels ? "Refreshing Models…" : "Refresh Models"}
          </button>
          <button
            type="button"
            disabled={matchingModels}
            onClick={() => void handleMatchModelsToPlan()}
            title="Detect your Antigravity / Claude Code plan and pick the best allowed model for each agent"
            className="rounded-[8px] border border-[#E3DFD6] bg-[#FFFFFF] px-3.5 py-1.5 text-[12.5px] font-medium text-[#1C1917] hover:bg-[#EFECE5] disabled:opacity-50"
          >
            {matchingModels ? "Checking your plan…" : "Match Models to My Plan"}
          </button>
        </div>
      </div>

      {modelMatchMsg && (
        <div className="rounded-[10px] border border-[#C9E8D4] bg-[#EAF6EE] px-4 py-2.5 text-[13px] text-[#1E7A44]">
          {modelMatchMsg}
        </div>
      )}

      {error && (
        <div className="rounded-[10px] border border-[#F3C6C6] bg-[#FDECEC] px-4 py-2.5 text-[13px] text-[#B42318]">
          {error}
        </div>
      )}

      {/* Appearance (Light / Dark Mode) */}
      <section className="rounded-[10px] border border-[#E3DFD6] bg-[#FFFFFF] p-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-[14px] font-semibold text-[#1C1917]">Appearance</h2>
            <p className="text-[12px] text-[#6B655D]">
              Choose between Warm Parchment (Light) and Dark Office theme.
            </p>
          </div>
          <div
            role="radiogroup"
            aria-label="Theme mode"
            className="inline-flex items-center gap-1 rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] p-1"
          >
            <button
              type="button"
              role="radio"
              aria-checked={theme === "light"}
              onClick={() => setTheme("light")}
              className={`inline-flex items-center gap-1.5 rounded-[6px] px-3 py-1.5 text-[12px] font-medium transition-colors ${
                theme === "light"
                  ? "bg-[#E6A82E] font-semibold text-[#1C1917]"
                  : "text-[#6B655D] hover:text-[#1C1917]"
              }`}
            >
              <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                <circle cx="12" cy="12" r="4" />
                <path d="M12 2v2" />
                <path d="M12 20v2" />
                <path d="m4.93 4.93 1.41 1.41" />
                <path d="m17.66 17.66 1.41 1.41" />
                <path d="M2 12h2" />
                <path d="M20 12h2" />
                <path d="m6.34 17.66-1.41 1.41" />
                <path d="m19.07 4.93-1.41 1.41" />
              </svg>
              <span>Light</span>
            </button>
            <button
              type="button"
              role="radio"
              aria-checked={theme === "dark"}
              onClick={() => setTheme("dark")}
              className={`inline-flex items-center gap-1.5 rounded-[6px] px-3 py-1.5 text-[12px] font-medium transition-colors ${
                theme === "dark"
                  ? "bg-[#E6A82E] font-semibold text-[#1C1917]"
                  : "text-[#6B655D] hover:text-[#1C1917]"
              }`}
            >
              <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                <path d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z" />
              </svg>
              <span>Dark</span>
            </button>
          </div>
        </div>
      </section>

      {/* BYOK AI API Keys (Encrypted Windows DPAPI Vault) */}
      <form
        onSubmit={handleSaveSecrets}
        className="space-y-4 rounded-[10px] border border-[#E3DFD6] bg-[#FFFFFF] p-5"
      >
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#ECE8E0] pb-3">
          <div>
            <h2 className="text-[15px] font-semibold text-[#1C1917]">
              AI API Keys (Optional — No CLI Required)
            </h2>
            <p className="text-[12px] text-[#6B655D]">
              Use your own Gemini, OpenAI (or OpenRouter/Ollama), or Anthropic key encrypted on this {isMac ? "Mac (Keychain)" : "Windows PC"}.
            </p>
          </div>
          <div className="flex items-center gap-2">
            {secretsMsg && (
              <span className="rounded-full bg-[#EAF6EE] px-2.5 py-0.5 text-[11.5px] font-medium text-[#1E7A44]">
                {secretsMsg}
              </span>
            )}
            <button
              type="submit"
              disabled={savingSecrets}
              className="rounded-[8px] bg-[#E6A82E] px-4 py-1.5 text-[12.5px] font-semibold text-[#1C1917] hover:bg-[#D4961F] disabled:opacity-50"
            >
              {savingSecrets ? "Saving Keys…" : "Save API Keys"}
            </button>
          </div>
        </div>

        <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
          <div>
            <div className="mb-1 flex items-center justify-between">
              <label className="text-[11px] font-medium uppercase tracking-[0.05em] text-[#6B655D]">
                Gemini API Key
              </label>
              {secretsStatus?.gemini_api_key_set && (
                <span className="inline-flex items-center gap-1.5 text-[11px] font-medium text-[#1E7A44]">
                  Saved ✓
                  <button
                    type="button"
                    onClick={() => void handleClearSecret("gemini_api_key")}
                    className="underline text-[#B42318] hover:opacity-80"
                  >
                    Clear
                  </button>
                </span>
              )}
            </div>
            <input
              type="password"
              value={geminiKeyInput}
              onChange={(e) => setGeminiKeyInput(e.target.value)}
              placeholder={secretsStatus?.gemini_api_key_set ? "•••••••••••• (saved)" : "AIza..."}
              className="w-full rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] px-3 py-1.5 font-mono text-[12px] text-[#1C1917] focus:border-[#E6A82E] focus:bg-[#FFFFFF] focus:outline-none"
            />
          </div>

          <div>
            <div className="mb-1 flex items-center justify-between">
              <label className="text-[11px] font-medium uppercase tracking-[0.05em] text-[#6B655D]">
                OpenAI / Compatible Key
              </label>
              {secretsStatus?.openai_api_key_set && (
                <span className="inline-flex items-center gap-1.5 text-[11px] font-medium text-[#1E7A44]">
                  Saved ✓
                  <button
                    type="button"
                    onClick={() => void handleClearSecret("openai_api_key")}
                    className="underline text-[#B42318] hover:opacity-80"
                  >
                    Clear
                  </button>
                </span>
              )}
            </div>
            <input
              type="password"
              value={openaiKeyInput}
              onChange={(e) => setOpenaiKeyInput(e.target.value)}
              placeholder={secretsStatus?.openai_api_key_set ? "•••••••••••• (saved)" : "sk-..."}
              className="w-full rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] px-3 py-1.5 font-mono text-[12px] text-[#1C1917] focus:border-[#E6A82E] focus:bg-[#FFFFFF] focus:outline-none"
            />
          </div>

          <div>
            <div className="mb-1 flex items-center justify-between">
              <label className="text-[11px] font-medium uppercase tracking-[0.05em] text-[#6B655D]">
                Anthropic API Key
              </label>
              {secretsStatus?.anthropic_api_key_set && (
                <span className="inline-flex items-center gap-1.5 text-[11px] font-medium text-[#1E7A44]">
                  Saved ✓
                  <button
                    type="button"
                    onClick={() => void handleClearSecret("anthropic_api_key")}
                    className="underline text-[#B42318] hover:opacity-80"
                  >
                    Clear
                  </button>
                </span>
              )}
            </div>
            <input
              type="password"
              value={anthropicKeyInput}
              onChange={(e) => setAnthropicKeyInput(e.target.value)}
              placeholder={secretsStatus?.anthropic_api_key_set ? "•••••••••••• (saved)" : "sk-ant-..."}
              className="w-full rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] px-3 py-1.5 font-mono text-[12px] text-[#1C1917] focus:border-[#E6A82E] focus:bg-[#FFFFFF] focus:outline-none"
            />
          </div>
        </div>

        <div>
          <label className="mb-1 block text-[11px] font-medium uppercase tracking-[0.05em] text-[#6B655D]">
            OpenAI-Compatible Base URL
          </label>
          <input
            type="url"
            value={openaiBaseUrl}
            onChange={(e) => setOpenaiBaseUrl(e.target.value)}
            placeholder="https://api.openai.com/v1"
            className="w-full max-w-[460px] rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] px-3 py-1.5 font-mono text-[12px] text-[#1C1917] focus:border-[#E6A82E] focus:bg-[#FFFFFF] focus:outline-none"
          />
          {/* v6 India: local model servers are allowed */}
          <p className="mt-1 text-[11px] text-[#6B655D]">
            OpenAI: <code className="font-mono">https://api.openai.com/v1</code> · OpenRouter:{" "}
            <code className="font-mono">https://openrouter.ai/api/v1</code> · Ollama (offline):{" "}
            <code className="font-mono">http://localhost:11434/v1</code> · LM Studio:{" "}
            <code className="font-mono">http://localhost:1234/v1</code>. Local servers need no API key; set
            each agent&apos;s model to a custom id such as <code className="font-mono">llama3.2</code>.
          </p>
        </div>
      </form>

      {/* CLI Health Status Cards */}
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        {[
          { title: "Antigravity CLI (agy)", data: agyProvider },
          { title: "Claude Code (claude)", data: claudeProvider },
        ].map(({ title, data }) => {
          const isChecking = harness === null;
          const badgeStyle = isChecking
            ? { backgroundColor: "#F1EFEA", color: "#78716C", dot: "#A8A29E", label: "Checking…" }
            : data?.installed
            ? { backgroundColor: "#EAF6EE", color: "#1E7A44", dot: "#22A055", label: "Connected" }
            : { backgroundColor: "#FDECEC", color: "#B42318", dot: "#D92D20", label: "Unavailable" };

          return (
            <section
              key={title}
              className="rounded-[10px] border border-[#E3DFD6] bg-[#FFFFFF] p-4"
            >
              <div className="flex items-center justify-between gap-2">
                <h2 className="text-[14px] font-semibold text-[#1C1917]">{title}</h2>
                <span
                  className="inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-[11px] font-semibold"
                  style={{ backgroundColor: badgeStyle.backgroundColor, color: badgeStyle.color }}
                >
                  <span
                    className="h-1.5 w-1.5 rounded-full"
                    style={{ backgroundColor: badgeStyle.dot }}
                  />
                  {badgeStyle.label}
                </span>
              </div>

              <div className="mt-3 space-y-1 font-mono text-[11.5px] text-[#6B655D]">
                <div>
                  <span className="text-[#9A9389]">Version: </span>
                  <span className="text-[#1C1917]">{isChecking ? "…" : data?.version || "—"}</span>
                </div>
                <div className="truncate" title={data?.binary_path || ""}>
                  <span className="text-[#9A9389]">Binary: </span>
                  <span>{isChecking ? "Checking…" : data?.binary_path || "Not detected"}</span>
                </div>
                <div>
                  <span className="text-[#9A9389]">Models: </span>
                  <span className="text-[#1C1917]">
                    {isChecking ? "…" : `${data?.models?.length ?? 0} available`}
                  </span>
                </div>
                {data?.error && (
                  <div className="mt-1 rounded bg-[#FDECEC] px-2 py-1 text-[#B42318]">
                    {data.error}
                  </div>
                )}
              </div>
            </section>
          );
        })}
      </div>

      {/* Quick Switch: API Keys <-> Local CLIs */}
      <section className="rounded-[10px] border border-[#E3DFD6] bg-[#FFFFFF] p-5 space-y-3.5">
        <div className="flex flex-wrap items-start justify-between gap-3 border-b border-[#ECE8E0] pb-3">
          <div>
            <h2 className="text-[15px] font-semibold text-[#1C1917]">
              Quick Switch: API Keys &harr; Local CLIs
            </h2>
            <p className="text-[12px] text-[#6B655D] mt-0.5">
              Downloaded Antigravity CLI (<code className="font-mono">agy</code>) or Claude Code (<code className="font-mono">claude</code>) later? Re-detect your CLIs and switch all 3 agents in one click. Your saved API keys stay encrypted locally if you switch back.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <span className="rounded-full border border-[#E3DFD6] bg-[#FAF9F5] px-2.5 py-1 text-[11.5px] font-medium text-[#1C1917]">
              {currentModeSummary}
            </span>
            <button
              type="button"
              onClick={() => setCliGuideOpen(true)}
              className="rounded-[8px] border border-[#EED9A4] bg-[#FDF6E3] px-3 py-1.5 text-[12px] font-semibold text-[#9A6300] hover:bg-[#FAF0D1] cursor-pointer"
            >
              How to install CLIs?
            </button>
            <button
              type="button"
              disabled={refreshingModels}
              onClick={handleRefreshModels}
              className="rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] px-3 py-1.5 text-[12px] font-medium text-[#1C1917] hover:bg-[#EFECE5] disabled:opacity-50 cursor-pointer"
            >
              {refreshingModels ? "Re-detecting…" : "Re-detect CLIs"}
            </button>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <button
            type="button"
            disabled={!agyProvider?.installed || switchingProvider !== null}
            onClick={() => void handleSwitchAll("antigravity")}
            className={`rounded-[8px] px-3.5 py-2 text-[12.5px] font-semibold border transition-colors cursor-pointer disabled:cursor-not-allowed disabled:opacity-50 ${
              agyProvider?.installed
                ? "bg-[#E6A82E] border-[#D4961F] text-[#1C1917] hover:bg-[#D4961F]"
                : "bg-[#FAF9F5] border-[#E3DFD6] text-[#6B655D]"
            }`}
          >
            {switchingProvider === "antigravity"
              ? "Switching…"
              : agyProvider?.installed
              ? "Switch All → Antigravity CLI (agy)"
              : "Antigravity CLI (agy) — Not installed yet"}
          </button>

          <button
            type="button"
            disabled={!claudeProvider?.installed || switchingProvider !== null}
            onClick={() => void handleSwitchAll("claude_code")}
            className={`rounded-[8px] px-3.5 py-2 text-[12.5px] font-semibold border transition-colors cursor-pointer disabled:cursor-not-allowed disabled:opacity-50 ${
              claudeProvider?.installed
                ? "bg-[#E6A82E] border-[#D4961F] text-[#1C1917] hover:bg-[#D4961F]"
                : "bg-[#FAF9F5] border-[#E3DFD6] text-[#6B655D]"
            }`}
          >
            {switchingProvider === "claude_code"
              ? "Switching…"
              : claudeProvider?.installed
              ? "Switch All → Claude Code (claude)"
              : "Claude Code (claude) — Not installed yet"}
          </button>
        </div>

        {hasSavedApiKeys && (
          <div className="flex flex-wrap items-center gap-2 pt-1">
            <span className="text-[11.5px] font-medium text-[#6B655D]">
              Saved API Keys:
            </span>
            {secretsStatus?.gemini_api_key_set && (
              <button
                type="button"
                disabled={switchingProvider !== null}
                onClick={() => void handleSwitchAll("gemini_api")}
                className="rounded-[7px] border border-[#E3DFD6] bg-[#FAF9F5] px-2.5 py-1 text-[12px] font-medium text-[#1C1917] hover:bg-[#EFECE5] disabled:opacity-50 cursor-pointer"
              >
                {switchingProvider === "gemini_api"
                  ? "Switching…"
                  : "Switch All → Gemini API"}
              </button>
            )}
            {secretsStatus?.openai_api_key_set && (
              <button
                type="button"
                disabled={switchingProvider !== null}
                onClick={() => void handleSwitchAll("openai_api")}
                className="rounded-[7px] border border-[#E3DFD6] bg-[#FAF9F5] px-2.5 py-1 text-[12px] font-medium text-[#1C1917] hover:bg-[#EFECE5] disabled:opacity-50 cursor-pointer"
              >
                {switchingProvider === "openai_api"
                  ? "Switching…"
                  : "Switch All → OpenAI API"}
              </button>
            )}
            {secretsStatus?.anthropic_api_key_set && (
              <button
                type="button"
                disabled={switchingProvider !== null}
                onClick={() => void handleSwitchAll("anthropic_api")}
                className="rounded-[7px] border border-[#E3DFD6] bg-[#FAF9F5] px-2.5 py-1 text-[12px] font-medium text-[#1C1917] hover:bg-[#EFECE5] disabled:opacity-50 cursor-pointer"
              >
                {switchingProvider === "anthropic_api"
                  ? "Switching…"
                  : "Switch All → Anthropic API"}
              </button>
            )}
          </div>
        )}

        {switchMsg && (
          <div className="rounded-[8px] border border-[#C9E8D4] bg-[#EAF6EE] px-3 py-1.5 text-[12px] font-medium text-[#1E7A44]">
            {switchMsg}
          </div>
        )}
        {switchErr && (
          <div className="rounded-[8px] border border-[#F3C6C6] bg-[#FDECEC] px-3 py-1.5 text-[12px] text-[#B42318]">
            {switchErr}
          </div>
        )}
      </section>

      {/* Per-agent Model Assignment Cards */}
      <section className="space-y-3">
        <h2 className="text-[15px] font-semibold text-[#1C1917]">Agent Model Assignments</h2>
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
          {agents.map((agent) => {
            const form = agentForms[agent.id] ?? {
              cli_provider: agent.cli_provider,
              model_id: agent.model_id,
            };
            const providerModels =
              harness?.[form.cli_provider]?.models?.length
                ? harness[form.cli_provider]!.models
                : DEFAULT_PROVIDER_MODELS[form.cli_provider] ?? [];

            const modelMatchesOption = providerModels.some((m) => m.id === form.model_id);
            const ping = pingResults[agent.id];
            const isSaving = savingAgent === agent.id;
            const isPinging = pingingAgent === agent.id;
            const isDirty = dirtyAgents.has(agent.id);
            const cardErr = agentErrors[agent.id];

            return (
              <div
                key={agent.id}
                className="flex flex-col justify-between rounded-[10px] border border-[#E3DFD6] bg-[#FFFFFF] p-4"
              >
                <div>
                  <div className="flex items-center gap-3 border-b border-[#ECE8E0] pb-3">
                    <AgentAvatar
                      agentId={agent.id}
                      status={isPinging ? "working" : agent.status}
                      size="md"
                    />
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center justify-between gap-2">
                        <h3 className="text-[14.5px] font-semibold text-[#1C1917]">
                          {agent.display_name}
                        </h3>
                        {isDirty && (
                          <span className="rounded-full bg-[#FEF3DC] px-2 py-0.5 text-[10px] font-medium text-[#9A6300]">
                            Unsaved
                          </span>
                        )}
                      </div>
                      <p className="truncate text-[12px] text-[#6B655D]">{agent.role}</p>
                    </div>
                  </div>

                  <div className="mt-3.5 space-y-3">
                    <div>
                      <label className="mb-1 block text-[11px] font-medium uppercase tracking-[0.05em] text-[#6B655D]">
                        CLI Provider
                      </label>
                      <select
                        value={form.cli_provider}
                        onChange={(e) => {
                          const nextProvider = e.target.value as CLIProvider;
                          const list =
                            harness?.[nextProvider]?.models?.length
                              ? harness[nextProvider]!.models
                              : DEFAULT_PROVIDER_MODELS[nextProvider] ?? [];
                          updateForm(agent.id, {
                            cli_provider: nextProvider,
                            model_id: list[0]?.id ?? form.model_id,
                          });
                        }}
                        className="w-full rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] px-2.5 py-1.5 text-[12.5px] text-[#1C1917] focus:border-[#E6A82E] focus:bg-[#FFFFFF] focus:outline-none"
                      >
                        <option value="antigravity">Antigravity CLI (agy)</option>
                        <option value="claude_code">Claude Code (claude)</option>
                        <option value="gemini_api">Gemini API (BYOK)</option>
                        <option value="openai_api">OpenAI / Compatible API (BYOK)</option>
                        <option value="anthropic_api">Anthropic API (BYOK)</option>
                      </select>
                    </div>

                    <div>
                      <label className="mb-1 block text-[11px] font-medium uppercase tracking-[0.05em] text-[#6B655D]">
                        Model Preset
                      </label>
                      <select
                        value={modelMatchesOption ? form.model_id : "__custom__"}
                        onChange={(e) => {
                          if (e.target.value !== "__custom__") {
                            updateForm(agent.id, { model_id: e.target.value });
                          }
                        }}
                        className="w-full rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] px-2.5 py-1.5 font-mono text-[12px] text-[#1C1917] focus:border-[#E6A82E] focus:bg-[#FFFFFF] focus:outline-none"
                      >
                        {providerModels.map((m) => (
                          <option key={m.id} value={m.id}>
                            {m.display_name} ({m.id})
                          </option>
                        ))}
                        {!modelMatchesOption && (
                          <option value="__custom__">
                            Custom ({form.model_id || "empty"})
                          </option>
                        )}
                      </select>
                    </div>

                    <div>
                      <label className="mb-1 block text-[11px] font-medium uppercase tracking-[0.05em] text-[#6B655D]">
                        Custom / Exact Model ID
                      </label>
                      <input
                        type="text"
                        value={form.model_id}
                        onChange={(e) => updateForm(agent.id, { model_id: e.target.value })}
                        placeholder="e.g. sonnet, opus, haiku, or full model ID"
                        className="w-full rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] px-2.5 py-1.5 font-mono text-[12px] text-[#1C1917] focus:border-[#E6A82E] focus:bg-[#FFFFFF] focus:outline-none"
                      />
                    </div>
                  </div>

                  {cardErr && (
                    <div className="mt-3 rounded-[8px] border border-[#F3C6C6] bg-[#FDECEC] px-2.5 py-1.5 text-[12px] text-[#B42318]">
                      {cardErr}
                    </div>
                  )}

                  {/* Live Ping Result */}
                  {ping && (
                    <div
                      className="mt-3 rounded-[8px] border p-2.5 text-[12px]"
                      style={
                        ping.ok
                          ? {
                              backgroundColor: "#EAF6EE",
                              borderColor: "#C5E8D1",
                              color: "#1E7A44",
                            }
                          : {
                              backgroundColor: "#FDECEC",
                              borderColor: "#F3C6C6",
                              color: "#B42318",
                            }
                      }
                    >
                      {ping.ok ? (
                        <>
                          <div className="font-medium text-[#1C1917]">
                            &ldquo;{ping.reply}&rdquo;
                          </div>
                          <div className="mt-1 font-mono text-[11px] tabular-nums">
                            {ping.latency_ms} ms · {ping.total_tokens} tok
                            {ping.estimated ? " (est)" : ""}
                          </div>
                        </>
                      ) : (
                        <div>{ping.error || "Ping failed"}</div>
                      )}
                    </div>
                  )}
                </div>

                <div className="mt-4 flex items-center justify-between gap-2 border-t border-[#ECE8E0] pt-3">
                  <button
                    type="button"
                    disabled={isPinging}
                    onClick={() => handlePingAgent(agent.id)}
                    className="rounded-[8px] border border-[#E3DFD6] bg-[#FFFFFF] px-2.5 py-1.5 text-[12px] font-medium text-[#1C1917] hover:bg-[#EFECE5] disabled:opacity-50"
                  >
                    {isPinging ? "Pinging…" : "Test Connection / Ping"}
                  </button>
                  <div className="flex items-center gap-2">
                    {savedAgentMsg[agent.id] && (
                      <span className="text-[11.5px] font-medium text-[#1E7A44]">
                        {savedAgentMsg[agent.id]}
                      </span>
                    )}
                    <button
                      type="button"
                      disabled={isSaving}
                      onClick={() => handleSaveAgent(agent.id)}
                      className="rounded-[8px] bg-[#E6A82E] px-3 py-1.5 text-[12px] font-semibold text-[#1C1917] hover:bg-[#D4961F] disabled:opacity-50"
                    >
                      {isSaving ? "Saving…" : "Save"}
                    </button>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      </section>

      {/* Global Harness Settings */}
      <form
        onSubmit={handleSaveSettings}
        className="rounded-[10px] border border-[#E3DFD6] bg-[#FFFFFF] p-5 space-y-4"
      >
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#ECE8E0] pb-3">
          <div>
            <h2 className="text-[15px] font-semibold text-[#1C1917]">
              Global Harness Settings
            </h2>
            <p className="text-[12px] text-[#6B655D]">
              Default scrape lookback, CLI subprocess timeout, review mode, and optional binary overrides.
            </p>
          </div>
          <div className="flex items-center gap-3">
            {settingsMsg && (
              <span className="text-[12px] font-medium text-[#1E7A44]">{settingsMsg}</span>
            )}
            <button
              type="submit"
              disabled={savingSettings}
              className="rounded-[8px] bg-[#E6A82E] px-4 py-1.5 text-[12.5px] font-semibold text-[#1C1917] hover:bg-[#D4961F] disabled:opacity-50"
            >
              {savingSettings ? "Saving…" : "Save Harness Settings"}
            </button>
          </div>
        </div>

        <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
          <div>
            <label className="mb-1.5 block text-[11.5px] font-medium uppercase tracking-[0.05em] text-[#6B655D]">
              Default Lookback (Hours)
            </label>
            <input
              type="number"
              min={1}
              max={168}
              value={settings.default_hours_old ?? "24"}
              onChange={(e) => updateSettingField("default_hours_old", e.target.value)}
              className="w-full rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] px-3 py-1.5 font-mono text-[13px] text-[#1C1917] focus:border-[#E6A82E] focus:bg-[#FFFFFF] focus:outline-none"
            />
          </div>

          <div>
            <label className="mb-1.5 block text-[11.5px] font-medium uppercase tracking-[0.05em] text-[#6B655D]">
              CLI Timeout (Seconds)
            </label>
            <input
              type="number"
              min={30}
              max={900}
              value={settings.cli_timeout_sec ?? "180"}
              onChange={(e) => updateSettingField("cli_timeout_sec", e.target.value)}
              className="w-full rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] px-3 py-1.5 font-mono text-[13px] text-[#1C1917] focus:border-[#E6A82E] focus:bg-[#FFFFFF] focus:outline-none"
            />
          </div>

          <div>
            <div className="mb-1.5 text-[11.5px] font-medium uppercase tracking-[0.05em] text-[#6B655D]">
              Vidhayak Ji Review Mode
            </div>
            <label className="flex cursor-pointer items-center gap-2.5 rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] px-3 py-2 text-[13px] text-[#1C1917]">
              <input
                type="checkbox"
                checked={settings.vidhayak_review_mode === "true"}
                onChange={(e) =>
                  updateSettingField("vidhayak_review_mode", e.target.checked ? "true" : "false")
                }
                className="h-4 w-4 accent-[#E6A82E]"
              />
              <span>Escalate borderline roles to Ask Me</span>
            </label>
          </div>
        </div>

        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          <div>
            <label className="mb-1.5 block text-[11.5px] font-medium uppercase tracking-[0.05em] text-[#6B655D]">
              Antigravity Binary Path (Optional Override)
            </label>
            <input
              type="text"
              value={settings.agy_binary_path ?? ""}
              onChange={(e) => updateSettingField("agy_binary_path", e.target.value)}
              placeholder="Auto-detected from PATH / default install"
              className="w-full rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] px-3 py-1.5 font-mono text-[12px] text-[#1C1917] placeholder:text-[#9A9389] focus:border-[#E6A82E] focus:bg-[#FFFFFF] focus:outline-none"
            />
          </div>

          <div>
            <label className="mb-1.5 block text-[11.5px] font-medium uppercase tracking-[0.05em] text-[#6B655D]">
              Claude Code Binary Path (Optional Override)
            </label>
            <input
              type="text"
              value={settings.claude_binary_path ?? ""}
              onChange={(e) => updateSettingField("claude_binary_path", e.target.value)}
              placeholder="Auto-detected from PATH / default install"
              className="w-full rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] px-3 py-1.5 font-mono text-[12px] text-[#1C1917] placeholder:text-[#9A9389] focus:border-[#E6A82E] focus:bg-[#FFFFFF] focus:outline-none"
            />
          </div>
        </div>
      </form>

      {/* v6.1.0 in-app updates */}
      <UpdatesCard />

      {/* v6 MCP: Use YSY inside Claude */}
      <McpConnectCard />

      {/* Background Running & Windows Startup */}
      <section
        className="rounded-[10px] border border-[#E3DFD6] bg-[#FFFFFF] p-5 space-y-4"
        data-tour="settings-background"
      >
        <div className="flex flex-wrap items-start justify-between gap-2 border-b border-[#ECE8E0] pb-3">
          <div>
            <h2 className="text-[15px] font-semibold text-[#1C1917]">
              Background Office &amp; {isMac ? "Login Items" : "Windows Startup"}
            </h2>
            <p className="text-[12px] text-[#6B655D]">
              {isMac
                ? "Keep the office running in the menu bar when closed so daily hunts run on schedule, and optionally open it quietly at login."
                : "Keep the office running in the system tray when closed so daily hunts run on schedule, and optionally start minimized on Windows boot."}
            </p>
          </div>
          {bgMsg && (
            <span className="rounded-full bg-[#EAF6EE] px-2.5 py-0.5 text-[11.5px] font-medium text-[#1E7A44]">
              {bgMsg}
            </span>
          )}
        </div>

        <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
          <label className="flex cursor-pointer items-start gap-2.5 rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] p-3 text-[12.5px] text-[#1C1917]">
            <input
              type="checkbox"
              disabled={bgSaving || !bgStatus}
              checked={bgStatus?.run_in_background ?? true}
              onChange={(e) =>
                void handleToggleBackgroundSetting({ run_in_background: e.target.checked })
              }
              className="mt-0.5 h-4 w-4 accent-[#E6A82E]"
            />
            <div>
              <div className="font-semibold">Run in background when closed</div>
              <div className="mt-0.5 text-[11.5px] text-[#6B655D]">
                {isMac
                  ? "Closing the window keeps the office in the menu bar (and Dock) instead of stopping automation. Cmd+Q quits."
                  : "Closing the window hides it to the Windows system tray instead of stopping automation."}
              </div>
            </div>
          </label>

          <label className="flex cursor-pointer items-start gap-2.5 rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] p-3 text-[12.5px] text-[#1C1917]">
            <input
              type="checkbox"
              disabled={bgSaving || !bgStatus || !bgStatus.startup?.supported}
              checked={bgStatus ? bgStatus.startup.effective_enabled : true}
              onChange={(e) =>
                void handleToggleBackgroundSetting({ start_on_boot: e.target.checked })
              }
              className="mt-0.5 h-4 w-4 accent-[#E6A82E]"
            />
            <div>
              <div className="font-semibold">{plat.startup_label}</div>
              <div className="mt-0.5 text-[11.5px] text-[#6B655D]">
                {isMac
                  ? `Opens quietly in the menu bar when you log in. ${plat.startup_hint}`
                  : "Launches silently into the tray at login. Also manageable in Windows Task Manager → Startup apps."}
              </div>
              {bgStatus?.startup?.task_manager_disabled && (
                <div className="mt-1 rounded bg-[#FEF3DC] px-2 py-0.5 text-[11px] font-medium text-[#9A6300]">
                  Currently disabled in Windows Task Manager — check to re-enable.
                </div>
              )}
            </div>
          </label>

          <div className="flex items-start gap-2.5 rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] p-3 text-[12.5px] text-[#1C1917]">
            <input
              id="settings-auto-hunt"
              type="checkbox"
              disabled={bgSaving || !bgStatus}
              checked={bgStatus?.auto_hunt_enabled ?? true}
              onChange={(e) =>
                void handleToggleBackgroundSetting({ auto_hunt_enabled: e.target.checked })
              }
              className="mt-0.5 h-4 w-4 cursor-pointer accent-[#E6A82E]"
            />
            <div>
              <label htmlFor="settings-auto-hunt" className="cursor-pointer">
                <div className="font-semibold">Daily auto-hunt</div>
                <div className="mt-0.5 text-[11.5px] text-[#6B655D]">
                  Runs your Morning Hunt every day at the time below ({isMac ? "menu-bar app or LaunchAgent" : "tray app or Windows Task"}, never both).
                </div>
              </label>
              <div className="mt-2 flex items-center gap-2">
                <input
                  type="time"
                  value={huntTimeDraft}
                  disabled={bgSaving || !bgStatus}
                  onChange={(e) => setHuntTimeDraft(e.target.value)}
                  onBlur={(e) => {
                    const v = e.target.value;
                    if (v && v !== bgStatus?.schedule_time && /^([01]\d|2[0-3]):([0-5]\d)$/.test(v)) {
                      void handleToggleBackgroundSetting({ schedule_time: v });
                    }
                  }}
                  aria-label="Daily hunt time"
                  className="rounded-[7px] border border-[#E3DFD6] bg-[#FFFFFF] px-2 py-1 font-mono text-[12px] text-[#1C1917] focus:border-[#E6A82E] focus:outline-none"
                />
                <span className="text-[11.5px] text-[#6B655D]">{formatScheduleTime(huntTimeDraft)}</span>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Anonymous Feedback Card */}
      <form
        onSubmit={handleSendFeedback}
        className="rounded-[10px] border border-[#E3DFD6] bg-[#FFFFFF] p-5 space-y-4"
      >
        <div className="flex flex-wrap items-start justify-between gap-2 border-b border-[#ECE8E0] pb-3">
          <div>
            <h2 className="text-[15px] font-semibold text-[#1C1917]">
              Anonymous Feedback
            </h2>
            <p className="text-[12px] text-[#6B655D]">
              Spot a bug or want a feature? Send feedback straight to the builder — 100% anonymous (never shares your name, email, resume, or API keys).
            </p>
          </div>
          <button
            type="submit"
            disabled={fbSending}
            className="rounded-[8px] bg-[#E6A82E] px-4 py-1.5 text-[12.5px] font-semibold text-[#1C1917] hover:bg-[#D4961F] disabled:opacity-50 cursor-pointer"
          >
            {fbSending ? "Sending…" : "Send Feedback"}
          </button>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {(
            [
              { id: "bug", label: "Bug Report" },
              { id: "feature", label: "Feature Idea" },
              { id: "ux", label: "UI / UX" },
              { id: "other", label: "Other" },
            ] as const
          ).map((cat) => {
            const active = fbCategory === cat.id;
            return (
              <button
                key={cat.id}
                type="button"
                onClick={() => setFbCategory(cat.id)}
                className={`rounded-[7px] border px-3 py-1 text-[12px] font-medium cursor-pointer ${
                  active
                    ? "border-[#E6A82E] bg-[#FDF6E3] text-[#1C1917] font-semibold"
                    : "border-[#E3DFD6] bg-[#FAF9F5] text-[#6B655D] hover:text-[#1C1917]"
                }`}
              >
                {cat.label}
              </button>
            );
          })}
        </div>

        <div>
          <textarea
            rows={3}
            value={fbMessage}
            onChange={(e) => {
              setFbMessage(e.target.value);
              if (fbResult) setFbResult(null);
            }}
            placeholder="Describe what happened or what you'd love to see in the next release…"
            className="w-full rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] p-3 text-[13px] text-[#1C1917] placeholder:text-[#9A9389] focus:border-[#E6A82E] focus:bg-[#FFFFFF] focus:outline-none"
          />
          <label className="mt-2 inline-flex items-center gap-2 text-[12px] text-[#6B655D] cursor-pointer">
            <input
              type="checkbox"
              checked={fbIncludeVersion}
              onChange={(e) => setFbIncludeVersion(e.target.checked)}
              className="h-3.5 w-3.5 accent-[#E6A82E]"
            />
            <span>Include app version tag{appVersion ? ` (v${appVersion})` : ""}</span>
          </label>
        </div>

        {fbResult && (
          <div
            className={`rounded-[8px] border px-3 py-1.5 text-[12px] ${
              fbResult.ok
                ? "border-[#C9E8D4] bg-[#EAF6EE] text-[#1E7A44]"
                : "border-[#F3C6C6] bg-[#FDECEC] text-[#B42318]"
            }`}
          >
            {fbResult.text}
          </div>
        )}
      </form>

      <AboutCard />

      <CliInstallGuideModal
        open={cliGuideOpen}
        onClose={() => setCliGuideOpen(false)}
        harnessStatus={harness}
        onRedetect={() => refreshHarness(true)}
        onSwitchAll={handleSwitchAll}
        switchingProvider={switchingProvider}
      />
    </div>
  );
}
