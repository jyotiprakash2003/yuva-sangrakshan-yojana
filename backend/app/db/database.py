"""SQLite database connection, initialization, and helper queries."""

from __future__ import annotations

import hashlib
import hmac
import json
import re
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Any

from app.config import DATA_DIR, DB_PATH, SCHEMA_SQL_PATH

_SQLITE_TS_RE = re.compile(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}(?:\.\d+)?$")


def _utc_now_str() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def local_midnight_utc_str() -> str:
    """Return local midnight converted to UTC formatted for SQLite datetime comparisons."""
    local_midnight = datetime.now().astimezone().replace(hour=0, minute=0, second=0, microsecond=0)
    return local_midnight.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def normalize_utc_ts(val: Any) -> Any:
    """Convert SQLite UTC 'YYYY-MM-DD HH:MM:SS' strings to ISO-8601 'YYYY-MM-DDTHH:MM:SSZ'."""
    if not isinstance(val, str):
        return val
    s = val.strip()
    if not s:
        return val
    if _SQLITE_TS_RE.match(s):
        return s.replace(" ", "T", 1) + "Z"
    return val


def _safe_json_loads(raw: str | None, fallback: Any) -> Any:
    if not raw:
        return fallback
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        return fallback


def get_connection() -> sqlite3.Connection:
    """Return a configured SQLite connection with foreign keys and busy timeout enabled."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH), timeout=30.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA busy_timeout = 30000;")
    return conn


def get_or_create_service_token() -> str:
    """Return the local service token from app_settings, generating one if missing."""
    existing = get_setting("local_service_token", "").strip()
    if existing:
        return existing
    token = secrets.token_urlsafe(32)
    set_setting("local_service_token", token)
    return token


def init_db() -> None:
    """Create DB directory and idempotently execute contracts/db_schema.sql."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    schema_sql = SCHEMA_SQL_PATH.read_text(encoding="utf-8")
    conn = get_connection()
    try:
        # Migrate legacy 2-provider agents table CHECK constraint if needed
        tbl_row = conn.execute(
            "SELECT sql FROM sqlite_master WHERE type='table' AND name='agents'"
        ).fetchone()
        if tbl_row and "gemini_api" not in (tbl_row["sql"] or ""):
            conn.executescript(
                """
                PRAGMA foreign_keys = OFF;
                ALTER TABLE agents RENAME TO _agents_old;
                CREATE TABLE agents (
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
                INSERT INTO agents SELECT * FROM _agents_old;
                DROP TABLE _agents_old;
                PRAGMA foreign_keys = ON;
                """
            )
        conn.executescript(schema_sql)
        # Idempotent v3 column migrations for existing v1/v2 user databases
        prof_cols = {r["name"] for r in conn.execute("PRAGMA table_info(user_profile)").fetchall()}
        if "opportunity_types_json" not in prof_cols:
            conn.execute(
                "ALTER TABLE user_profile ADD COLUMN opportunity_types_json TEXT NOT NULL DEFAULT '[\"job\", \"internship\"]'"
            )
        # v6.0.1: industry / field of work (steers related job titles for the search)
        if "industry" not in prof_cols:
            conn.execute("ALTER TABLE user_profile ADD COLUMN industry TEXT NOT NULL DEFAULT ''")
        job_cols = {r["name"] for r in conn.execute("PRAGMA table_info(jobs)").fetchall()}
        if "opportunity_type" not in job_cols:
            conn.execute(
                "ALTER TABLE jobs ADD COLUMN opportunity_type TEXT NOT NULL DEFAULT 'job'"
            )
        if "applicants_count" not in job_cols:
            conn.execute("ALTER TABLE jobs ADD COLUMN applicants_count INTEGER")
        if "applicants_display" not in job_cols:
            conn.execute(
                "ALTER TABLE jobs ADD COLUMN applicants_display TEXT NOT NULL DEFAULT ''"
            )
        # v6 Scam shield: jobs.scam_risk / jobs.scam_flags_json (+ one-time Indian watchlist seeds)
        if "scam_risk" not in job_cols:
            conn.execute("ALTER TABLE jobs ADD COLUMN scam_risk TEXT NOT NULL DEFAULT 'none'")
        if "scam_flags_json" not in job_cols:
            conn.execute("ALTER TABLE jobs ADD COLUMN scam_flags_json TEXT NOT NULL DEFAULT '[]'")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_jobs_scam_risk ON jobs(scam_risk)")
        from app.scrapers.india_watchlist import seed_indian_watchlist

        seed_indian_watchlist(conn)
        # v6 ats: quick Job Fit column + index (column must exist before the index)
        if "fit_score" not in job_cols:
            conn.execute("ALTER TABLE jobs ADD COLUMN fit_score INTEGER")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_jobs_fit_score ON jobs(fit_score DESC)")
        # v6.1.0: where match_score came from ('llm' | 'heuristic'; '' = scored before v6.1.0)
        if "score_source" not in job_cols:
            conn.execute("ALTER TABLE jobs ADD COLUMN score_source TEXT NOT NULL DEFAULT ''")
        # v7 Ghost-job signals: repost key + risk columns (index after the column exists)
        if "posting_key" not in job_cols:
            conn.execute("ALTER TABLE jobs ADD COLUMN posting_key TEXT")
        if "ghost_risk" not in job_cols:
            conn.execute("ALTER TABLE jobs ADD COLUMN ghost_risk TEXT NOT NULL DEFAULT 'none'")
        if "ghost_flags_json" not in job_cols:
            conn.execute("ALTER TABLE jobs ADD COLUMN ghost_flags_json TEXT NOT NULL DEFAULT '[]'")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_jobs_posting_key ON jobs(posting_key)")
        # v7 Applications register: open a file for every job marked Applied before v7 (once)
        from app.applications.service import migrate_existing_applied

        migrate_existing_applied(conn)
        # Idempotent v4 defaults for background mode, startup, and walkthrough
        for k, v in (
            ("run_in_background", "true"),
            ("start_on_boot", "true"),
            ("auto_hunt_enabled", "true"),
            ("last_auto_hunt_date", ""),
            ("walkthrough_completed", "false"),
        ):
            conn.execute(
                "INSERT OR IGNORE INTO app_settings (key, value) VALUES (?, ?)",
                (k, v),
            )
        conn.execute("PRAGMA journal_mode = WAL;")
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.commit()
    finally:
        conn.close()
    get_or_create_service_token()


