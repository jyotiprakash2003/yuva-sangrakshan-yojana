// v7: Applications register (File Movement), Morning Gazette, ghost-job signals, kill switches

export type AppStage =
  | "applied"
  | "replied"
  | "assessment"
  | "interview"
  | "offer"
  | "accepted"
  | "rejected"
  | "ghosted"
  | "withdrawn"
  | "scam";

export type Desk = "applied" | "replied" | "interview" | "offer" | "closed";

export type CheckinAnswer = "not_yet" | "replied" | "assessment" | "interview" | "offer" | "rejected" | "withdrawn";

export type ApplyChannel = "company_site" | "linkedin_easy" | "naukri" | "referral" | "email" | "campus" | "other";

export type GhostRisk = "none" | "maybe" | "likely";

export interface AppEvent {
  id: string;
  stage: AppStage;
  occurred_at: string;
  source: "user" | "auto" | "mcp";
  note: string;
}

export interface Application {
  job_id: string;
  title: string;
  company: string;
  location: string;
  apply_url: string;
  match_score: number;
  fit_score: number | null;
  scam_risk: string;
  ghost_risk: GhostRisk;
  stage: AppStage | null;
  desk: Desk;
  applied_at: string | null;
  stage_since: string | null;
  days_in_stage: number | null;
  days_since_applied: number | null;
  days_to_first_reply: number | null;
  applied_via: ApplyChannel | "";
  resume_version_id: string | null;
  fit_score_at_apply: number | null;
  next_checkin_at: string | null;
  checkin_due: boolean;
  has_follow_up: boolean;
  question?: string;
  events?: AppEvent[];
  follow_up?: { subject: string; body: string; created_at: string } | null;
}

export interface ApplicationStats {
  applied_total: number;
  replied: number;
  interviews: number;
  offers: number;
  reply_rate: number;
  median_days_to_reply: number | null;
  by_desk: Record<Desk, number>;
  by_stage: Partial<Record<AppStage, number>>;
  by_channel: Record<string, { applied: number; replied: number }>;
  best_channel: ApplyChannel | null;
  checkins_due: number;
}

export interface GazetteFile {
  job_id: string;
  title: string;
  company: string;
  stage: AppStage;
  days_in_stage: number | null;
  checkin_due: boolean;
}

export interface GazetteData {
  scams_today: number;
  ghosts_today: number;
  untriaged_today: number;
  pending_files: GazetteFile[];
  lokpal_notice: { job_id: string; title: string; company: string; kind: "scam" | "ghost"; reason: string } | null;
}

export interface RemoteFeatures {
  share_cards: boolean;
  ghost_signals: boolean;
  checkin_notifications: boolean;
}

export const STAGE_LABEL: Record<AppStage, string> = {
  applied: "Applied",
  replied: "Replied",
  assessment: "Test / assignment",
  interview: "Interview",
  offer: "Offer",
  accepted: "Accepted",
  rejected: "Rejected",
  ghosted: "No reply",
  withdrawn: "Withdrawn",
  scam: "Scam",
};

export const DESK_LABEL: Record<Desk, string> = {
  applied: "Applied",
  replied: "Replied",
  interview: "Test / Interview",
  offer: "Offer",
  closed: "Closed",
};

export const CHANNEL_LABEL: Record<ApplyChannel, string> = {
  company_site: "Company website",
  linkedin_easy: "LinkedIn Easy Apply",
  naukri: "Naukri",
  referral: "Referral",
  email: "Email",
  campus: "Campus / college",
  other: "Other",
};
