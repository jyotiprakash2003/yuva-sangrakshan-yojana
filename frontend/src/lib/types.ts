export type AgentId = "vidhayak_ji" | "collector_sahab" | "pa_sir";

export type AgentStatus = "sleeping" | "working" | "attention" | "error";

export type CLIProvider =
  | "antigravity"
  | "claude_code"
  | "gemini_api"
  | "openai_api"
  | "anthropic_api";

export interface AgentOut {
  id: AgentId;
  display_name: string;
  role: string;
  role_badge: "orchestrator" | "scraper" | "assistant" | string;
  avatar_path: string;
  cli_provider: CLIProvider;
  model_id: string;
  status: AgentStatus;
  current_task: string;
  last_error: string;
  last_active_at: string | null;
  updated_at: string;
}

export interface CLIModelInfo {
  id: string;
  display_name: string;
}

export interface ProviderStatus {
  provider: CLIProvider;
  installed: boolean;
  binary_path: string;
  version: string;
  models: CLIModelInfo[];
  error: string;
}

export interface HarnessStatusResponse {
  antigravity: ProviderStatus;
  claude_code: ProviderStatus;
  gemini_api?: ProviderStatus;
  openai_api?: ProviderStatus;
  anthropic_api?: ProviderStatus;
}

export interface SecretsStatus {
  gemini_api_key_set: boolean;
  openai_api_key_set: boolean;
  anthropic_api_key_set: boolean;
  openai_base_url: string;
  vault_encrypted: boolean;
}

export interface PingResult {
  ok: boolean;
  agent_id: AgentId;
  cli_provider: CLIProvider;
  model_id: string;
  reply: string;
  latency_ms: number;
  input_tokens: number;
  output_tokens: number;
  total_tokens: number;
  estimated: boolean;
  error: string;
}

export interface TokenTimelineCell {
  minute_label: string;
  tokens: number;
  agent_id: AgentId | string | null;
}

export interface DashboardTokenSummary {
  today: number;
  five_hours: number;
  this_week: number;
  per_minute: number;
  active_now_count: number;
  per_agent: Record<AgentId, number> & Record<string, number>;
  timeline_cells: TokenTimelineCell[];
}

export interface DashboardCounts {
  jobs_total: number;
  jobs_today: number;
  jobs_saved: number;
  ask_me_pending: number;
  /** v6.1.0: jobs scraped today with match_score >= strong_match_score (not dismissed) */
  strong_today?: number;
  jobs_applied?: number;
  applications_open?: number; // v7 File Movement: open applications (not closed)
  checkins_due?: number; // v7: "Did they reply?" check-ins waiting
}

/** v6.1.0: one of today's best matches, for the Home Office "Today's hunt" card */
export interface DashboardTopJob {
  id: string;
  title: string;
  company: string;
  location: string;
  match_score: number;
  fit_score: number | null;
}

export interface DashboardSummary {
  agents: AgentOut[];
  tokens: DashboardTokenSummary;
  latest_hunt: HuntRun | null;
  counts: DashboardCounts;
  strong_match_score?: number;
  top_today?: DashboardTopJob[];
  harness: {
    antigravity_ready: boolean;
    claude_code_ready: boolean;
    gemini_api_ready?: boolean;
    openai_api_ready?: boolean;
    anthropic_api_ready?: boolean;
  };
  profile_configured: boolean;
  gazette?: import("./types-v7").GazetteData; // v7 Morning Gazette
}

export interface UserProfile {
  id: number;
  full_name: string;
  email: string;
  years_experience: number;
  target_roles: string[];
  /** v6.0.1: field / industry of work (e.g. "VFX & Animation"); steers related job titles in the search */
  industry?: string;
  core_skills: string[];
  preferred_locations: string[];
  work_modes: string[];
  opportunity_types?: ("job" | "internship" | string)[];
  salary_expectation: string;
  excluded_keywords: string[];
  resume_filename: string;
  resume_text: string;
  memory_notes: string;
  updated_at: string;
  parsed_chars?: number;
}

export interface WatchlistSource {
  id: number;
  company_name: string;
  ats_type: string;
  board_slug_or_url: string;
  enabled: boolean;
  last_fetched_at: string | null;
  last_error: string;
  created_at: string;
}

export interface HuntRun {
  id: string;
  trigger_type?: string;
  status: "running" | "completed" | "partial" | "failed" | string;
  current_step?: string;
  jobs_found: number;
  jobs_new: number;
  duplicates_skipped: number;
  ask_me_created: number;
  source_counts?: Record<string, number>; // v7 Gazette: jobs per source in this hunt
  warnings?: string[];
  error?: string;
  started_at?: string;
  finished_at?: string | null;
  created_at?: string;
}