def get_setting(key: str, default: str = "") -> str:
    """Fetch a single setting value from app_settings."""
    conn = get_connection()
    try:
        row = conn.execute("SELECT value FROM app_settings WHERE key = ?", (key,)).fetchone()
        return str(row["value"]) if row is not None else default
    finally:
        conn.close()


def set_setting(key: str, value: str) -> None:
    """Insert or update a single setting in app_settings."""
    conn = get_connection()
    try:
        conn.execute(
            """
            INSERT INTO app_settings (key, value, updated_at)
            VALUES (?, ?, datetime('now'))
            ON CONFLICT(key) DO UPDATE SET
                value = excluded.value,
                updated_at = datetime('now')
            """,
            (key, str(value)),
        )
        conn.commit()
    finally:
        conn.close()


def get_all_settings() -> dict[str, str]:
    """Return all app_settings rows as a dictionary."""
    conn = get_connection()
    try:
        rows = conn.execute("SELECT key, value FROM app_settings ORDER BY key ASC").fetchall()
        return {str(r["key"]): str(r["value"]) for r in rows}
    finally:
        conn.close()


def _serialize_agent_row(row: sqlite3.Row | dict[str, Any]) -> dict[str, Any]:
    r = dict(row)
    r["last_active_at"] = normalize_utc_ts(r.get("last_active_at"))
    r["updated_at"] = normalize_utc_ts(r.get("updated_at"))
    return r


def get_agent(agent_id: str) -> dict[str, Any]:
    """Return an agent row as a dict. Raises KeyError if not found."""
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM agents WHERE id = ?", (agent_id,)).fetchone()
        if row is None:
            raise KeyError(f"Agent not found: {agent_id}")
        return _serialize_agent_row(row)
    finally:
        conn.close()


def get_all_agents() -> list[dict[str, Any]]:
    """Return all agents ordered consistently for the UI."""
    order = {"vidhayak_ji": 0, "collector_sahab": 1, "pa_sir": 2}
    conn = get_connection()
    try:
        rows = conn.execute("SELECT * FROM agents").fetchall()
        items = [_serialize_agent_row(r) for r in rows]
        items.sort(key=lambda a: order.get(a["id"], 99))
        return items
    finally:
        conn.close()


