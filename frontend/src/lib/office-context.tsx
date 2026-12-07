"use client";

import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
} from "react";
import { api } from "./api";
import type {
  AgentId,
  AgentOut,
  AgentStatus,
  AuthUser,
  ChatMessage,
  CLIProvider,
  DashboardSummary,
  HarnessStatusResponse,
  HuntRun,
  UserProfile,
} from "./types";

const DEFAULT_AGENTS: AgentOut[] = [
  {
    id: "vidhayak_ji",
    display_name: "Vidhayak Ji",
    role: "Manager & Orchestrator",
    role_badge: "orchestrator",
    avatar_path: "/avatars/vidhayak-ji.png",
    cli_provider: "antigravity",
    model_id: "gemini-4-neon-medium",
    status: "sleeping",
    current_task: "",
    last_error: "",
    last_active_at: null,
    updated_at: "",
  },
  {
    id: "collector_sahab",
    display_name: "Collector Sahab",
    role: "Scraper & Classifier",
    role_badge: "scraper",
    avatar_path: "/avatars/collector-sahab.png",
    cli_provider: "antigravity",
    model_id: "gemini-4-carbon-low",
    status: "sleeping",
    current_task: "",
    last_error: "",
    last_active_at: null,
    updated_at: "",
  },
  {
    id: "pa_sir",
    display_name: "PA Sir",
    role: "Personal Assistant",
    role_badge: "assistant",
    avatar_path: "/avatars/pa-sir.png",
    cli_provider: "antigravity",
    model_id: "gemini-4-neon-medium",
    status: "sleeping",
    current_task: "",
    last_error: "",
    last_active_at: null,
    updated_at: "",
  },
];

const SSE_BACKOFF_MS = [3000, 6000, 12000, 30000];

export interface OfficeContextValue {
  theme: "light" | "dark";
  setTheme: (theme: "light" | "dark") => void;
  toggleTheme: () => void;
  summary: DashboardSummary | null;
  agents: AgentOut[];
  agentsLoaded: boolean;
  harnessStatus: HarnessStatusResponse | null;
  userProfile: UserProfile | null;
  authUser: AuthUser | null;
  authLoading: boolean;
  googleOauthConfigured: boolean;
  suggestedGoogleEmail: string;
  sseConnected: boolean;
  activeHunt: HuntRun | null;
  huntTriggering: boolean;
  huntStopping: boolean;
  lastHuntError: string | null;
  chatOpen: boolean;
  setChatOpen: (open: boolean) => void;
  chatTarget: "pa_sir" | "vidhayak_ji";
  setChatTarget: (t: "pa_sir" | "vidhayak_ji") => void;
  chatMessages: ChatMessage[];
  chatSending: boolean;
  sendChat: (message: string, jobId?: string | null) => Promise<void>;
  triggerMorningHunt: () => Promise<void>;
  stopMorningHunt: () => Promise<void>;
  refreshSummary: () => Promise<void>;
  refreshHarness: (force?: boolean) => Promise<void>;
  refreshProfile: () => Promise<void>;
  refreshAuth: () => Promise<void>;
  setAuthUser: React.Dispatch<React.SetStateAction<AuthUser | null>>;
  completeOnboarding: () => Promise<AuthUser>;
  logout: () => Promise<void>;
  walkthroughOpen: boolean;
  startWalkthrough: () => void;
  closeWalkthrough: () => void;
  updateAgentModel: (
    agentId: AgentId,
    cli_provider: CLIProvider,
    model_id: string
  ) => Promise<AgentOut>;
}

const OfficeContext = createContext<OfficeContextValue | null>(null);

