PRAGMA journal_mode = WAL;
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS agents (
    id TEXT PRIMARY KEY,
    display_name TEXT NOT NULL,
    role TEXT NOT NULL,
    role_badge TEXT NOT NULL,
    avatar_path TEXT NOT NULL,
    cli_provider TEXT NOT NULL CHECK (cli_provider IN ('antigravity', 'claude_code', 'gemini_api', 'openai_api', 'anthropic_api')),
    model_id TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'sleeping' CHECK (status IN ('sleeping', 'working', 'attention', 'error')),
    current_task TEXT NOT NULL DEFAULT '',
    last_error TEXT NOT NULL DEFAULT '',
    last_active_at TEXT,
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS user_profile (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    full_name TEXT NOT NULL DEFAULT '',
    email TEXT NOT NULL DEFAULT '',
    years_experience REAL NOT NULL DEFAULT 0,
    target_roles_json TEXT NOT NULL DEFAULT '[]',
    industry TEXT NOT NULL DEFAULT '',
    core_skills_json TEXT NOT NULL DEFAULT '[]',
    preferred_locations_json TEXT NOT NULL DEFAULT '[]',
    work_modes_json TEXT NOT NULL DEFAULT '["Remote", "Hybrid", "Onsite"]',
    opportunity_types_json TEXT NOT NULL DEFAULT '["job", "internship"]',
    salary_expectation TEXT NOT NULL DEFAULT '',
    excluded_keywords_json TEXT NOT NULL DEFAULT '["unpaid", "commission only"]',
    resume_filename TEXT NOT NULL DEFAULT '',
    resume_text TEXT NOT NULL DEFAULT '',
    memory_notes TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS watchlist_sources (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    company_name TEXT NOT NULL,
    ats_type TEXT NOT NULL CHECK (ats_type IN ('greenhouse', 'lever', 'ashby', 'rss', 'remotive', 'arbeitnow')),
    board_slug_or_url TEXT NOT NULL,
    enabled INTEGER NOT NULL DEFAULT 1,
    last_fetched_at TEXT,
    last_error TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(ats_type, board_slug_or_url)
);

CREATE TABLE IF NOT EXISTS hunt_runs (
    id TEXT PRIMARY KEY,
    trigger_type TEXT NOT NULL DEFAULT 'manual' CHECK (trigger_type IN ('manual', 'scheduled_8am', 'smoke_test')),
    status TEXT NOT NULL DEFAULT 'running' CHECK (status IN ('running', 'completed', 'partial', 'failed')),
    current_step TEXT NOT NULL DEFAULT 'initializing',
    hours_old INTEGER NOT NULL DEFAULT 24,
    jobs_found INTEGER NOT NULL DEFAULT 0,
    jobs_new INTEGER NOT NULL DEFAULT 0,
    duplicates_skipped INTEGER NOT NULL DEFAULT 0,
    ask_me_created INTEGER NOT NULL DEFAULT 0,
    source_counts_json TEXT NOT NULL DEFAULT '{}',
    warnings_json TEXT NOT NULL DEFAULT '[]',
    error_message TEXT NOT NULL DEFAULT '',
    started_at TEXT NOT NULL DEFAULT (datetime('now')),
    finished_at TEXT
);

CREATE TABLE IF NOT EXISTS jobs (
    id TEXT PRIMARY KEY,
    dedupe_hash TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    normalized_role TEXT NOT NULL DEFAULT '',
    company TEXT NOT NULL,
    location TEXT NOT NULL DEFAULT '',
    work_mode TEXT NOT NULL DEFAULT 'Unknown' CHECK (work_mode IN ('Remote', 'Hybrid', 'Onsite', 'Unknown')),
    experience_min REAL,
    experience_max REAL,
    seniority TEXT NOT NULL DEFAULT 'Unknown',
    salary_display TEXT NOT NULL DEFAULT '',
    opportunity_type TEXT NOT NULL DEFAULT 'job',
    applicants_count INTEGER,
    applicants_display TEXT NOT NULL DEFAULT '',
    source TEXT NOT NULL,
    source_layer TEXT NOT NULL DEFAULT 'ats',
    apply_url TEXT NOT NULL,
    description_raw TEXT NOT NULL DEFAULT '',
    description_clean TEXT NOT NULL DEFAULT '',
    core_skills_json TEXT NOT NULL DEFAULT '[]',
    red_flags_json TEXT NOT NULL DEFAULT '[]',
    match_score INTEGER NOT NULL DEFAULT 0,
    match_summary TEXT NOT NULL DEFAULT '',
    triage_bucket TEXT NOT NULL DEFAULT 'normal' CHECK (triage_bucket IN ('priority', 'normal', 'low', 'ask_user')),
    status TEXT NOT NULL DEFAULT 'new' CHECK (status IN ('new', 'saved', 'applied', 'dismissed')),
    hunt_run_id TEXT REFERENCES hunt_runs(id) ON DELETE SET NULL,
    posted_at TEXT,
    scraped_at TEXT NOT NULL DEFAULT (datetime('now')),
    classified_at TEXT,
    fit_score INTEGER, -- v6 ats: quick 0-100 keyword Job Fit (no LLM), NULL until computed
    score_source TEXT NOT NULL DEFAULT '' -- v6.1.0: 'llm' | 'heuristic' ('' = scored before v6.1.0)
);

CREATE TABLE IF NOT EXISTS ask_me_items (
    id TEXT PRIMARY KEY,
    job_id TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    agent_id TEXT NOT NULL DEFAULT 'vidhayak_ji' REFERENCES agents(id),
    title TEXT NOT NULL,
    question TEXT NOT NULL,
    recommendation TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'approved', 'saved', 'dismissed')),
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    resolved_at TEXT
);