def update_agent_status(
    agent_id: str,
    *,
    status: str,
    current_task: str | None = None,
    last_error: str | None = None,
    touch_active: bool = False,
) -> dict[str, Any]:
    """Update agent live status fields and return the updated row."""
    conn = get_connection()
    try:
        fields = ["status = ?", "updated_at = datetime('now')"]
        params: list[Any] = [status]
        if current_task is not None:
            fields.append("current_task = ?")
            params.append(current_task)
        if last_error is not None:
            fields.append("last_error = ?")
            params.append(last_error)
        if touch_active:
            fields.append("last_active_at = datetime('now')")
        params.append(agent_id)
        conn.execute(f"UPDATE agents SET {', '.join(fields)} WHERE id = ?", params)
        conn.commit()
        row = conn.execute("SELECT * FROM agents WHERE id = ?", (agent_id,)).fetchone()
        if row is None:
            raise KeyError(f"Agent not found: {agent_id}")
        return _serialize_agent_row(row)
    finally:
        conn.close()


def get_profile_dict() -> dict[str, Any]:
    """Return the singleton user_profile row with JSON list columns decoded."""
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM user_profile WHERE id = 1").fetchone()
        if row is None:
            conn.execute("INSERT OR IGNORE INTO user_profile (id) VALUES (1)")
            conn.commit()
            row = conn.execute("SELECT * FROM user_profile WHERE id = 1").fetchone()
        raw = dict(row)
        return {
            "id": int(raw["id"]),
            "full_name": (raw.get("full_name") or "").strip(),
            "email": raw.get("email", "") or "",
            "years_experience": float(raw.get("years_experience") or 0),
            "target_roles": _safe_json_loads(raw.get("target_roles_json"), []),
            "industry": (raw.get("industry") or "").strip(),
            "core_skills": _safe_json_loads(raw.get("core_skills_json"), []),
            "preferred_locations": _safe_json_loads(raw.get("preferred_locations_json"), []),
            "work_modes": _safe_json_loads(raw.get("work_modes_json"), ["Remote", "Hybrid", "Onsite"]),
            "opportunity_types": _safe_json_loads(raw.get("opportunity_types_json"), ["job", "internship"]),
            "salary_expectation": raw.get("salary_expectation", "") or "",
            "excluded_keywords": _safe_json_loads(raw.get("excluded_keywords_json"), []),
            "resume_filename": raw.get("resume_filename", "") or "",
            "resume_text": raw.get("resume_text", "") or "",
            "memory_notes": raw.get("memory_notes", "") or "",
            "updated_at": normalize_utc_ts(raw.get("updated_at", "")) or "",
        }
    finally:
        conn.close()


def serialize_job_row(row: sqlite3.Row | dict[str, Any], *, include_raw: bool = False) -> dict[str, Any]:
    """Convert a jobs table row into the JobOut / JobDetailOut JSON shape."""
    r = dict(row)
    out: dict[str, Any] = {
        "id": r["id"],
        "title": r["title"],
        "normalized_role": r.get("normalized_role") or "",
        "company": r["company"],
        "location": r.get("location") or "",
        "work_mode": r.get("work_mode") or "Unknown",
        "experience_min": r.get("experience_min"),
        "experience_max": r.get("experience_max"),
        "seniority": r.get("seniority") or "Unknown",
        "salary_display": r.get("salary_display") or "",
        "opportunity_type": r.get("opportunity_type") or "job",
        "applicants_count": r.get("applicants_count"),
        "applicants_display": r.get("applicants_display") or "",
        "source": r["source"],
        "source_layer": r.get("source_layer") or "ats",
        "apply_url": r["apply_url"],
        "description_clean": r.get("description_clean") or "",
        "core_skills": _safe_json_loads(r.get("core_skills_json"), []),
        "red_flags": _safe_json_loads(r.get("red_flags_json"), []),
        "match_score": int(r.get("match_score") or 0),
        "match_summary": r.get("match_summary") or "",
        "triage_bucket": r.get("triage_bucket") or "normal",
        "status": r.get("status") or "new",
        "hunt_run_id": r.get("hunt_run_id"),
        "posted_at": normalize_utc_ts(r.get("posted_at")),
        "scraped_at": normalize_utc_ts(r.get("scraped_at")),
        "classified_at": normalize_utc_ts(r.get("classified_at")),
        "has_draft": bool(r.get("has_draft", False)),
        "has_tailored_resume": bool(r.get("has_tailored_resume", False)),
        # v6 Scam shield
        "scam_risk": r.get("scam_risk") or "none",
        "scam_flags": _safe_json_loads(r.get("scam_flags_json"), []),
        "fit_score": r.get("fit_score"),  # v6 ats: quick Job Fit (None until computed)
        "score_source": r.get("score_source") or "",  # v6.1.0: 'llm' | 'heuristic' | '' (older rows)
        # v7 Ghost-job signals
        "ghost_risk": r.get("ghost_risk") or "none",
        "ghost_flags": _safe_json_loads(r.get("ghost_flags_json"), []),
    }
    if include_raw:
        out["description_raw"] = r.get("description_raw") or ""
    return out


