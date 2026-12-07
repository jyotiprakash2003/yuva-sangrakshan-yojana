# Frontend Shared Exports Contract

Shared between **Session 3 (`ysy-frontend-shell`)** and **Session 4 (`ysy-frontend-views`)**.
Session 3 implements `src/lib/types.ts`, `src/lib/api.ts`, `src/lib/office-context.tsx`, and `src/components/agents/AgentAvatar.tsx`.
Session 4 imports ONLY from these exact paths and symbol names.

## 1. `src/lib/types.ts`
Export interfaces:
- `AgentId = "vidhayak_ji" | "collector_sahab" | "pa_sir"`
- `AgentStatus = "sleeping" | "working" | "attention" | "error"`
- `CLIProvider = "antigravity" | "claude_code"`
- `AgentOut`
- `CLIModelInfo` (`{ id: string; display_name: string }`)
- `ProviderStatus` (`{ provider: CLIProvider; installed: boolean; binary_path: string; version: string; models: CLIModelInfo[]; error: string }`)
- `HarnessStatusResponse` (`{ antigravity: ProviderStatus; claude_code: ProviderStatus }`)
- `PingResult`
- `DashboardSummary`
- `UserProfile`
- `WatchlistSource`
- `HuntRun`
- `JobOut`
- `JobDraft`
- `JobDetail`
- `AskMeItem`
- `AskMeResponse`
- `ChatMessage`
- `AutomationTaskStatus`

## 2. `src/lib/api.ts`
Export `api` object (all methods return typed Promises and throw `Error` with `detail` on non-2xx):
- `health()`
- `getDashboardSummary()`
- `getAgents()`
- `updateAgent(agentId: AgentId, payload: { cli_provider: CLIProvider; model_id: string })`
- `pingAgent(agentId: AgentId)`
- `getHarnessStatus(refresh?: boolean)`
- `getSettings()`
- `updateSettings(payload: Record<string, string>)`
- `getProfile()`
- `updateProfile(payload: Partial<UserProfile>)`
- `uploadResume(file: File)`
- `getWatchlist()`
- `addWatchlistSource(payload: { company_name: string; ats_type: string; board_slug_or_url: string; enabled?: boolean })`
- `updateWatchlistSource(id: number, payload: Partial<WatchlistSource>)`
- `deleteWatchlistSource(id: number)`
- `runMorningHunt(payload?: { trigger_type?: string; hours_old?: number; skip_jobspy?: boolean; skip_llm?: boolean; sync?: boolean })`
- `getHuntRuns()`
- `getJobs(params?: Record<string, string | number | undefined>)`
- `getJobDetail(jobId: string)`
- `updateJobStatus(jobId: string, status: "new" | "saved" | "applied" | "dismissed")`
- `askPaSirForJob(jobId: string, customInstruction?: string)`
- `getAskMe(windowFilter?: string, status?: string)`
- `resolveAskMe(itemId: string, action: "approve" | "save" | "dismiss")`
- `getChatMessages()`
- `sendChatMessage(payload: { target_agent_id: "pa_sir" | "vidhayak_ji"; message: string; job_id?: string | null })`
- `getTaskStatus()`
- `registerTask(scheduleTime?: string)`

## 3. `src/lib/office-context.tsx`
Export `OfficeProvider` and `useOffice()` returning:
- `summary: DashboardSummary | null`
- `agents: AgentOut[]`
- `harnessStatus: HarnessStatusResponse | null`
- `sseConnected: boolean`
- `activeHunt: HuntRun | null`
- `chatOpen: boolean`
- `setChatOpen: (open: boolean) => void`
- `chatTarget: "pa_sir" | "vidhayak_ji"`
- `setChatTarget: (t: "pa_sir" | "vidhayak_ji") => void`
- `chatMessages: ChatMessage[]`
- `sendChat: (message: string, jobId?: string | null) => Promise<void>`
- `triggerMorningHunt: () => Promise<void>`
- `refreshSummary: () => Promise<void>`
- `refreshHarness: (force?: boolean) => Promise<void>`

## 4. `src/components/agents/AgentAvatar.tsx`
Export `<AgentAvatar />` accepting:
```ts
export interface AgentAvatarProps {
  agentId: "vidhayak_ji" | "collector_sahab" | "pa_sir" | "ysy_logo";
  status?: "sleeping" | "working" | "attention" | "error";
  size?: "xs" | "sm" | "md" | "lg";
  className?: string;
}
```
Uses `/avatars/<name>.png` with `image-rendering: pixelated`, stepped pixel micro-animations (`working`, `sleeping`, `attention`), and inline pixel-art SVG fallback if image fails to load.