CREATE TABLE IF NOT EXISTS job_drafts (
    id TEXT PRIMARY KEY,
    job_id TEXT NOT NULL UNIQUE REFERENCES jobs(id) ON DELETE CASCADE,
    agent_id TEXT NOT NULL DEFAULT 'pa_sir' REFERENCES agents(id),
    verdict TEXT NOT NULL DEFAULT 'Stretch',
    matching_strengths_json TEXT NOT NULL DEFAULT '[]',
    missing_gaps_json TEXT NOT NULL DEFAULT '[]',
    talking_points_json TEXT NOT NULL DEFAULT '[]',
    cover_letter TEXT NOT NULL DEFAULT '',
    cold_email_subject TEXT NOT NULL DEFAULT '',
    cold_email_body TEXT NOT NULL DEFAULT '',
    linkedin_dm TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS tailored_resumes (
    id TEXT PRIMARY KEY,
    job_id TEXT NOT NULL UNIQUE REFERENCES jobs(id) ON DELETE CASCADE,
    agent_id TEXT NOT NULL DEFAULT 'pa_sir' REFERENCES agents(id),
    target_role TEXT NOT NULL DEFAULT '',
    tailored_summary TEXT NOT NULL DEFAULT '',
    tailored_resume_markdown TEXT NOT NULL DEFAULT '',
    key_changes_json TEXT NOT NULL DEFAULT '[]',
    matched_jd_keywords_json TEXT NOT NULL DEFAULT '[]',
    honest_gaps_json TEXT NOT NULL DEFAULT '[]',
    pa_advice TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS agent_runs (
    id TEXT PRIMARY KEY,
    agent_id TEXT NOT NULL REFERENCES agents(id),
    cli_provider TEXT NOT NULL,
    model_id TEXT NOT NULL,
    task_label TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('success', 'error', 'timeout')),
    input_tokens INTEGER NOT NULL DEFAULT 0,
    output_tokens INTEGER NOT NULL DEFAULT 0,
    total_tokens INTEGER NOT NULL DEFAULT 0,
    estimated INTEGER NOT NULL DEFAULT 0,
    duration_ms INTEGER NOT NULL DEFAULT 0,
    error_message TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS chat_messages (
    id TEXT PRIMARY KEY,
    target_agent_id TEXT NOT NULL DEFAULT 'pa_sir' REFERENCES agents(id),
    sender TEXT NOT NULL CHECK (sender IN ('user', 'agent')),
    content TEXT NOT NULL,
    cited_job_ids_json TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS app_settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS auth_users (
    id TEXT PRIMARY KEY,
    email TEXT NOT NULL UNIQUE,
    full_name TEXT NOT NULL DEFAULT '',
    password_hash TEXT NOT NULL DEFAULT '',
    auth_provider TEXT NOT NULL CHECK (auth_provider IN ('email', 'google')),
    avatar_url TEXT NOT NULL DEFAULT '',
    onboarding_completed INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    last_login_at TEXT
);

CREATE TABLE IF NOT EXISTS auth_sessions (
    token TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES auth_users(id) ON DELETE CASCADE,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    expires_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_jobs_scraped_at ON jobs(scraped_at DESC);
CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status);
CREATE INDEX IF NOT EXISTS idx_jobs_score ON jobs(match_score DESC);
CREATE INDEX IF NOT EXISTS idx_ask_me_status ON ask_me_items(status, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_agent_runs_created ON agent_runs(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_auth_sessions_user ON auth_sessions(user_id);

-- v6 ats: ATS Readiness cache (one row: latest resume) and LLM-extracted job requirements (deep Job Fit)
CREATE TABLE IF NOT EXISTS ats_readiness (
    cache_key TEXT PRIMARY KEY,
    resume_hash TEXT NOT NULL,
    score INTEGER NOT NULL,
    result_json TEXT NOT NULL,
    computed_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS ats_job_requirements (
    job_id TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    jd_hash TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT 'llm',
    requirements_json TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    PRIMARY KEY (job_id, jd_hash)
);
-- (idx_jobs_fit_score is created in init_db after the fit_score column migration)

INSERT OR IGNORE INTO agents (id, display_name, role, role_badge, avatar_path, cli_provider, model_id, status) VALUES
('vidhayak_ji', 'Vidhayak Ji', 'Manager & Orchestrator', 'orchestrator', '/avatars/vidhayak-ji.png', 'antigravity', 'gemini-4-neon-medium', 'sleeping'),
('collector_sahab', 'Collector Sahab', 'Field Officer & Scraper', 'scraper', '/avatars/collector-sahab.png', 'antigravity', 'gemini-4-carbon-low', 'sleeping'),
('pa_sir', 'PA Sir', 'Personal Assistant', 'assistant', '/avatars/pa-sir.png', 'antigravity', 'gemini-4-neon-medium', 'sleeping');

INSERT OR IGNORE INTO user_profile (id, full_name, target_roles_json, core_skills_json, preferred_locations_json, work_modes_json, excluded_keywords_json) VALUES
(1, '', '[]', '[]', '["Bengaluru", "Remote", "India"]', '["Remote", "Hybrid", "Onsite"]', '["unpaid", "commission only"]');

INSERT OR IGNORE INTO watchlist_sources (company_name, ats_type, board_slug_or_url, enabled) VALUES
('Stripe', 'greenhouse', 'stripe', 1),
('Figma', 'greenhouse', 'figma', 1),
('Airbnb', 'greenhouse', 'airbnb', 1),
('Linear', 'ashby', 'linear', 1),
('Notion', 'ashby', 'notion', 1),
('We Work Remotely', 'rss', 'https://weworkremotely.com/remote-jobs.rss', 1),
('Remotive Remote Jobs', 'remotive', 'https://remotive.com/api/remote-jobs?limit=25', 1);

-- v6 Scam shield (india worker): columns are added by init_db() migrations so existing databases upgrade:
--   jobs.scam_risk TEXT NOT NULL DEFAULT 'none'      -- 'none' | 'caution' | 'high'
--   jobs.scam_flags_json TEXT NOT NULL DEFAULT '[]'  -- short human-readable reasons
--   INDEX idx_jobs_scam_risk ON jobs(scam_risk)
-- v6 India watchlist: Indian employers on Greenhouse/Lever boards are appended once per database by
--   app/scrapers/india_watchlist.py (INSERT OR IGNORE, so no duplicates and a removed row is not re-added).

INSERT OR IGNORE INTO app_settings (key, value) VALUES
('schedule_time', '08:00'),
('default_hours_old', '24'),
('vidhayak_review_mode', 'true'),
('cli_timeout_sec', '180'),
('agy_binary_path', ''),
('claude_binary_path', ''),
('run_in_background', 'true'),
('start_on_boot', 'true'),
('auto_hunt_enabled', 'true'),
('last_auto_hunt_date', ''),
('walkthrough_completed', 'false');

-- v7 Applications register ("File Movement"): what happened after Apply.
-- jobs.status stays 'applied' for every stage from 'applied' on; the current stage is the latest event.
CREATE TABLE IF NOT EXISTS application_events (
    id TEXT PRIMARY KEY,
    job_id TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    stage TEXT NOT NULL CHECK (stage IN (
        'applied', 'replied', 'assessment', 'interview', 'offer', 'accepted',
        'rejected', 'ghosted', 'withdrawn', 'scam')),
    occurred_at TEXT NOT NULL DEFAULT (datetime('now')),
    source TEXT NOT NULL DEFAULT 'user' CHECK (source IN ('user', 'auto', 'mcp')),
    note TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_app_events_job ON application_events(job_id, occurred_at);

CREATE TABLE IF NOT EXISTS application_meta (
    job_id TEXT PRIMARY KEY REFERENCES jobs(id) ON DELETE CASCADE,
    applied_via TEXT NOT NULL DEFAULT '',   -- company_site | linkedin_easy | naukri | referral | email | campus | other
    resume_version_id TEXT,                 -- tailored_resumes.id that was sent; NULL = base resume
    fit_score_at_apply INTEGER,
    next_checkin_at TEXT,                   -- UTC 'YYYY-MM-DD HH:MM:SS'; NULL = no check-in due
    checkin_step INTEGER NOT NULL DEFAULT 0,
    follow_up_subject TEXT NOT NULL DEFAULT '',
    follow_up_body TEXT NOT NULL DEFAULT '',
    follow_up_created_at TEXT,
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);
-- v7 Ghost-job signals: columns added by init_db() migrations:
--   jobs.posting_key TEXT        -- sha256(company|title|city), no URL, so reposts share a key
--   jobs.ghost_risk TEXT NOT NULL DEFAULT 'none'   -- 'none' | 'maybe' | 'likely'
--   jobs.ghost_flags_json TEXT NOT NULL DEFAULT '[]'