def serialize_draft_row(row: sqlite3.Row | dict[str, Any] | None) -> dict[str, Any] | None:
    """Convert a job_drafts row into JobDraftOut."""
    if row is None:
        return None
    r = dict(row)
    return {
        "id": r["id"],
        "job_id": r["job_id"],
        "agent_id": r.get("agent_id") or "pa_sir",
        "verdict": r.get("verdict") or "Stretch",
        "matching_strengths": _safe_json_loads(r.get("matching_strengths_json"), []),
        "missing_gaps": _safe_json_loads(r.get("missing_gaps_json"), []),
        "talking_points": _safe_json_loads(r.get("talking_points_json"), []),
        "cover_letter": r.get("cover_letter") or "",
        "cold_email_subject": r.get("cold_email_subject") or "",
        "cold_email_body": r.get("cold_email_body") or "",
        "linkedin_dm": r.get("linkedin_dm") or "",
        "created_at": normalize_utc_ts(r.get("created_at")) or "",
        "updated_at": normalize_utc_ts(r.get("updated_at")) or "",
    }


def serialize_tailored_resume_row(row: sqlite3.Row | dict[str, Any] | None) -> dict[str, Any] | None:
    """Convert a tailored_resumes row into TailoredResumeOut."""
    if row is None:
        return None
    r = dict(row)
    return {
        "id": r["id"],
        "job_id": r["job_id"],
        "agent_id": r.get("agent_id") or "pa_sir",
        "target_role": r.get("target_role") or "",
        "tailored_summary": r.get("tailored_summary") or "",
        "tailored_resume_markdown": r.get("tailored_resume_markdown") or "",
        "key_changes": _safe_json_loads(r.get("key_changes_json"), []),
        "matched_jd_keywords": _safe_json_loads(r.get("matched_jd_keywords_json"), []),
        "honest_gaps": _safe_json_loads(r.get("honest_gaps_json"), []),
        "pa_advice": r.get("pa_advice") or "",
        "created_at": normalize_utc_ts(r.get("created_at")) or "",
        "updated_at": normalize_utc_ts(r.get("updated_at")) or "",
    }


def serialize_hunt_run_row(row: sqlite3.Row | dict[str, Any] | None) -> dict[str, Any] | None:
    """Convert a hunt_runs row into HuntRunOut."""
    if row is None:
        return None
    r = dict(row)
    return {
        "id": r["id"],
        "trigger_type": r["trigger_type"],
        "status": r["status"],
        "current_step": r["current_step"],
        "hours_old": int(r["hours_old"]),
        "jobs_found": int(r["jobs_found"]),
        "jobs_new": int(r["jobs_new"]),
        "duplicates_skipped": int(r["duplicates_skipped"]),
        "ask_me_created": int(r["ask_me_created"]),
        "source_counts": _safe_json_loads(r.get("source_counts_json"), {}),
        "warnings": _safe_json_loads(r.get("warnings_json"), []),
        "error_message": r.get("error_message") or "",
        "started_at": normalize_utc_ts(r.get("started_at")),
        "finished_at": normalize_utc_ts(r.get("finished_at")),
    }


def serialize_watchlist_row(row: sqlite3.Row | dict[str, Any]) -> dict[str, Any]:
    """Convert a watchlist_sources row into WatchlistSourceOut."""
    r = dict(row)
    return {
        "id": int(r["id"]),
        "company_name": r["company_name"],
        "ats_type": r["ats_type"],
        "board_slug_or_url": r["board_slug_or_url"],
        "enabled": bool(r["enabled"]),
        "last_fetched_at": normalize_utc_ts(r.get("last_fetched_at")),
        "last_error": r.get("last_error") or "",
        "created_at": normalize_utc_ts(r.get("created_at")),
    }