export interface JobOut {
  id: string;
  title: string;
  normalized_role: string;
  company: string;
  location: string;
  work_mode: "Remote" | "Hybrid" | "Onsite" | "Unknown" | string;
  experience_min: number | null;
  experience_max: number | null;
  seniority: string;
  salary_display: string;
  opportunity_type?: "job" | "internship" | string;
  applicants_count?: number | null;
  applicants_display?: string;
  source: string;
  source_layer: string;
  apply_url: string;
  description_clean: string;
  core_skills: string[];
  red_flags: string[];
  match_score: number;
  match_summary: string;
  triage_bucket: "priority" | "normal" | "low" | "ask_user" | string;
  status: "new" | "saved" | "applied" | "dismissed";
  hunt_run_id: string | null;
  posted_at: string | null;
  scraped_at: string;
  classified_at: string | null;
  has_draft: boolean;
  has_tailored_resume?: boolean;
  // v6 Scam shield
  scam_risk?: ScamRisk;
  scam_flags?: string[];
  fit_score?: number | null; // v6 ats: quick Job Fit 0-100 (null until computed)
  /** v6.1.0: where match_score came from; 'heuristic' = keyword estimate (AI scoring failed or was skipped) */
  score_source?: "llm" | "heuristic" | "";
  ghost_risk?: "none" | "maybe" | "likely"; // v7 Ghost-job signals
  ghost_flags?: string[];
}

// v6 India
export type ScamRisk = "none" | "caution" | "high";

export interface ScamCheckResult {
  job_id: string;
  scam_risk: ScamRisk;
  scam_flags: string[];
  note: string;
}

export interface LocationPresetOut {
  id: string;
  label: string;
  expands_to: string[];
}

export interface TailoredResume {
  id: string;
  job_id: string;
  agent_id: string;
  target_role: string;
  tailored_summary: string;
  tailored_resume_markdown: string;
  key_changes: string[];
  matched_jd_keywords: string[];
  honest_gaps: string[];
  pa_advice: string;
  created_at: string;
  updated_at: string;
}

export interface JobDraft {
  id: string;
  job_id: string;
  agent_id: string;
  verdict: string;
  matching_strengths: string[];
  missing_gaps: string[];
  talking_points: string[];
  cover_letter: string;
  cold_email_subject: string;
  cold_email_body: string;
  linkedin_dm: string;
  created_at: string;
  updated_at: string;
}

export interface JobDetail extends JobOut {
  description_raw: string;
  draft: JobDraft | null;
  tailored_resume?: TailoredResume | null;
}

export interface AskMeItem {
  id: string;
  job_id: string;
  agent_id: string;
  title: string;
  question: string;
  recommendation: string;
  status: "pending" | "approved" | "saved" | "dismissed" | string;
  created_at: string;
  resolved_at: string | null;
  job: JobOut | null;
}

export interface AskMeResponse {
  items: AskMeItem[];
  counts: {
    today: number;
    h24: number;
    h48: number;
    d7: number;
    all: number;
  };
}

export interface ChatMessage {
  id: string;
  sender?: "user" | "pa_sir" | "vidhayak_ji" | string;
  role?: "user" | "assistant" | string;
  agent_id?: "pa_sir" | "vidhayak_ji" | string | null;
  target_agent_id?: "pa_sir" | "vidhayak_ji" | string | null;
  content: string;
  job_id?: string | null;
  cited_job_ids?: string[];
  cited_jobs?: JobOut[];
  created_at: string;
}

export interface ChatSendResponse {
  user_message: ChatMessage;
  agent_message: ChatMessage;
  cited_jobs: JobOut[];
}

export interface AutomationTaskStatus {
  task_name: string;
  registered: boolean;
  next_run_time: string;
  last_run_time: string;
  state: string;
  script_path: string;
}

export interface WindowsStartupStatus {
  supported: boolean;
  run_key_present: boolean;
  task_manager_disabled: boolean;
  effective_enabled: boolean;
  command: string;
}

export interface BackgroundAutomationStatus {
  run_in_background: boolean;
  start_on_boot: boolean;
  auto_hunt_enabled: boolean;
  schedule_time: string;
  last_auto_hunt_date: string;
  startup: WindowsStartupStatus;
}

export interface HealthResponse {
  ok: boolean;
  app: string;
  version: string;
  db_path: string;
  agents_count: number;
}

export interface JobsListResponse {
  items: JobOut[];
  total: number;
}

export interface AuthUser {
  id: string;
  email: string;
  full_name: string;
  auth_provider: "email" | "google" | string;
  avatar_url: string;
  onboarding_completed: boolean;
  created_at: string;
  last_login_at: string | null;
}

export interface AuthMeResponse {
  authenticated: boolean;
  user: AuthUser | null;
  google_oauth_configured: boolean;
  suggested_google_email: string;
}

export interface AuthActionResponse {
  authenticated: boolean;
  user: AuthUser;
}
