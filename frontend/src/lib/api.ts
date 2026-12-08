import type {
  AgentId,
  AgentOut,
  AskMeResponse,
  AutomationTaskStatus,
  ChatMessage,
  ChatSendResponse,
  CLIProvider,
  DashboardSummary,
  HarnessStatusResponse,
  HealthResponse,
  HuntRun,
  JobDetail,
  JobDraft,
  JobOut,
  JobsListResponse,
  PingResult,
  SecretsStatus,
  UserProfile,
  WatchlistSource,
  AuthMeResponse,
  AuthActionResponse,
  AuthUser,
  TailoredResume,
  BackgroundAutomationStatus,
} from "./types";
import type { LocationPresetOut, ScamCheckResult } from "./types"; // v6 India
// v6 ATS
import type { AtsReadiness, JobFit, PasteJobRequest, PastedJob } from "./types-ats";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const isFormData =
    typeof FormData !== "undefined" && init?.body instanceof FormData;

  const headers = new Headers(init?.headers);
  if (!isFormData && init?.body !== undefined && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const res = await fetch(path, {
    ...init,
    headers,
    cache: "no-store",
    credentials: "include",
  });

  if (!res.ok) {
    let detail = `Request failed with status ${res.status}`;
    try {
      const data = (await res.json()) as { detail?: string; message?: string };
      if (typeof data?.detail === "string" && data.detail.trim()) {
        detail = data.detail;
      } else if (typeof data?.message === "string" && data.message.trim()) {
        detail = data.message;
      }
    } catch {
      try {
        const text = await res.text();
        if (text.trim()) {
          detail = text.slice(0, 300);
        }
      } catch {
        // ignore body parse failure
      }
    }
    throw new Error(detail);
  }

  if (res.status === 204) {
    return undefined as T;
  }

  return (await res.json()) as T;
}

function buildQuery(params?: Record<string, string | number | boolean | undefined>): string {
  if (!params) return "";
  const sp = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== "") {
      sp.set(key, String(value));
    }
  }
  const qs = sp.toString();
  return qs ? `?${qs}` : "";
}

