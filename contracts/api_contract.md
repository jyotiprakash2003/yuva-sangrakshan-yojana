# API & SSE Contract — Yuva Sangrakshan Yojana

Base URL (direct backend): `http://127.0.0.1:8000`
Frontend proxy: `/api/*` -> `http://127.0.0.1:8000/api/*`

## Error Envelope
All non-2xx errors return JSON:
```json
{ "detail": "Human-readable error message" }
```

## 1. Health & Live Events
### `GET /api/health`
Response `200 OK`:
```json
{
  "ok": true,
  "app": "Yuva Sangrakshan Yojana",
  "version": "1.0.0",
  "db_path": ".../backend/data/ysy.db",
  "agents_count": 3
}
```

### `GET /api/events` (SSE `text/event-stream`)
Initial event on connect: `event: heartbeat`, `data: {"ts":"...","connected":true}`
Live events broadcast:
- `event: agent_status` -> `{"agent_id":"vidhayak_ji","status":"working|sleeping|attention|error","current_task":"...","last_error":"...","cli_provider":"antigravity","model_id":"..."}`
- `event: hunt_progress` -> `{"run_id":"...","status":"running|completed|partial|failed","current_step":"scraping|deduplicating|classifying|ready","jobs_found":42,"jobs_new":12,"duplicates_skipped":30,"ask_me_created":3,"warnings":[]}`
- `event: tokens_updated` -> `{"agent_id":"...","total_tokens":1234,"today_tokens":1234}`
- `event: ask_me_created` -> `{"count":3,"pending_total":5}`
- `event: heartbeat` -> `{"ts":"..."}`

## 2. Dashboard Summary
### `GET /api/dashboard/summary`
Response `200 OK`:
```json
{
  "agents": [ /* AgentOut[] */ ],
  "tokens": {
    "today": 0,
    "five_hours": 0,
    "this_week": 0,
    "per_minute": 0.0,
    "active_now_count": 0,
    "per_agent": {
      "vidhayak_ji": 0,
      "collector_sahab": 0,
      "pa_sir": 0
    },
    "timeline_cells": [ /* 30 items: {"minute_label":"21:00","tokens":0,"agent_id":null} */ ]
  },
  "latest_hunt": { /* HuntRunOut | null */ },
  "counts": {
    "jobs_total": 0,
    "jobs_today": 0,
    "jobs_saved": 0,
    "ask_me_pending": 0
  },
  "harness": {
    "antigravity_ready": true,
    "claude_code_ready": true
  },
  "profile_configured": false
}
```

## 3. Agents & Model Harness
### `GET /api/agents` -> `AgentOut[]`
`AgentOut`:
```json
{
  "id": "vidhayak_ji",
  "display_name": "Vidhayak Ji",
  "role": "Manager & Orchestrator",
  "role_badge": "orchestrator",
  "avatar_path": "/avatars/vidhayak-ji.png",
  "cli_provider": "antigravity",
  "model_id": "gemini-4-carbon-high",
  "status": "sleeping",
  "current_task": "",
  "last_error": "",
  "last_active_at": null,
  "updated_at": "..."
}
```

### `PATCH /api/agents/{agent_id}`
Request:
```json
{
  "cli_provider": "antigravity | claude_code",
  "model_id": "gemini-4-carbon-high"
}
```
Response: `AgentOut`

### `POST /api/agents/{agent_id}/ping`
Runs a lightweight 1-sentence ping via the agent's configured CLI provider + model.
Response `200 OK`:
```json
{
  "ok": true,
  "agent_id": "pa_sir",
  "cli_provider": "antigravity",
  "model_id": "gemini-4-neon-medium",
  "reply": "Ready in the office.",
  "latency_ms": 1420,
  "input_tokens": 12,
  "output_tokens": 6,
  "total_tokens": 18,
  "estimated": false,
  "error": ""
}
```