def serialize_chat_row(row: sqlite3.Row | dict[str, Any]) -> dict[str, Any]:
    """Convert a chat_messages row into ChatMessageOut."""
    r = dict(row)
    return {
        "id": r["id"],
        "target_agent_id": r["target_agent_id"],
        "sender": r["sender"],
        "content": r["content"],
        "cited_job_ids": _safe_json_loads(r.get("cited_job_ids_json"), []),
        "created_at": normalize_utc_ts(r.get("created_at")),
    }


def get_token_telemetry() -> dict[str, Any]:
    """Compute token telemetry for the dashboard summary."""
    now_utc = datetime.now(timezone.utc)
    today_start = local_midnight_utc_str()
    five_hours_ago = (now_utc - timedelta(hours=5)).strftime("%Y-%m-%d %H:%M:%S")
    week_ago = (now_utc - timedelta(days=7)).strftime("%Y-%m-%d %H:%M:%S")
    thirty_min_ago = (now_utc - timedelta(minutes=30)).strftime("%Y-%m-%d %H:%M:%S")

    conn = get_connection()
    try:
        today_total = int(
            conn.execute(
                "SELECT COALESCE(SUM(total_tokens), 0) AS s FROM agent_runs WHERE created_at >= ?",
                (today_start,),
            ).fetchone()["s"]
        )
        five_hours_total = int(
            conn.execute(
                "SELECT COALESCE(SUM(total_tokens), 0) AS s FROM agent_runs WHERE created_at >= ?",
                (five_hours_ago,),
            ).fetchone()["s"]
        )
        this_week_total = int(
            conn.execute(
                "SELECT COALESCE(SUM(total_tokens), 0) AS s FROM agent_runs WHERE created_at >= ?",
                (week_ago,),
            ).fetchone()["s"]
        )

        per_agent = {
            "vidhayak_ji": 0,
            "collector_sahab": 0,
            "pa_sir": 0,
        }
        rows = conn.execute(
            """
            SELECT agent_id, COALESCE(SUM(total_tokens), 0) AS s
            FROM agent_runs
            WHERE created_at >= ?
            GROUP BY agent_id
            """,
            (today_start,),
        ).fetchall()
        for r in rows:
            per_agent[str(r["agent_id"])] = int(r["s"])

        active_now_count = int(
            conn.execute("SELECT COUNT(*) AS c FROM agents WHERE status = 'working'").fetchone()["c"]
        )

        recent_rows = conn.execute(
            """
            SELECT agent_id, total_tokens, created_at
            FROM agent_runs
            WHERE created_at >= ?
            ORDER BY created_at ASC
            """,
            (thirty_min_ago,),
        ).fetchall()

        # Build 30 1-minute cells ending at the current minute (local time label)
        now_local = datetime.now()
        bucket_map: dict[str, dict[str, Any]] = {}
        ordered_keys: list[tuple[str, str]] = []
        for i in range(29, -1, -1):
            t_utc = now_utc - timedelta(minutes=i)
            t_local = now_local - timedelta(minutes=i)
            utc_key = t_utc.strftime("%Y-%m-%d %H:%M")
            label = t_local.strftime("%H:%M")
            ordered_keys.append((utc_key, label))
            bucket_map[utc_key] = {"tokens": 0, "by_agent": {}}

        recent_30m_tokens = 0
        for r in recent_rows:
            ts = str(r["created_at"] or "")[:16]
            tok = int(r["total_tokens"] or 0)
            aid = str(r["agent_id"])
            recent_30m_tokens += tok
            if ts in bucket_map:
                bucket_map[ts]["tokens"] += tok
                bucket_map[ts]["by_agent"][aid] = bucket_map[ts]["by_agent"].get(aid, 0) + tok

        timeline_cells = []
        for utc_key, label in ordered_keys:
            b = bucket_map[utc_key]
            top_agent = None
            if b["by_agent"]:
                top_agent = max(b["by_agent"].items(), key=lambda kv: kv[1])[0]
            timeline_cells.append(
                {
                    "minute_label": label,
                    "tokens": b["tokens"],
                    "agent_id": top_agent,
                }
            )

        per_minute = round(recent_30m_tokens / 30.0, 2)

        return {
            "today": today_total,
            "five_hours": five_hours_total,
            "this_week": this_week_total,
            "per_minute": per_minute,
            "active_now_count": active_now_count,
            "per_agent": per_agent,
            "timeline_cells": timeline_cells,
        }
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Local Auth Helpers (Email+Password & Google Sign-In)
# ---------------------------------------------------------------------------


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 120_000)
    return f"{salt.hex()}:{digest.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    if ":" not in stored_hash:
        return False
    salt_hex, digest_hex = stored_hash.split(":", 1)
    try:
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(digest_hex)
    except ValueError:
        return False
    actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 120_000)
    return hmac.compare_digest(actual, expected)