export function OfficeProvider({ children }: { children: React.ReactNode }) {
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [theme, setThemeState] = useState<"light" | "dark">("light");
  const [agents, setAgents] = useState<AgentOut[]>(DEFAULT_AGENTS);
  const [agentsLoaded, setAgentsLoaded] = useState<boolean>(false);
  const [harnessStatus, setHarnessStatus] =
    useState<HarnessStatusResponse | null>(null);
  const [userProfile, setUserProfile] = useState<UserProfile | null>(null);
  const [authUser, setAuthUser] = useState<AuthUser | null>(null);
  const [authLoading, setAuthLoading] = useState<boolean>(true);
  const [googleOauthConfigured, setGoogleOauthConfigured] =
    useState<boolean>(false);
  const [suggestedGoogleEmail, setSuggestedGoogleEmail] =
    useState<string>("");
  const [sseConnected, setSseConnected] = useState(false);
  const [activeHunt, setActiveHunt] = useState<HuntRun | null>(null);
  const [huntTriggering, setHuntTriggering] = useState(false);
  const [huntStopping, setHuntStopping] = useState(false);
  const [lastHuntError, setLastHuntError] = useState<string | null>(null);

  const [chatOpen, setChatOpen] = useState(false);
  const [chatTarget, setChatTarget] = useState<"pa_sir" | "vidhayak_ji">(
    "pa_sir"
  );
  const [chatMessages, setChatMessages] = useState<ChatMessage[]>([]);
  const [chatSending, setChatSending] = useState(false);
  const [walkthroughOpen, setWalkthroughOpen] = useState(false);

  const refreshTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const eventSourceRef = useRef<EventSource | null>(null);

  // Hydrate persisted theme from localStorage on mount
  useEffect(() => {
    try {
      const saved = window.localStorage.getItem("ysy_theme");
      const initial: "light" | "dark" = saved === "dark" ? "dark" : "light";
      setThemeState(initial);
      document.documentElement.classList.toggle("dark", initial === "dark");
      document.documentElement.setAttribute("data-theme", initial);
    } catch {
      // ignore storage errors
    }
  }, []);

  const setTheme = useCallback((next: "light" | "dark") => {
    setThemeState(next);
    try {
      window.localStorage.setItem("ysy_theme", next);
    } catch {
      // ignore storage errors
    }
    if (typeof document !== "undefined") {
      document.documentElement.classList.toggle("dark", next === "dark");
      document.documentElement.setAttribute("data-theme", next);
    }
  }, []);

  const toggleTheme = useCallback(() => {
    setThemeState((prev) => {
      const next: "light" | "dark" = prev === "dark" ? "light" : "dark";
      try {
        window.localStorage.setItem("ysy_theme", next);
      } catch {
        // ignore storage errors
      }
      if (typeof document !== "undefined") {
        document.documentElement.classList.toggle("dark", next === "dark");
        document.documentElement.setAttribute("data-theme", next);
      }
      return next;
    });
  }, []);

  const refreshSummary = useCallback(async () => {
    try {
      const data = await api.getDashboardSummary();
      setSummary(data);
      if (Array.isArray(data.agents) && data.agents.length > 0) {
        setAgents(data.agents);
        setAgentsLoaded(true);
      }
      if (data.latest_hunt) {
        setActiveHunt(data.latest_hunt);
      }
    } catch {
      // Backend may be starting up; keep last known state gracefully
    }
  }, []);

  const scheduleSummaryRefresh = useCallback(() => {
    if (refreshTimerRef.current) {
      clearTimeout(refreshTimerRef.current);
    }
    refreshTimerRef.current = setTimeout(() => {
      void refreshSummary();
    }, 250);
  }, [refreshSummary]);

  const refreshHarness = useCallback(async (force = false) => {
    try {
      const data = await api.getHarnessStatus(force);
      setHarnessStatus(data);
    } catch {
      // Keep last known harness state
    }
  }, []);

  const refreshProfile = useCallback(async () => {
    try {
      const profile = await api.getProfile();
      setUserProfile(profile);
    } catch {
      // Keep last known profile state
    }
  }, []);

  const refreshProfileAndChat = useCallback(async () => {
    const [profileRes, chatRes] = await Promise.allSettled([
      api.getProfile(),
      api.getChatMessages(50),
    ]);
    if (profileRes.status === "fulfilled") {
      setUserProfile(profileRes.value);
    }
    if (chatRes.status === "fulfilled" && Array.isArray(chatRes.value)) {
      setChatMessages(chatRes.value);
    }
  }, []);

  const refreshAuth = useCallback(async () => {
    try {
      const me = await api.getAuthMe();
      setAuthUser(me.authenticated ? me.user : null);
      setGoogleOauthConfigured(Boolean(me.google_oauth_configured));
      setSuggestedGoogleEmail(me.suggested_google_email || "");
    } catch {
      setAuthUser(null);
    } finally {
      setAuthLoading(false);
    }
  }, []);

  // Initial auth probe on mount
  useEffect(() => {
    void refreshAuth();
  }, [refreshAuth]);

  const isAuthenticated = Boolean(authUser);

  // Operational data bootstrap — gated strictly on authentication
  useEffect(() => {
    if (!isAuthenticated) return;
    void refreshSummary();
    void refreshHarness(false);
    void refreshProfileAndChat();
  }, [isAuthenticated, refreshSummary, refreshHarness, refreshProfileAndChat]);

  // Live SSE subscription — gated on authentication, with capped exponential backoff
  useEffect(() => {
    if (!isAuthenticated || typeof EventSource === "undefined") {
      eventSourceRef.current?.close();
      eventSourceRef.current = null;
      setSseConnected(false);
      return;
    }

    let reconnectTimer: ReturnType<typeof setTimeout> | null = null;
    let disposed = false;
    let retryAttempt = 0;
    let hasConnectedOnce = false;

    const connect = () => {
      if (disposed) return;
      const es = new EventSource("/api/events");
      eventSourceRef.current = es;

      es.onopen = () => {
        setSseConnected(true);
        retryAttempt = 0;
        if (hasConnectedOnce) {
          void refreshSummary();
        }
        hasConnectedOnce = true;
      };

      es.onerror = () => {
        setSseConnected(false);
        es.close();
        if (eventSourceRef.current === es) {
          eventSourceRef.current = null;
        }
        if (!disposed) {
          const delay =
            SSE_BACKOFF_MS[Math.min(retryAttempt, SSE_BACKOFF_MS.length - 1)];
          retryAttempt += 1;
          reconnectTimer = setTimeout(connect, delay);
        }
      };

      es.addEventListener("heartbeat", () => {
        setSseConnected(true);
      });

      es.addEventListener("agent_status", (evt: MessageEvent) => {
        try {
          const payload = JSON.parse(evt.data) as {
            agent_id: AgentId;
            status?: AgentStatus;
            current_task?: string;
            last_error?: string;
            cli_provider?: CLIProvider;
            model_id?: string;
          };

          setAgents((prev) =>
            prev.map((a) =>
              a.id === payload.agent_id
                ? {
                    ...a,
                    status: payload.status ?? a.status,
                    current_task:
                      payload.current_task !== undefined
                        ? payload.current_task
                        : a.current_task,
                    last_error:
                      payload.last_error !== undefined
                        ? payload.last_error
                        : a.last_error,
                    cli_provider: payload.cli_provider ?? a.cli_provider,
                    model_id: payload.model_id ?? a.model_id,
                    updated_at: new Date().toISOString(),
                  }
                : a
            )
          );
          scheduleSummaryRefresh();
        } catch {
          // ignore malformed SSE JSON
        }
      });

      es.addEventListener("hunt_progress", (evt: MessageEvent) => {
        try {
          const payload = JSON.parse(evt.data) as {
            run_id?: string;
            id?: string;
            status: string;
            current_step?: string;
            jobs_found?: number;
            jobs_new?: number;
            duplicates_skipped?: number;
            ask_me_created?: number;
            warnings?: string[];
          };

          setActiveHunt((prev) => {
            const incomingId = payload.run_id ?? payload.id;
            const isNewRun = Boolean(incomingId && prev && incomingId !== prev.id);
            return {
              id: incomingId ?? prev?.id ?? "active",
              status: payload.status,
              current_step: payload.current_step ?? prev?.current_step,
              jobs_found: payload.jobs_found ?? prev?.jobs_found ?? 0,
              jobs_new: payload.jobs_new ?? prev?.jobs_new ?? 0,
              duplicates_skipped:
                payload.duplicates_skipped ?? prev?.duplicates_skipped ?? 0,
              ask_me_created: payload.ask_me_created ?? prev?.ask_me_created ?? 0,
              warnings: payload.warnings ?? prev?.warnings ?? [],
              started_at: isNewRun
                ? new Date().toISOString()
                : prev?.started_at ?? new Date().toISOString(),
              finished_at:
                payload.status === "completed" ||
                payload.status === "partial" ||
                payload.status === "failed"
                  ? new Date().toISOString()
                  : null,
            };
          });

          scheduleSummaryRefresh();
        } catch {
          // ignore malformed SSE JSON
        }
      });

      es.addEventListener("tokens_updated", (evt: MessageEvent) => {
        try {
          const payload = JSON.parse(evt.data) as {
            agent_id?: AgentId;
            total_tokens?: number;
            today_tokens?: number;
          };
          setSummary((prev) => {
            if (!prev) return prev;
            const nextPerAgent = { ...prev.tokens.per_agent };
            if (payload.agent_id && typeof payload.total_tokens === "number") {
              nextPerAgent[payload.agent_id] =
                (nextPerAgent[payload.agent_id] ?? 0) + payload.total_tokens;
            }
            return {
              ...prev,
              tokens: {
                ...prev.tokens,
                today:
                  typeof payload.today_tokens === "number"
                    ? payload.today_tokens
                    : prev.tokens.today + (payload.total_tokens ?? 0),
                per_agent: nextPerAgent,
              },
            };
          });
          scheduleSummaryRefresh();
        } catch {
          // ignore malformed SSE JSON
        }
      });

      es.addEventListener("ask_me_created", (evt: MessageEvent) => {
        try {
          const payload = JSON.parse(evt.data) as {
            count?: number;
            pending_total?: number;
          };
          setSummary((prev) => {
            if (!prev) return prev;
            return {
              ...prev,
              counts: {
                ...prev.counts,
                ask_me_pending:
                  typeof payload.pending_total === "number"
                    ? payload.pending_total
                    : prev.counts.ask_me_pending + (payload.count ?? 1),
              },
            };
          });
          scheduleSummaryRefresh();
        } catch {
          // ignore malformed SSE JSON
        }
      });
    };

    connect();

    return () => {
      disposed = true;
      if (reconnectTimer) clearTimeout(reconnectTimer);
      if (refreshTimerRef.current) clearTimeout(refreshTimerRef.current);
      eventSourceRef.current?.close();
      eventSourceRef.current = null;
    };
  }, [isAuthenticated, refreshSummary, scheduleSummaryRefresh]);

  const triggerMorningHunt = useCallback(async () => {
    setHuntTriggering(true);
    setLastHuntError(null);
    try {
      const run = await api.runMorningHunt({ trigger_type: "manual" });
      setActiveHunt(run);
      await refreshSummary();
    } catch (err) {
      const msg =
        err instanceof Error ? err.message : "Failed to start Morning Hunt";
      setLastHuntError(msg);
      throw err;
    } finally {
      setHuntTriggering(false);
    }
  }, [refreshSummary]);

  const stopMorningHunt = useCallback(async () => {
    setHuntStopping(true);
    setLastHuntError(null);
    try {
      const run = await api.stopMorningHunt(activeHunt?.status === "running" ? activeHunt.id : null);
      setActiveHunt(run);
      await refreshSummary();
    } catch (err) {
      setLastHuntError(err instanceof Error ? err.message : "Could not stop the hunt");
    } finally {
      setHuntStopping(false);
    }
  }, [activeHunt, refreshSummary]);

  const sendChat = useCallback(
    async (message: string, jobId?: string | null) => {
      const trimmed = message.trim();
      if (!trimmed) return;

      setChatOpen(true);
      setChatSending(true);

      const optimisticUserMsg: ChatMessage = {
        id: `temp-${Date.now()}`,
        sender: "user",
        role: "user",
        target_agent_id: chatTarget,
        content: trimmed,
        job_id: jobId ?? null,
        created_at: new Date().toISOString(),
      };
      setChatMessages((prev) => [...prev, optimisticUserMsg]);

      try {
        const res = await api.sendChatMessage({
          target_agent_id: chatTarget,
          message: trimmed,
          job_id: jobId ?? null,
        });

        const agentMessageWithCitations: ChatMessage = {
          ...res.agent_message,
          cited_jobs:
            res.cited_jobs && res.cited_jobs.length > 0
              ? res.cited_jobs
              : res.agent_message.cited_jobs,
        };

        setChatMessages((prev) => [
          ...prev.filter((m) => m.id !== optimisticUserMsg.id),
          res.user_message,
          agentMessageWithCitations,
        ]);
        scheduleSummaryRefresh();
      } catch (err) {
        const errText =
          err instanceof Error ? err.message : "Failed to reach agent";
        const errorMsg: ChatMessage = {
          id: `err-${Date.now()}`,
          sender: chatTarget,
          role: "assistant",
          agent_id: chatTarget,
          target_agent_id: chatTarget,
          content: `Could not send message: ${errText}`,
          created_at: new Date().toISOString(),
        };
        setChatMessages((prev) => [
          ...prev.filter((m) => m.id !== optimisticUserMsg.id),
          errorMsg,
        ]);
      } finally {
        setChatSending(false);
      }
    },
    [chatTarget, scheduleSummaryRefresh]
  );

  const startWalkthrough = useCallback(() => {
    setWalkthroughOpen(true);
  }, []);

  const closeWalkthrough = useCallback(() => {
    setWalkthroughOpen(false);
    try {
      window.localStorage.removeItem("ysy_walkthrough_pending");
    } catch {
      // ignore storage errors
    }
    void api.updateSettings({ walkthrough_completed: "true" }).catch(() => {});
  }, []);

  const updateAgentModel = useCallback(
    async (
      agentId: AgentId,
      cli_provider: CLIProvider,
      model_id: string
    ): Promise<AgentOut> => {
      const updated = await api.updateAgent(agentId, {
        cli_provider,
        model_id,
      });
      setAgents((prev) => prev.map((a) => (a.id === agentId ? updated : a)));
      setAgentsLoaded(true);
      scheduleSummaryRefresh();
      return updated;
    },
    [scheduleSummaryRefresh]
  );

  const completeOnboarding = useCallback(async (): Promise<AuthUser> => {
    const res = await api.completeOnboarding();
    setAuthUser(res.user);
    void refreshSummary();
    void refreshProfileAndChat();
    return res.user;
  }, [refreshSummary, refreshProfileAndChat]);

  const logout = useCallback(async () => {
    try {
      await api.logout();
    } finally {
      eventSourceRef.current?.close();
      eventSourceRef.current = null;
      if (refreshTimerRef.current) {
        clearTimeout(refreshTimerRef.current);
        refreshTimerRef.current = null;
      }
      setSseConnected(false);
      setAuthUser(null);
      setSummary(null);
      setUserProfile(null);
      setChatMessages([]);
      setActiveHunt(null);
      setAgents(DEFAULT_AGENTS);
      setAgentsLoaded(false);
      setChatOpen(false);
    }
  }, []);

  return (
    <OfficeContext.Provider
      value={{
        theme,
        setTheme,
        toggleTheme,
        summary,
        agents,
        agentsLoaded,
        harnessStatus,
        userProfile,
        authUser,
        authLoading,
        googleOauthConfigured,
        suggestedGoogleEmail,
        sseConnected,
        activeHunt,
        huntTriggering,
        huntStopping,
        stopMorningHunt,
        lastHuntError,
        chatOpen,
        setChatOpen,
        chatTarget,
        setChatTarget,
        chatMessages,
        chatSending,
        sendChat,
        triggerMorningHunt,
        refreshSummary,
        refreshHarness,
        refreshProfile,
        refreshAuth,
        setAuthUser,
        completeOnboarding,
        logout,
        walkthroughOpen,
        startWalkthrough,
        closeWalkthrough,
        updateAgentModel,
      }}
    >
      {children}
    </OfficeContext.Provider>
  );
}

export function useOffice(): OfficeContextValue {
  const ctx = useContext(OfficeContext);
  if (!ctx) {
    throw new Error("useOffice must be used within an OfficeProvider");
  }
  return ctx;
}