### `GET /api/harness/status?refresh=false`
Response `200 OK`:
```json
{
  "antigravity": {
    "provider": "antigravity",
    "installed": true,
    "binary_path": "C:\\Users\\...\\agy.exe",
    "version": "1.5.25",
    "models": [
      {"id": "gemini-4-neon-medium", "display_name": "Gemini 4 Neon (Medium)"}
    ],
    "error": ""
  },
  "claude_code": {
    "provider": "claude_code",
    "installed": true,
    "binary_path": "C:\\Users\\...\\claude.exe",
    "version": "2.1.332 (Claude Code)",
    "models": [
      {"id": "sonnet", "display_name": "Claude Sonnet (alias)"},
      {"id": "opus", "display_name": "Claude Opus (alias)"},
      {"id": "haiku", "display_name": "Claude Haiku (alias)"}
    ],
    "error": ""
  }
}
```

## 4. Settings
### `GET /api/settings` -> `Record<string, string>` (returns `schedule_time`, `default_hours_old`, `vidhayak_review_mode`, `cli_timeout_sec`, `agy_binary_path`, `claude_binary_path`)
### `PATCH /api/settings` -> Request: `Record<string, string>`, Response: updated `Record<string, string>`

## 5. Profile, Resume & Watchlist
### `GET /api/profile`
Response:
```json
{
  "id": 1,
  "full_name": "Director",
  "email": "",
  "years_experience": 0,
  "target_roles": ["Software Engineer"],
  "industry": "",
  "core_skills": ["Python"],
  "preferred_locations": ["Remote"],
  "work_modes": ["Remote", "Hybrid", "Onsite"],
  "salary_expectation": "",
  "excluded_keywords": ["unpaid", "commission only"],
  "resume_filename": "",
  "resume_text": "",
  "memory_notes": "",
  "updated_at": "..."
}
```

### `PUT /api/profile` -> Accepts partial or full profile fields above, returns updated profile.

### `POST /api/profile/resume` (multipart `file` upload: `.pdf`, `.docx`, `.txt`, `.md`)
Parses text cleanly, stores `resume_filename` & `resume_text` in `user_profile`, returns updated profile plus `{"parsed_chars": 1234}`.

### `GET /api/watchlist` -> `WatchlistSourceOut[]`
`WatchlistSourceOut`:
```json
{
  "id": 1,
  "company_name": "Stripe",
  "ats_type": "greenhouse",
  "board_slug_or_url": "stripe",
  "enabled": true,
  "last_fetched_at": null,
  "last_error": "",
  "created_at": "..."
}
```
### `POST /api/watchlist` -> Request `{company_name, ats_type, board_slug_or_url, enabled?}` -> `201` `WatchlistSourceOut`
### `PATCH /api/watchlist/{id}` -> Request `{company_name?, ats_type?, board_slug_or_url?, enabled?}` -> `WatchlistSourceOut`
### `DELETE /api/watchlist/{id}` -> `{"ok": true}`

## 6. Morning Hunt Pipeline
### `POST /api/hunt/run`
Request (optional JSON body):
```json
{
  "trigger_type": "manual",
  "hours_old": 24,
  "skip_jobspy": false,
  "skip_llm": false,
  "max_jobs_per_source": 30
}
```
(When invoked via UI "Run Morning Hunt", starts background task and returns `202 Accepted` or `200 OK` with `HuntRunOut` `{id, status: "running", ...}`. Also support query/body `"sync": true` for deterministic synchronous test runs!)

### `GET /api/hunt/runs` -> `HuntRunOut[]`
### `GET /api/hunt/runs/{run_id}` -> `HuntRunOut`

## 7. Jobs Ledger & PA Sir Drawer
### `GET /api/jobs`
Query params:
- `q` (search title, company, skills, summary)
- `work_mode` (`All` | `Remote` | `Hybrid` | `Onsite` | `Unknown`)
- `exp_bucket` (`all` | `0-1` | `1-3` | `3-5` | `5+`)
- `min_score` (int 0..100)
- `source` (exact or partial, e.g. `greenhouse`, `linkedin`, `All`)
- `window` (`today` | `24h` | `48h` | `7d` | `all`)
- `status` (`all` | `new` | `saved` | `applied` | `dismissed`)
- `triage_bucket` (`all` | `priority` | `normal` | `low` | `ask_user`)
- `limit` (default 100), `offset` (default 0)