def serialize_auth_user(row: sqlite3.Row | dict[str, Any] | None) -> dict[str, Any] | None:
    if row is None:
        return None
    r = dict(row)
    return {
        "id": r["id"],
        "email": r["email"],
        "full_name": r.get("full_name") or "",
        "auth_provider": r.get("auth_provider") or "email",
        "avatar_url": r.get("avatar_url") or "",
        "onboarding_completed": bool(r.get("onboarding_completed", 0)),
        "created_at": normalize_utc_ts(r.get("created_at")) or "",
        "last_login_at": normalize_utc_ts(r.get("last_login_at")),
    }


def create_auth_session(user_id: str, ttl_days: int = 30) -> str:
    token = secrets.token_urlsafe(32)
    now_str = _utc_now_str()
    expires_at = (datetime.now(timezone.utc) + timedelta(days=ttl_days)).strftime("%Y-%m-%d %H:%M:%S")
    conn = get_connection()
    try:
        conn.execute("DELETE FROM auth_sessions WHERE expires_at <= ?", (now_str,))
        conn.execute(
            """
            INSERT INTO auth_sessions (token, user_id, expires_at)
            VALUES (?, ?, ?)
            """,
            (token, user_id, expires_at),
        )
        conn.execute(
            "UPDATE auth_users SET last_login_at = datetime('now') WHERE id = ?",
            (user_id,),
        )
        conn.commit()
        return token
    finally:
        conn.close()


def get_auth_user_by_session(token: str | None) -> dict[str, Any] | None:
    if not token or not token.strip():
        return None
    now_str = _utc_now_str()
    conn = get_connection()
    try:
        row = conn.execute(
            """
            SELECT u.*
            FROM auth_sessions s
            JOIN auth_users u ON u.id = s.user_id
            WHERE s.token = ? AND s.expires_at > ?
            """,
            (token.strip(), now_str),
        ).fetchone()
        return serialize_auth_user(row)
    finally:
        conn.close()


def delete_auth_session(token: str | None) -> None:
    if not token or not token.strip():
        return
    conn = get_connection()
    try:
        conn.execute("DELETE FROM auth_sessions WHERE token = ?", (token.strip(),))
        conn.commit()
    finally:
        conn.close()


def get_or_create_local_desktop_user() -> dict[str, Any]:
    """Return existing user (preserving v1.0->v2.0 upgrades) or create a single-user local desktop profile."""
    conn = get_connection()
    try:
        existing = conn.execute(
            """
            SELECT * FROM auth_users
            ORDER BY onboarding_completed DESC, last_login_at DESC, created_at ASC
            LIMIT 1
            """
        ).fetchone()
        if existing is not None:
            return serialize_auth_user(existing)  # type: ignore[return-value]

        profile_row = conn.execute(
            "SELECT full_name, resume_text FROM user_profile WHERE id = 1"
        ).fetchone()
        raw_name = (profile_row["full_name"] or "").strip() if profile_row else ""
        clean_name = "" if raw_name.lower() in ("", "director", "job seeker", "you") else raw_name
        has_resume = bool((profile_row["resume_text"] or "").strip()) if profile_row else False
        already_configured = 1 if (clean_name or has_resume) else 0

        conn.execute(
            """
            INSERT INTO auth_users (
                id, email, full_name, password_hash, auth_provider,
                avatar_url, onboarding_completed, created_at, last_login_at
            )
            VALUES (?, ?, ?, '', 'email', '', ?, datetime('now'), datetime('now'))
            """,
            (
                "usr-local-desktop",
                "local@ysy.desktop",
                clean_name or "Job Seeker",
                already_configured,
            ),
        )
        conn.commit()
        created = conn.execute(
            "SELECT * FROM auth_users WHERE id = 'usr-local-desktop'"
        ).fetchone()
        return serialize_auth_user(created)  # type: ignore[return-value]
    finally:
        conn.close()