export const api = {
  health(): Promise<HealthResponse> {
    return request<HealthResponse>("/api/health");
  },

  getDashboardSummary(): Promise<DashboardSummary> {
    return request<DashboardSummary>("/api/dashboard/summary");
  },

  getAgents(): Promise<AgentOut[]> {
    return request<AgentOut[]>("/api/agents");
  },

  updateAgent(
    agentId: AgentId,
    payload: { cli_provider: CLIProvider; model_id: string }
  ): Promise<AgentOut> {
    return request<AgentOut>(`/api/agents/${encodeURIComponent(agentId)}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
  },

  autoConfigureModels(): Promise<{
    ok: boolean;
    changes: { agent_id: string; provider: string; old: string; new: string; reason: string }[];
    agents: AgentOut[];
  }> {
    return request("/api/agents/auto-configure-models", { method: "POST" });
  },

  switchAllAgentsProvider(payload: {
    cli_provider: CLIProvider;
    model_id?: string;
  }): Promise<{ ok: boolean; cli_provider: CLIProvider; agents: AgentOut[] }> {
    return request<{ ok: boolean; cli_provider: CLIProvider; agents: AgentOut[] }>(
      "/api/agents/switch-provider",
      {
        method: "POST",
        body: JSON.stringify(payload),
      }
    );
  },

  pingAgent(agentId: AgentId): Promise<PingResult> {
    return request<PingResult>(`/api/agents/${encodeURIComponent(agentId)}/ping`, {
      method: "POST",
    });
  },

  getHarnessStatus(refresh = false): Promise<HarnessStatusResponse> {
    const qs = buildQuery({ refresh: refresh ? "true" : "false" });
    return request<HarnessStatusResponse>(`/api/harness/status${qs}`);
  },

  getSecretsStatus(): Promise<SecretsStatus> {
    return request<SecretsStatus>("/api/secrets/status");
  },

  updateSecrets(payload: {
    gemini_api_key?: string;
    openai_api_key?: string;
    anthropic_api_key?: string;
    openai_base_url?: string;
  }): Promise<SecretsStatus> {
    return request<SecretsStatus>("/api/secrets", {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
  },

  getSettings(): Promise<Record<string, string>> {
    return request<Record<string, string>>("/api/settings");
  },

  updateSettings(payload: Record<string, string>): Promise<Record<string, string>> {
    return request<Record<string, string>>("/api/settings", {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
  },

  getProfile(): Promise<UserProfile> {
    return request<UserProfile>("/api/profile");
  },

  updateProfile(payload: Partial<UserProfile>): Promise<UserProfile> {
    return request<UserProfile>("/api/profile", {
      method: "PUT",
      body: JSON.stringify(payload),
    });
  },

  uploadResume(file: File): Promise<UserProfile> {
    const formData = new FormData();
    formData.append("file", file);
    return request<UserProfile>("/api/profile/resume", {
      method: "POST",
      body: formData,
    });
  },

  getWatchlist(): Promise<WatchlistSource[]> {
    return request<WatchlistSource[]>("/api/watchlist");
  },

  addWatchlistSource(payload: {
    company_name: string;
    ats_type: string;
    board_slug_or_url: string;
    enabled?: boolean;
  }): Promise<WatchlistSource> {
    return request<WatchlistSource>("/api/watchlist", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  updateWatchlistSource(
    id: number,
    payload: Partial<WatchlistSource>
  ): Promise<WatchlistSource> {
    return request<WatchlistSource>(`/api/watchlist/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
  },

  deleteWatchlistSource(id: number): Promise<{ ok: boolean }> {
    return request<{ ok: boolean }>(`/api/watchlist/${id}`, {
      method: "DELETE",
    });
  },

  stopMorningHunt(runId?: string | null): Promise<HuntRun & { stopping?: boolean }> {
    return request<HuntRun & { stopping?: boolean }>("/api/hunt/stop", {
      method: "POST",
      body: JSON.stringify({ run_id: runId ?? null }),
    });
  },

  runMorningHunt(payload?: {
    trigger_type?: string;
    hours_old?: number;
    skip_jobspy?: boolean;
    skip_llm?: boolean;
    sync?: boolean;
    max_jobs_per_source?: number;
  }): Promise<HuntRun> {
    return request<HuntRun>("/api/hunt/run", {
      method: "POST",
      body: JSON.stringify(payload ?? { trigger_type: "manual" }),
    });
  },

  getHuntRuns(): Promise<HuntRun[]> {
    return request<HuntRun[]>("/api/hunt/runs");
  },

  getJobs(params?: Record<string, string | number | undefined>): Promise<JobsListResponse> {
    const qs = buildQuery(params);
    return request<JobsListResponse>(`/api/jobs${qs}`);
  },

  getJobDetail(jobId: string): Promise<JobDetail> {
    return request<JobDetail>(`/api/jobs/${encodeURIComponent(jobId)}`);
  },

  updateJobStatus(
    jobId: string,
    status: "new" | "saved" | "applied" | "dismissed"
  ): Promise<JobOut> {
    return request<JobOut>(`/api/jobs/${encodeURIComponent(jobId)}`, {
      method: "PATCH",
      body: JSON.stringify({ status }),
    });
  },

  checkJobApplicants(jobId: string): Promise<JobOut> {
    return request<JobOut>(`/api/jobs/${encodeURIComponent(jobId)}/check-applicants`, {
      method: "POST",
    });
  },

  submitFeedback(payload: {
    category: "bug" | "feature" | "ux" | "other";
    message: string;
    include_version?: boolean;
  }): Promise<{ ok: boolean; id?: number }> {
    return request<{ ok: boolean; id?: number }>("/api/feedback", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  askPaSirForJob(jobId: string, customInstruction?: string): Promise<JobDraft> {
    return request<JobDraft>(`/api/jobs/${encodeURIComponent(jobId)}/pa-sir`, {
      method: "POST",
      body: JSON.stringify({ custom_instruction: customInstruction ?? "" }),
    });
  },

  tailorResumeForJob(jobId: string, customInstruction?: string): Promise<TailoredResume> {
    return request<TailoredResume>(
      `/api/jobs/${encodeURIComponent(jobId)}/tailor-resume`,
      {
        method: "POST",
        body: JSON.stringify({ custom_instruction: customInstruction ?? "" }),
      }
    );
  },

  updateTailoredResume(
    jobId: string,
    payload: { tailored_summary?: string; tailored_resume_markdown?: string }
  ): Promise<TailoredResume> {
    return request<TailoredResume>(
      `/api/jobs/${encodeURIComponent(jobId)}/tailor-resume`,
      {
        method: "PUT",
        body: JSON.stringify(payload),
      }
    );
  },

  getTailoredResumeExportUrl(jobId: string, format: "docx" | "pdf" | "md"): string {
    return `/api/jobs/${encodeURIComponent(jobId)}/tailor-resume/export?format=${encodeURIComponent(format)}`;
  },

  getAskMe(windowFilter?: string, status = "pending"): Promise<AskMeResponse> {
    const qs = buildQuery({
      window: windowFilter ?? "all",
      status,
    });
    return request<AskMeResponse>(`/api/ask-me${qs}`);
  },

  resolveAskMe(
    itemId: string,
    action: "approve" | "save" | "dismiss"
  ): Promise<{ ok?: boolean; id?: string; status?: string }> {
    return request<{ ok?: boolean; id?: string; status?: string }>(
      `/api/ask-me/${encodeURIComponent(itemId)}`,
      {
        method: "PATCH",
        body: JSON.stringify({ action }),
      }
    );
  },

  getChatMessages(limit = 50): Promise<ChatMessage[]> {
    const qs = buildQuery({ limit });
    return request<ChatMessage[]>(`/api/chat/messages${qs}`);
  },

  sendChatMessage(payload: {
    target_agent_id: "pa_sir" | "vidhayak_ji";
    message: string;
    job_id?: string | null;
  }): Promise<ChatSendResponse> {
    return request<ChatSendResponse>("/api/chat/send", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  getTaskStatus(): Promise<AutomationTaskStatus> {
    return request<AutomationTaskStatus>("/api/automations/task-status");
  },

  registerTask(scheduleTime?: string): Promise<AutomationTaskStatus> {
    return request<AutomationTaskStatus>("/api/automations/register-task", {
      method: "POST",
      body: JSON.stringify({ schedule_time: scheduleTime ?? "08:00" }),
    });
  },

  getBackgroundStatus(): Promise<BackgroundAutomationStatus> {
    return request<BackgroundAutomationStatus>("/api/automations/background-status");
  },

  updateBackgroundConfig(payload: {
    run_in_background?: boolean;
    start_on_boot?: boolean;
    auto_hunt_enabled?: boolean;
    schedule_time?: string;
  }): Promise<BackgroundAutomationStatus> {
    return request<BackgroundAutomationStatus>("/api/automations/background-config", {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
  },

  getAuthMe(): Promise<AuthMeResponse> {
    return request<AuthMeResponse>("/api/auth/me");
  },

  signup(payload: {
    full_name: string;
    email: string;
    password: string;
  }): Promise<AuthActionResponse> {
    return request<AuthActionResponse>("/api/auth/signup", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  login(payload: {
    email: string;
    password: string;
  }): Promise<AuthActionResponse> {
    return request<AuthActionResponse>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  googleLocalLogin(payload: {
    email: string;
    full_name?: string;
  }): Promise<AuthActionResponse> {
    return request<AuthActionResponse>("/api/auth/google/local", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  completeOnboarding(): Promise<{ ok: boolean; user: AuthUser }> {
    return request<{ ok: boolean; user: AuthUser }>(
      "/api/auth/complete-onboarding",
      {
        method: "POST",
      }
    );
  },

  logout(): Promise<{ ok: boolean }> {
    return request<{ ok: boolean }>("/api/auth/logout", {
      method: "POST",
    });
  },

  // v6 India
  scamCheckJob(jobId: string): Promise<ScamCheckResult> {
    return request<ScamCheckResult>(`/api/jobs/${encodeURIComponent(jobId)}/scam-check`, {
      method: "POST",
    });
  },

  getLocationPresets(): Promise<{ items: LocationPresetOut[] }> {
    return request<{ items: LocationPresetOut[] }>("/api/india/location-presets");
  },

  // v6 ATS
  getAtsReadiness(): Promise<AtsReadiness> {
    return request<AtsReadiness>("/api/ats/readiness");
  },

  recomputeAtsReadiness(): Promise<AtsReadiness> {
    return request<AtsReadiness>("/api/ats/readiness", { method: "POST" });
  },

  getJobFit(jobId: string): Promise<JobFit> {
    return request<JobFit>(`/api/jobs/${encodeURIComponent(jobId)}/fit`);
  },

  runDeepJobFit(jobId: string): Promise<JobFit> {
    return request<JobFit>(`/api/jobs/${encodeURIComponent(jobId)}/fit`, { method: "POST" });
  },

  pasteJob(payload: PasteJobRequest): Promise<PastedJob> {
    return request<PastedJob>("/api/jobs/paste", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
};

// v6 MCP: "Use YSY inside Claude (MCP)" settings card
export type McpClientId = "claude_code" | "antigravity";

export interface McpClientState {
  connected: boolean;
  up_to_date?: boolean;
  conflict: boolean;
  error: string | null;
  config_path: string;
  config_paths?: string[];
  cli_found?: boolean;
  manual_command?: string;
}

export interface McpStatus {
  server_name: string;
  write_enabled: boolean;
  launch: { command: string; args: string[]; env: Record<string, string> };
  desktop_snippet: string;
  claude_code_command: string;
  clients: {
    claude_code: McpClientState;
    antigravity: McpClientState;
    claude_desktop: McpClientState;
  };
}

export interface McpConnectResponse {
  ok: boolean;
  status: McpStatus;
}

export const mcpApi = {
  getStatus(): Promise<McpStatus> {
    return request<McpStatus>("/api/mcp/status");
  },

  setWriteEnabled(writeEnabled: boolean): Promise<{ write_enabled: boolean }> {
    return request<{ write_enabled: boolean }>("/api/mcp/settings", {
      method: "PUT",
      body: JSON.stringify({ write_enabled: writeEnabled }),
    });
  },

  connect(client: McpClientId): Promise<McpConnectResponse> {
    return request<McpConnectResponse>(`/api/mcp/connect/${client}`, { method: "POST" });
  },

  disconnect(client: McpClientId): Promise<McpConnectResponse> {
    return request<McpConnectResponse>(`/api/mcp/disconnect/${client}`, { method: "POST" });
  },
};

// v6.1.0 in-app updates
export interface UpdateStatus {
  current: string;
  latest: string;
  available: boolean;
  mandatory: boolean;
  platform: "windows" | "mac" | "other";
  install_mode: "in_app" | "link";
  highlights: string[];
  notes_url: string;
  released_at: string;
  download_url: string;
  download_page: string;
  size: number;
  state: "up_to_date" | "available" | "downloading" | "ready" | "installing" | "error";
  downloaded: number;
  total: number;
  error: string;
  check_error: string;
  skipped: boolean;
  check_enabled: boolean;
  last_checked_at: number;
  hunt_running: boolean;
  just_installed: string;
  failed_version: string;
  install_log: string;
}

export const updateApi = {
  status(): Promise<UpdateStatus> {
    return request<UpdateStatus>("/api/update/status");
  },
  check(): Promise<UpdateStatus> {
    return request<UpdateStatus>("/api/update/check", { method: "POST" });
  },
  download(): Promise<UpdateStatus> {
    return request<UpdateStatus>("/api/update/download", { method: "POST" });
  },
  install(): Promise<{ ok: boolean; version: string }> {
    return request<{ ok: boolean; version: string }>("/api/update/install", { method: "POST" });
  },
  skip(version: string): Promise<{ ok: boolean }> {
    return request<{ ok: boolean }>("/api/update/skip", {
      method: "POST",
      body: JSON.stringify({ version }),
    });
  },
  setCheckEnabled(checkEnabled: boolean): Promise<UpdateStatus> {
    return request<UpdateStatus>("/api/update/settings", {
      method: "PUT",
      body: JSON.stringify({ check_enabled: checkEnabled }),
    });
  },
  whatsNewSeen(): Promise<{ ok: boolean }> {
    return request<{ ok: boolean }>("/api/update/whats-new/seen", { method: "POST" });
  },
};