Response:
```json
{
  "items": [ /* JobOut[] */ ],
  "total": 42
}
```
`JobOut`:
```json
{
  "id": "...",
  "title": "...",
  "normalized_role": "...",
  "company": "...",
  "location": "...",
  "work_mode": "Remote",
  "experience_min": 1.0,
  "experience_max": 3.0,
  "seniority": "Mid",
  "salary_display": "...",
  "source": "greenhouse",
  "source_layer": "ats",
  "apply_url": "https://...",
  "description_clean": "...",
  "core_skills": ["Python", "FastAPI"],
  "red_flags": [],
  "match_score": 88,
  "match_summary": "...",
  "triage_bucket": "priority",
  "status": "new",
  "hunt_run_id": "...",
  "posted_at": "...",
  "scraped_at": "...",
  "classified_at": "...",
  "has_draft": false
}
```

### `GET /api/jobs/{job_id}` -> `JobDetailOut` (all `JobOut` fields + `description_raw` + `draft: JobDraftOut | null`)
### `PATCH /api/jobs/{job_id}` -> Request `{status: "new|saved|applied|dismissed"}` -> `JobOut`
### `POST /api/jobs/{job_id}/pa-sir`
Request (optional): `{"custom_instruction": ""}`
Invokes PA Sir via `HarnessManager` with `pa_sir_draft.schema.json`, saves to `job_drafts`, returns `JobDraftOut`:
```json
{
  "id": "...",
  "job_id": "...",
  "agent_id": "pa_sir",
  "verdict": "Strong Match",
  "matching_strengths": ["..."],
  "missing_gaps": ["..."],
  "talking_points": ["..."],
  "cover_letter": "...",
  "cold_email_subject": "...",
  "cold_email_body": "...",
  "linkedin_dm": "...",
  "created_at": "...",
  "updated_at": "..."
}
```

## 8. Ask Me Inbox (Vidhayak Ji Escalations)
### `GET /api/ask-me?window=all&status=pending`
Response:
```json
{
  "items": [
    {
      "id": "...",
      "job_id": "...",
      "agent_id": "vidhayak_ji",
      "title": "...",
      "question": "...",
      "recommendation": "...",
      "status": "pending",
      "created_at": "...",
      "resolved_at": null,
      "job": { /* JobOut summary */ }
    }
  ],
  "counts": { "today": 0, "h24": 0, "h48": 0, "d7": 0, "all": 0 }
}
```
### `PATCH /api/ask-me/{item_id}` -> Request `{action: "approve|save|dismiss"}` -> updates `ask_me_items.status` and `jobs.status` (`save`/`approve` -> `saved`, `dismiss` -> `dismissed`).

## 9. Bottom Command Bar Chat
### `GET /api/chat/messages?limit=50` -> `ChatMessageOut[]`
### `POST /api/chat/send`
Request: `{"target_agent_id": "pa_sir" | "vidhayak_ji", "message": "...", "job_id": null}`
Response:
```json
{
  "user_message": { /* ChatMessageOut */ },
  "agent_message": { /* ChatMessageOut */ },
  "cited_jobs": [ /* JobOut[] */ ]
}
```

## 10. Automations (Windows 8:00 AM Task Scheduler)
### `GET /api/automations/task-status`
Response: `{"task_name":"YuvaSangrakshanYojana_8AM_Hunt","registered":false,"next_run_time":"","last_run_time":"","state":"Not Registered","script_path":"..."}`
### `POST /api/automations/register-task`
Request: `{"schedule_time": "08:00"}` -> Executes `powershell.exe -ExecutionPolicy Bypass -File scripts/register_8am_task.ps1` and returns updated status.
