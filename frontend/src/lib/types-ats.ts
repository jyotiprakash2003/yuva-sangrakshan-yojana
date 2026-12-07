// v6 ATS: types for ATS Readiness, Job Fit and Paste any job.
import type { JobOut } from "./types";

export interface AtsCheck {
  id: string;
  label: string;
  /** null when the check could not run (e.g. layout checks without the original file). */
  passed: boolean | null;
  status: "pass" | "partial" | "fail" | "not_checked";
  points: number;
  max_points: number;
  detail: string;
  tip: string;
}

export interface AtsCategory {
  key: "parseability" | "structure" | "content" | "completeness" | string;
  label: string;
  score: number;
  max: number;
  checks: AtsCheck[];
}

export interface AtsReadiness {
  score: number;
  breakdown: AtsCategory[];
  tips: string[];
  ats_view_text: string;
  resume_hash: string;
  computed_at: string;
  keyword_stuffing?: boolean;
  source_file?: string;
  layout?: { file_type: string; page_count: number | null; notes: string[] };
}

export interface FitBreakdownItem {
  key: string;
  label: string;
  score: number;
  max: number;
  detail?: string;
}

export interface MissingKeyword {
  keyword: string;
  importance: "must" | "nice";
  tip: string;
}

export interface JobFit {
  job_id: string;
  score: number;
  breakdown: FitBreakdownItem[];
  matched_keywords: string[];
  missing_keywords: MissingKeyword[];
  tips: string[];
  computed_at: string;
  deep: boolean;
  quick_score?: number;
  /** Fit of the saved tailored resume for this job (null if none). */
  tailored_score?: number | null;
  warning?: string;
}

export interface PasteJobRequest {
  url?: string;
  text?: string;
  title?: string;
  company?: string;
  location?: string;
}

export type PastedJob = JobOut & { fit_score: number | null; duplicate?: boolean };
