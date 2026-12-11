"""FastAPI route definitions for Yuva Sangrakshan Yojana."""

from __future__ import annotations

import asyncio
import hmac
import io
import ipaddress
import json
import os
import re
import secrets
import socket
import sqlite3
import subprocess
import sys
import urllib.parse
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Literal

import httpx
from fastapi import APIRouter, Body, Cookie, Depends, File, Header, HTTPException, Query, Request, Response, UploadFile, status
from fastapi.responses import JSONResponse, RedirectResponse
from pydantic import BaseModel, Field
from sse_starlette.sse import EventSourceResponse

from app.config import APP_NAME, APP_VERSION, DB_PATH, FEEDBACK_ENDPOINT, IS_FROZEN, SCHEDULED_TASK_NAME, SCRIPTS_DIR
from app.db.database import (
    create_auth_session,
    delete_auth_session,
    get_agent,
    get_all_agents,
    get_all_settings,
    get_auth_user_by_session,
    get_connection,
    get_or_create_local_desktop_user,
    get_or_create_service_token,
    get_profile_dict,
    get_setting,
    get_token_telemetry,
    hash_password,
    local_midnight_utc_str,
    normalize_utc_ts,
    serialize_auth_user,
    serialize_chat_row,
    serialize_draft_row,
    serialize_hunt_run_row,
    serialize_job_row,
    serialize_tailored_resume_row,
    serialize_watchlist_row,
    set_setting,
    verify_password,
)
from app.events.bus import event_bus
from app.harness.base import build_utf8_env, hidden_subprocess_kwargs
from app.harness.manager import harness_manager
from app.harness.secrets_store import get_secrets_status, update_secrets
from app.platform.windows_startup import get_windows_startup_status, set_windows_startup
from app.platform.windows_tasks import query_scheduled_task_status, register_daily_scheduled_task
from app.scrapers.jobspy_scraper import fetch_linkedin_applicants

import logging

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api")

# Keep strong references to background hunt tasks so they are not garbage-collected
_BACKGROUND_TASKS: set[asyncio.Task[Any]] = set()
_HUNT_LOCK = asyncio.Lock()

SESSION_COOKIE_NAME = "ysy_session"
OAUTH_STATE_COOKIE_NAME = "ysy_oauth_state"

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_MODEL_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}$")
_SCHEDULE_TIME_RE = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")
_ATS_SLUG_RE = re.compile(r"^[A-Za-z0-9._-]+$")
_AGY_BIN_RE = re.compile(r"^agy(\.(exe|cmd|bat))?$", re.IGNORECASE)
_CLAUDE_BIN_RE = re.compile(r"^claude(\.(exe|cmd|bat))?$", re.IGNORECASE)

MAX_RESUME_BYTES = 10 * 1024 * 1024  # 10 MB

ALLOWED_SETTINGS_KEYS = {
    "schedule_time",
    "default_hours_old",
    "vidhayak_review_mode",
    "cli_timeout_sec",
    "agy_binary_path",
    "claude_binary_path",
    "run_in_background",
    "start_on_boot",
    "auto_hunt_enabled",
    "walkthrough_completed",
}


# ---------------------------------------------------------------------------
# Auth Dependency
# ---------------------------------------------------------------------------


def require_auth(
    ysy_session: str | None = Cookie(default=None),
    x_ysy_service_token: str | None = Header(default=None, alias="X-YSY-Service-Token"),
) -> dict[str, Any]:
    """Authenticate requests via local service token header or browser session cookie."""
    if x_ysy_service_token:
        expected = get_or_create_service_token()
        if expected and hmac.compare_digest(x_ysy_service_token.strip(), expected):
            return {"id": "service", "auth_provider": "service"}
    user = get_auth_user_by_session(ysy_session)
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")
    return user


# ---------------------------------------------------------------------------
# Request Schemas
# ---------------------------------------------------------------------------


class AgentPatchRequest(BaseModel):
    cli_provider: Literal["antigravity", "claude_code", "gemini_api", "openai_api", "anthropic_api"] | None = None
    model_id: str | None = None


class SwitchAllAgentsProviderRequest(BaseModel):
    cli_provider: Literal["antigravity", "claude_code", "gemini_api", "openai_api", "anthropic_api"]
    model_id: str | None = None


class SecretsPatchRequest(BaseModel):
    gemini_api_key: str | None = None
    openai_api_key: str | None = None
    anthropic_api_key: str | None = None
    openai_base_url: str | None = None


class ProfilePutRequest(BaseModel):
    full_name: str | None = None
    email: str | None = None
    years_experience: float | None = None
    target_roles: list[str] | None = None
    industry: str | None = Field(default=None, max_length=120)
    core_skills: list[str] | None = None
    preferred_locations: list[str] | None = None
    work_modes: list[str] | None = None
    opportunity_types: list[Literal["job", "internship"]] | None = None
    salary_expectation: str | None = None
    excluded_keywords: list[str] | None = None
    resume_filename: str | None = None
    resume_text: str | None = None
    memory_notes: str | None = None


class WatchlistCreateRequest(BaseModel):
    company_name: str = Field(..., min_length=1)
    ats_type: Literal["greenhouse", "lever", "ashby", "rss", "remotive", "arbeitnow"]
    board_slug_or_url: str = Field(..., min_length=1)
    enabled: bool = True


class WatchlistPatchRequest(BaseModel):
    company_name: str | None = None
    ats_type: Literal["greenhouse", "lever", "ashby", "rss", "remotive", "arbeitnow"] | None = None
    board_slug_or_url: str | None = None
    enabled: bool | None = None


class HuntRunRequest(BaseModel):
    trigger_type: Literal["manual", "scheduled_8am", "smoke_test"] = "manual"
    hours_old: int | None = Field(default=None, ge=1, le=168)
    skip_jobspy: bool = False
    skip_llm: bool = False
    max_jobs_per_source: int = Field(default=30, ge=1, le=200)
    sync: bool = False


class JobPatchRequest(BaseModel):
    status: Literal["new", "saved", "applied", "dismissed"]


class PASirDraftRequest(BaseModel):
    custom_instruction: str = ""


class TailoredResumeUpdateRequest(BaseModel):
    tailored_summary: str | None = None
    tailored_resume_markdown: str | None = None


class BackgroundConfigPatchRequest(BaseModel):
    run_in_background: bool | None = None
    start_on_boot: bool | None = None
    auto_hunt_enabled: bool | None = None
    schedule_time: str | None = None


class AskMePatchRequest(BaseModel):
    action: Literal["approve", "save", "dismiss"]


class ChatSendRequest(BaseModel):
    target_agent_id: Literal["pa_sir", "vidhayak_ji"] = "pa_sir"
    message: str = Field(..., min_length=1)
    job_id: str | None = None


class RegisterTaskRequest(BaseModel):
    schedule_time: str = "08:00"


class FeedbackSubmitRequest(BaseModel):
    category: Literal["bug", "feature", "ux", "other"] = "other"
    message: str = Field(..., min_length=5, max_length=3000)
    include_version: bool = True


# ---------------------------------------------------------------------------
# Helpers & Validators
# ---------------------------------------------------------------------------


def _window_cutoff_utc(window: str) -> str | None:
    now_utc = datetime.now(timezone.utc)
    w = (window or "all").lower()
    if w == "today":
        return local_midnight_utc_str()
    if w in ("24h", "h24"):
        return (now_utc - timedelta(hours=24)).strftime("%Y-%m-%d %H:%M:%S")
    if w in ("48h", "h48"):
        return (now_utc - timedelta(hours=48)).strftime("%Y-%m-%d %H:%M:%S")
    if w in ("7d", "d7"):
        return (now_utc - timedelta(days=7)).strftime("%Y-%m-%d %H:%M:%S")
    return None


def _validate_public_http_url(url: str) -> str:
    cleaned = url.strip()
    parsed = urllib.parse.urlparse(cleaned)
    if parsed.scheme.lower() not in ("http", "https") or not parsed.hostname:
        raise HTTPException(status_code=400, detail="Feed URL must be a valid http:// or https:// URL.")
    host = parsed.hostname.lower().strip(".")
    if host in ("localhost", "localhost.localdomain") or host.endswith(".local"):
        raise HTTPException(status_code=400, detail="Feed URL host cannot be localhost or a local domain.")
    try:
        ip = ipaddress.ip_address(host)
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_multicast or ip.is_reserved or ip.is_unspecified:
            raise HTTPException(status_code=400, detail="Feed URL cannot target private or loopback IP addresses.")
    except ValueError:
        # Hostname, not a literal IP — best-effort DNS check to block loopback/private targets
        try:
            infos = socket.getaddrinfo(host, parsed.port or (443 if parsed.scheme == "https" else 80))
            for info in infos:
                addr = info[4][0]
                ip = ipaddress.ip_address(addr)
                if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_unspecified:
                    raise HTTPException(status_code=400, detail="Feed URL resolves to a private or loopback address.")
        except HTTPException:
            raise
        except OSError:
            pass
    return cleaned


def _validate_llm_base_url(url: str) -> str:
    """v6 India: validate an OpenAI-compatible base URL (http/https only; localhost/LAN allowed for Ollama)."""
    cleaned = url.strip().rstrip("/")
    parsed = urllib.parse.urlparse(cleaned)
    if parsed.scheme.lower() not in ("http", "https") or not parsed.hostname:
        raise HTTPException(
            status_code=400,
            detail="Base URL must be a valid http:// or https:// URL, e.g. https://api.openai.com/v1 "
            "or http://localhost:11434/v1 for Ollama.",
        )
    if parsed.username or parsed.password:
        raise HTTPException(status_code=400, detail="Base URL must not contain a username or password.")
    return cleaned


def _validate_watchlist_fields(company_name: str, ats_type: str, board_slug_or_url: str) -> tuple[str, str]:
    c_name = company_name.strip()
    slug_or_url = board_slug_or_url.strip()
    if not c_name:
        raise HTTPException(status_code=400, detail="company_name cannot be empty.")
    if not slug_or_url:
        raise HTTPException(status_code=400, detail="board_slug_or_url cannot be empty.")

    if ats_type in ("greenhouse", "lever", "ashby"):
        if not _ATS_SLUG_RE.fullmatch(slug_or_url):
            raise HTTPException(
                status_code=400,
                detail=f"Invalid {ats_type} board slug '{slug_or_url}'. Use only letters, numbers, '.', '_', '-'.",
            )
    else:
        slug_or_url = _validate_public_http_url(slug_or_url)
    return c_name, slug_or_url


def _validate_setting_value(key: str, raw_val: Any) -> str:
    if key not in ALLOWED_SETTINGS_KEYS:
        raise HTTPException(status_code=400, detail=f"Setting key '{key}' is not editable.")
    val = str(raw_val).strip()

    if key == "schedule_time":
        if not _SCHEDULE_TIME_RE.fullmatch(val):
            raise HTTPException(status_code=400, detail="schedule_time must be in 24-hour HH:MM format (e.g. 08:00).")
        return val
    if key == "default_hours_old":
        try:
            n = int(val)
        except ValueError:
            raise HTTPException(status_code=400, detail="default_hours_old must be an integer between 1 and 168.")
        if not (1 <= n <= 168):
            raise HTTPException(status_code=400, detail="default_hours_old must be between 1 and 168.")
        return str(n)
    if key == "cli_timeout_sec":
        try:
            n = int(val)
        except ValueError:
            raise HTTPException(status_code=400, detail="cli_timeout_sec must be an integer between 30 and 900.")
        if not (30 <= n <= 900):
            raise HTTPException(status_code=400, detail="cli_timeout_sec must be between 30 and 900.")
        return str(n)
    if key in ("vidhayak_review_mode", "run_in_background", "start_on_boot", "auto_hunt_enabled", "walkthrough_completed"):
        low = val.lower()
        if low not in ("true", "false"):
            raise HTTPException(status_code=400, detail=f"{key} must be 'true' or 'false'.")
        return low
    if key == "agy_binary_path":
        if val == "":
            return ""
        p = Path(val)
        if not p.is_file() or not _AGY_BIN_RE.fullmatch(p.name):
            raise HTTPException(
                status_code=400,
                detail="agy_binary_path must be empty or an existing agy executable file.",
            )
        return str(p)
    if key == "claude_binary_path":
        if val == "":
            return ""
        p = Path(val)
        if not p.is_file() or not _CLAUDE_BIN_RE.fullmatch(p.name):
            raise HTTPException(
                status_code=400,
                detail="claude_binary_path must be empty or an existing claude executable file.",
            )
        return str(p)
    return val


def _parse_resume_bytes(filename: str, raw_bytes: bytes) -> str:
    ext = Path(filename).suffix.lower()
    if ext == ".pdf":
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(raw_bytes))
        pages = [(page.extract_text() or "").strip() for page in reader.pages]
        return "\n\n".join(p for p in pages if p).strip()
    if ext == ".docx":
        import docx

        doc = docx.Document(io.BytesIO(raw_bytes))
        parts = [p.text.strip() for p in doc.paragraphs if p.text and p.text.strip()]
        for table in doc.tables:
            for row in table.rows:
                cells = [c.text.strip() for c in row.cells if c.text and c.text.strip()]
                if cells:
                    parts.append(" | ".join(cells))
        return "\n".join(parts).strip()
    if ext in (".txt", ".md"):
        return raw_bytes.decode("utf-8", errors="replace").strip()
    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail=f"Unsupported resume file type '{ext}'. Upload .pdf, .docx, .txt, or .md.",
    )


def _query_windows_task_status() -> dict[str, Any]:
    return query_scheduled_task_status()


# ---------------------------------------------------------------------------
# 1. Health & Live Events
# ---------------------------------------------------------------------------


@router.get("/health")
async def get_health() -> dict[str, Any]:
    conn = get_connection()
    try:
        count = int(conn.execute("SELECT COUNT(*) AS c FROM agents").fetchone()["c"])
    finally:
        conn.close()
    return {
        "ok": True,
        "app": APP_NAME,
        "version": APP_VERSION,
        "db_path": str(DB_PATH),
        "agents_count": count,
    }


@router.get("/events", dependencies=[Depends(require_auth)])
async def stream_events(request: Request) -> EventSourceResponse:
    if not event_bus.can_subscribe():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Live event stream temporarily at capacity.",
        )
    return EventSourceResponse(event_bus.subscribe(is_disconnected=request.is_disconnected))


# ---------------------------------------------------------------------------
# 2. Dashboard Summary
# ---------------------------------------------------------------------------


STRONG_MATCH_SCORE = 75  # Home Office "strong matches" threshold (Vidhayak Ji priority starts at 78)


@router.get("/dashboard/summary", dependencies=[Depends(require_auth)])
async def get_dashboard_summary() -> dict[str, Any]:
    agents = get_all_agents()
    tokens = get_token_telemetry()
    profile = get_profile_dict()
    harness_status = await asyncio.to_thread(harness_manager.get_status, False)

    today_start = local_midnight_utc_str()

    conn = get_connection()
    try:
        latest_hunt_row = conn.execute(
            "SELECT * FROM hunt_runs ORDER BY started_at DESC LIMIT 1"
        ).fetchone()
        jobs_total = int(conn.execute("SELECT COUNT(*) AS c FROM jobs").fetchone()["c"])
        jobs_today = int(
            conn.execute("SELECT COUNT(*) AS c FROM jobs WHERE scraped_at >= ?", (today_start,)).fetchone()["c"]
        )
        jobs_saved = int(
            conn.execute("SELECT COUNT(*) AS c FROM jobs WHERE status = 'saved'").fetchone()["c"]
        )
        ask_me_pending = int(
            conn.execute("SELECT COUNT(*) AS c FROM ask_me_items WHERE status = 'pending'").fetchone()["c"]
        )
        # v6.1.0: hunt-outcome numbers so Home Office leads with jobs, not tokens.
        strong_today = int(
            conn.execute(
                "SELECT COUNT(*) AS c FROM jobs WHERE scraped_at >= ? AND match_score >= ? AND status != 'dismissed'",
                (today_start, STRONG_MATCH_SCORE),
            ).fetchone()["c"]
        )
        jobs_applied = int(
            conn.execute("SELECT COUNT(*) AS c FROM jobs WHERE status = 'applied'").fetchone()["c"]
        )
        top_rows = conn.execute(
            "SELECT id, title, company, location, match_score, fit_score FROM jobs "
            "WHERE scraped_at >= ? AND status != 'dismissed' "
            "ORDER BY match_score DESC, scraped_at DESC LIMIT 3",
            (today_start,),
        ).fetchall()
        # v7 Morning Gazette + Lokpal: what was stopped at the gate today
        scams_today = int(
            conn.execute(
                "SELECT COUNT(*) AS c FROM jobs WHERE scraped_at >= ? AND COALESCE(scam_risk, 'none') = 'high'",
                (today_start,),
            ).fetchone()["c"]
        )
        ghosts_today = int(
            conn.execute(
                "SELECT COUNT(*) AS c FROM jobs WHERE scraped_at >= ? AND COALESCE(ghost_risk, 'none') = 'likely'",
                (today_start,),
            ).fetchone()["c"]
        )
        lokpal_row = conn.execute(
            "SELECT id, title, company, scam_risk, scam_flags_json, ghost_risk, ghost_flags_json FROM jobs "
            "WHERE scraped_at >= ? AND (COALESCE(scam_risk, 'none') = 'high' OR COALESCE(ghost_risk, 'none') = 'likely') "
            "ORDER BY CASE WHEN scam_risk = 'high' THEN 0 ELSE 1 END, scraped_at DESC LIMIT 1",
            (today_start,),
        ).fetchone()
        new_today_untriaged = int(
            conn.execute(
                "SELECT COUNT(*) AS c FROM jobs WHERE scraped_at >= ? AND status = 'new' "
                "AND COALESCE(scam_risk, 'none') != 'high' AND COALESCE(ghost_risk, 'none') != 'likely'",
                (today_start,),
            ).fetchone()["c"]
        )
    finally:
        conn.close()

    from app.applications import service as applications  # v7

    open_apps = await asyncio.to_thread(applications.list_applications)
    open_apps = [a for a in open_apps if a["desk"] != "closed"]
    checkins_due = sum(1 for a in open_apps if a["checkin_due"])
    lokpal_notice = None
    if lokpal_row is not None:
        is_scam = (lokpal_row["scam_risk"] or "none") == "high"
        flags = json.loads((lokpal_row["scam_flags_json"] if is_scam else lokpal_row["ghost_flags_json"]) or "[]")
        lokpal_notice = {
            "job_id": lokpal_row["id"],
            "title": lokpal_row["title"],
            "company": lokpal_row["company"],
            "kind": "scam" if is_scam else "ghost",
            "reason": (flags[0] if flags else ""),
        }

    profile_configured = bool(
        (profile.get("resume_text") or "").strip()
        or (profile.get("email") or "").strip()
        or (profile.get("full_name") or "").strip() not in ("", "Director", "Job Seeker", "You")
        or (profile.get("memory_notes") or "").strip()
    )

    return {
        "agents": agents,
        "tokens": tokens,
        "latest_hunt": serialize_hunt_run_row(latest_hunt_row),
        "counts": {
            "jobs_total": jobs_total,
            "jobs_today": jobs_today,
            "jobs_saved": jobs_saved,
            "ask_me_pending": ask_me_pending,
            "strong_today": strong_today,
            "jobs_applied": jobs_applied,
            "applications_open": len(open_apps),  # v7
            "checkins_due": checkins_due,  # v7
        },
        # v7 Morning Gazette
        "gazette": {
            "scams_today": scams_today,
            "ghosts_today": ghosts_today,
            "untriaged_today": new_today_untriaged,
            "pending_files": [
                {
                    "job_id": a["job_id"],
                    "title": a["title"],
                    "company": a["company"],
                    "stage": a["stage"],
                    "days_in_stage": a["days_in_stage"],
                    "checkin_due": a["checkin_due"],
                }
                for a in open_apps[:4]
            ],
            "lokpal_notice": lokpal_notice,
        },
        "strong_match_score": STRONG_MATCH_SCORE,
        "top_today": [
            {
                "id": r["id"],
                "title": r["title"],
                "company": r["company"],
                "location": r["location"] or "",
                "match_score": int(r["match_score"] or 0),
                "fit_score": None if r["fit_score"] is None else int(r["fit_score"]),
            }
            for r in top_rows
        ],
        "harness": {
            "antigravity_ready": bool(harness_status["antigravity"]["installed"]),
            "claude_code_ready": bool(harness_status["claude_code"]["installed"]),
            "gemini_api_ready": bool(harness_status.get("gemini_api", {}).get("installed")),
            "openai_api_ready": bool(harness_status.get("openai_api", {}).get("installed")),
            "anthropic_api_ready": bool(harness_status.get("anthropic_api", {}).get("installed")),
        },
        "profile_configured": profile_configured,
    }


# ---------------------------------------------------------------------------
# 3. Agents & Model Harness
# ---------------------------------------------------------------------------


def _recommended_models_for_provider(provider: str, provider_status: dict[str, Any]) -> dict[str, str]:
    """Return sensible default model IDs per office agent for a given provider."""
    detected_ids = [
        str(m.get("id", "")).strip()
        for m in (provider_status.get("models") or [])
        if isinstance(m, dict) and str(m.get("id", "")).strip()
    ]
    if provider in ("antigravity", "claude_code"):
        # Plan-aware: Antigravity uses the account's live `agy models` list, Claude Code its plan tier.
        from app.harness import model_selection as ms

        picks = ms.recommended_models(provider, refresh=True)
        if picks:
            return picks
        if provider == "claude_code":
            return ms.pick_claude_models("")
        fallback = detected_ids[0] if detected_ids else "gemini-4-neon-medium"
        return {"vidhayak_ji": fallback, "collector_sahab": fallback, "pa_sir": fallback}
    if provider == "gemini_api":
        return {
            "vidhayak_ji": "gemini-2.5-flash",
            "collector_sahab": "gemini-2.5-flash",
            "pa_sir": "gemini-2.5-flash",
        }
    if provider == "openai_api":
        return {
            "vidhayak_ji": "gpt-4o-mini",
            "collector_sahab": "gpt-4o-mini",
            "pa_sir": "gpt-4o-mini",
        }
    if provider == "anthropic_api":
        return {
            "vidhayak_ji": "claude-sonnet-4-5",
            "collector_sahab": "claude-haiku-4-5",
            "pa_sir": "claude-sonnet-4-5",
        }
    fallback = detected_ids[0] if detected_ids else "default"
    return {"vidhayak_ji": fallback, "collector_sahab": fallback, "pa_sir": fallback}


@router.post("/agents/auto-configure-models", dependencies=[Depends(require_auth)])
async def auto_configure_agent_models() -> dict[str, Any]:
    """Re-detect the user's CLI plan and give each (unpinned) agent the best model it allows."""
    from app.harness.model_selection import sync_agent_models

    changes = await asyncio.to_thread(sync_agent_models, refresh=True, force_recommend=True)
    agents = get_all_agents()
    for a in agents:
        await event_bus.publish(
            "agent_status",
            {
                "agent_id": a["id"],
                "status": a["status"],
                "current_task": a["current_task"],
                "last_error": a["last_error"],
                "cli_provider": a["cli_provider"],
                "model_id": a["model_id"],
            },
        )
    return {"ok": True, "changes": changes, "agents": agents}


@router.get("/agents", dependencies=[Depends(require_auth)])
async def list_agents() -> list[dict[str, Any]]:
    return get_all_agents()


@router.post("/agents/switch-provider", dependencies=[Depends(require_auth)])
async def switch_all_agents_provider(body: SwitchAllAgentsProviderRequest) -> dict[str, Any]:
    """Switch all 3 office agents at once to an installed local CLI or configured BYOK API provider."""
    status_map = await asyncio.to_thread(harness_manager.get_status, True)
    provider_status = status_map.get(body.cli_provider) or {}
    if not provider_status.get("installed"):
        if body.cli_provider == "antigravity":
            raise HTTPException(
                status_code=400,
                detail="Antigravity CLI (agy) is not detected on this PC yet. Install it or set its binary path below, then click Re-detect CLIs.",
            )
        if body.cli_provider == "claude_code":
            raise HTTPException(
                status_code=400,
                detail="Claude Code (claude) is not detected on this PC yet. Install it or set its binary path below, then click Re-detect CLIs.",
            )
        raise HTTPException(
            status_code=400,
            detail=f"No API key is saved for {body.cli_provider} yet. Save an API key first.",
        )

    if body.model_id is not None and body.model_id.strip():
        trimmed_model = body.model_id.strip()
        if not _MODEL_ID_RE.fullmatch(trimmed_model):
            raise HTTPException(
                status_code=400,
                detail="Invalid model_id. Must start with alphanumeric and contain only letters, digits, '.', '_', ':', '/', '-'.",
            )
        target_models = {
            "vidhayak_ji": trimmed_model,
            "collector_sahab": trimmed_model,
            "pa_sir": trimmed_model,
        }
    else:
        target_models = await asyncio.to_thread(
            _recommended_models_for_provider, body.cli_provider, provider_status
        )

    conn = get_connection()
    try:
        with conn:
            for agent_id in ("vidhayak_ji", "collector_sahab", "pa_sir"):
                conn.execute(
                    """
                    UPDATE agents
                    SET cli_provider = ?, model_id = ?, last_error = '', updated_at = datetime('now')
                    WHERE id = ?
                    """,
                    (body.cli_provider, target_models[agent_id], agent_id),
                )
    finally:
        conn.close()

    from app.harness.model_selection import set_model_pinned

    explicit_model = bool(body.model_id and body.model_id.strip())
    for agent_id in ("vidhayak_ji", "collector_sahab", "pa_sir"):
        set_model_pinned(agent_id, explicit_model)

    updated_agents = get_all_agents()
    for updated in updated_agents:
        await event_bus.publish(
            "agent_status",
            {
                "agent_id": updated["id"],
                "status": updated["status"],
                "current_task": updated["current_task"],
                "last_error": updated["last_error"],
                "cli_provider": updated["cli_provider"],
                "model_id": updated["model_id"],
            },
        )
    return {
        "ok": True,
        "cli_provider": body.cli_provider,
        "agents": updated_agents,
    }


@router.patch("/agents/{agent_id}", dependencies=[Depends(require_auth)])
async def patch_agent(agent_id: str, body: AgentPatchRequest) -> dict[str, Any]:
    try:
        existing = get_agent(agent_id)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"Agent '{agent_id}' not found.")

    new_provider = body.cli_provider or existing["cli_provider"]
    new_model = (body.model_id if body.model_id is not None else existing["model_id"]).strip()
    if not new_model or not _MODEL_ID_RE.fullmatch(new_model):
        raise HTTPException(
            status_code=400,
            detail="Invalid model_id. Must start with alphanumeric and contain only letters, digits, '.', '_', ':', '/', '-'.",
        )

    conn = get_connection()
    try:
        conn.execute(
            """
            UPDATE agents
            SET cli_provider = ?, model_id = ?, last_error = '', updated_at = datetime('now')
            WHERE id = ?
            """,
            (new_provider, new_model, agent_id),
        )
        conn.commit()
    finally:
        conn.close()

    if body.model_id is not None:
        from app.harness.model_selection import set_model_pinned

        # A hand-picked model is kept until the user's plan stops including it
        set_model_pinned(agent_id, True)

    updated = get_agent(agent_id)
    await event_bus.publish(
        "agent_status",
        {
            "agent_id": updated["id"],
            "status": updated["status"],
            "current_task": updated["current_task"],
            "last_error": updated["last_error"],
            "cli_provider": updated["cli_provider"],
            "model_id": updated["model_id"],
        },
    )
    return updated


@router.post("/agents/{agent_id}/ping", dependencies=[Depends(require_auth)])
async def ping_agent(agent_id: str) -> dict[str, Any]:
    try:
        agent = get_agent(agent_id)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"Agent '{agent_id}' not found.")

    prompt = (
        f"You are {agent['display_name']} ({agent['role']}) in the Yuva Sangrakshan Yojana office. "
        "Reply with one crisp sentence confirming you are online and ready for duty."
    )
    res = await harness_manager.invoke_agent(
        agent_id=agent_id,
        prompt=prompt,
        task_label="Model Ping",
        timeout_sec=60,
    )
    return {
        "ok": res.ok,
        "agent_id": agent_id,
        "cli_provider": agent["cli_provider"],
        "model_id": agent["model_id"],
        "reply": res.text,
        "latency_ms": res.duration_ms,
        "input_tokens": res.input_tokens,
        "output_tokens": res.output_tokens,
        "total_tokens": res.total_tokens,
        "estimated": res.estimated,
        "error": res.error,
    }


@router.get("/harness/status", dependencies=[Depends(require_auth)])
async def get_harness_status(refresh: bool = Query(False)) -> dict[str, Any]:
    return await asyncio.to_thread(harness_manager.get_status, refresh)


# ---------------------------------------------------------------------------
# 4. Settings
# ---------------------------------------------------------------------------


@router.get("/settings", dependencies=[Depends(require_auth)])
async def get_settings() -> dict[str, str]:
    all_settings = get_all_settings()
    return {k: v for k, v in all_settings.items() if k in ALLOWED_SETTINGS_KEYS}


@router.get("/secrets/status", dependencies=[Depends(require_auth)])
async def secrets_status() -> dict[str, Any]:
    return await asyncio.to_thread(get_secrets_status)


@router.patch("/secrets", dependencies=[Depends(require_auth)])
async def patch_secrets(body: SecretsPatchRequest) -> dict[str, Any]:
    updates: dict[str, str | None] = {}
    if body.gemini_api_key is not None:
        updates["gemini_api_key"] = body.gemini_api_key
    if body.openai_api_key is not None:
        updates["openai_api_key"] = body.openai_api_key
    if body.anthropic_api_key is not None:
        updates["anthropic_api_key"] = body.anthropic_api_key
    if body.openai_base_url is not None:
        base_url = body.openai_base_url.strip()
        if base_url:
            # v6 India: Ollama / LM Studio run on localhost or the LAN, so allow private hosts here
            base_url = _validate_llm_base_url(base_url)
        updates["openai_base_url"] = base_url
    return await asyncio.to_thread(update_secrets, updates)


@router.patch("/settings", dependencies=[Depends(require_auth)])
async def patch_settings(payload: dict[str, Any] = Body(...)) -> dict[str, str]:
    validated: dict[str, str] = {}
    for key, val in payload.items():
        validated[str(key)] = _validate_setting_value(str(key), val)
    for key, clean_val in validated.items():
        if key == "schedule_time":
            await _apply_schedule_time(clean_val)
        else:
            set_setting(key, clean_val)
    if "start_on_boot" in validated:
        try:
            await asyncio.to_thread(set_windows_startup, validated["start_on_boot"] == "true")
        except Exception as exc:
            raise HTTPException(status_code=500, detail=f"Failed to update Windows startup setting: {exc}")
    all_settings = get_all_settings()
    return {k: v for k, v in all_settings.items() if k in ALLOWED_SETTINGS_KEYS}


# ---------------------------------------------------------------------------
# 5. Profile, Resume & Watchlist
# ---------------------------------------------------------------------------


@router.get("/profile", dependencies=[Depends(require_auth)])
async def get_profile() -> dict[str, Any]:
    return get_profile_dict()


@router.put("/profile")
async def put_profile(
    body: ProfilePutRequest,
    auth_user: dict[str, Any] = Depends(require_auth),
) -> dict[str, Any]:
    current = get_profile_dict()
    full_name = body.full_name if body.full_name is not None else current["full_name"]
    email = body.email if body.email is not None else current["email"]
    years_experience = body.years_experience if body.years_experience is not None else current["years_experience"]
    target_roles = body.target_roles if body.target_roles is not None else current["target_roles"]
    industry = (body.industry if body.industry is not None else current.get("industry") or "").strip()
    core_skills = body.core_skills if body.core_skills is not None else current["core_skills"]
    preferred_locations = (
        body.preferred_locations if body.preferred_locations is not None else current["preferred_locations"]
    )
    work_modes = body.work_modes if body.work_modes is not None else current["work_modes"]
    opportunity_types = (
        body.opportunity_types
        if body.opportunity_types is not None and len(body.opportunity_types) > 0
        else current.get("opportunity_types") or ["job", "internship"]
    )
    salary_expectation = (
        body.salary_expectation if body.salary_expectation is not None else current["salary_expectation"]
    )
    excluded_keywords = (
        body.excluded_keywords if body.excluded_keywords is not None else current["excluded_keywords"]
    )
    resume_filename = body.resume_filename if body.resume_filename is not None else current["resume_filename"]
    resume_text = body.resume_text if body.resume_text is not None else current["resume_text"]
    memory_notes = body.memory_notes if body.memory_notes is not None else current["memory_notes"]

    conn = get_connection()
    try:
        conn.execute(
            """
            UPDATE user_profile
            SET full_name = ?,
                email = ?,
                years_experience = ?,
                target_roles_json = ?,
                industry = ?,
                core_skills_json = ?,
                preferred_locations_json = ?,
                work_modes_json = ?,
                opportunity_types_json = ?,
                salary_expectation = ?,
                excluded_keywords_json = ?,
                resume_filename = ?,
                resume_text = ?,
                memory_notes = ?,
                updated_at = datetime('now')
            WHERE id = 1
            """,
            (
                full_name,
                email,
                float(years_experience),
                json.dumps(target_roles, ensure_ascii=False),
                industry,
                json.dumps(core_skills, ensure_ascii=False),
                json.dumps(preferred_locations, ensure_ascii=False),
                json.dumps(work_modes, ensure_ascii=False),
                json.dumps(opportunity_types, ensure_ascii=False),
                salary_expectation,
                json.dumps(excluded_keywords, ensure_ascii=False),
                resume_filename,
                resume_text,
                memory_notes,
            ),
        )
        clean_full_name = (full_name or "").strip()
        if clean_full_name:
            uid = auth_user.get("id")
            if uid and uid != "service":
                conn.execute(
                    "UPDATE auth_users SET full_name = ? WHERE id = ?",
                    (clean_full_name, uid),
                )
            else:
                conn.execute(
                    "UPDATE auth_users SET full_name = ? WHERE id = 'usr-local-desktop'",
                    (clean_full_name,),
                )
        conn.commit()
    finally:
        conn.close()
    return get_profile_dict()


@router.post("/profile/resume", dependencies=[Depends(require_auth)])
async def upload_resume(file: UploadFile = File(...)) -> dict[str, Any]:
    safe_filename = Path(file.filename or "resume.txt").name
    raw_bytes = await file.read(MAX_RESUME_BYTES + 1)
    if not raw_bytes:
        raise HTTPException(status_code=400, detail="Uploaded resume file is empty.")
    if len(raw_bytes) > MAX_RESUME_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Resume file exceeds maximum allowed size of 10 MB.",
        )

    try:
        parsed_text = await asyncio.to_thread(_parse_resume_bytes, safe_filename, raw_bytes)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Failed to parse resume '{safe_filename}': {exc}")

    # v6 ats: keep the original file so ATS Readiness can run layout checks on the real PDF/DOCX
    try:
        from app.ats.service import save_original_resume

        await asyncio.to_thread(save_original_resume, safe_filename, raw_bytes)
    except Exception:
        logger.exception("Could not store original resume for ATS checks")

    conn = get_connection()
    try:
        conn.execute(
            """
            UPDATE user_profile
            SET resume_filename = ?, resume_text = ?, updated_at = datetime('now')
            WHERE id = 1
            """,
            (safe_filename, parsed_text),
        )
        conn.commit()
    finally:
        conn.close()

    profile = get_profile_dict()
    profile["parsed_chars"] = len(parsed_text)
    return profile


@router.get("/watchlist", dependencies=[Depends(require_auth)])
async def list_watchlist() -> list[dict[str, Any]]:
    conn = get_connection()
    try:
        rows = conn.execute("SELECT * FROM watchlist_sources ORDER BY id ASC").fetchall()
        return [serialize_watchlist_row(r) for r in rows]
    finally:
        conn.close()


@router.post("/watchlist", status_code=status.HTTP_201_CREATED, dependencies=[Depends(require_auth)])
async def create_watchlist_source(body: WatchlistCreateRequest) -> dict[str, Any]:
    c_name, slug_or_url = _validate_watchlist_fields(body.company_name, body.ats_type, body.board_slug_or_url)
    conn = get_connection()
    try:
        try:
            cur = conn.execute(
                """
                INSERT INTO watchlist_sources (company_name, ats_type, board_slug_or_url, enabled)
                VALUES (?, ?, ?, ?)
                """,
                (c_name, body.ats_type, slug_or_url, 1 if body.enabled else 0),
            )
            conn.commit()
        except sqlite3.IntegrityError:
            raise HTTPException(
                status_code=409,
                detail=f"Watchlist source ({body.ats_type}: {slug_or_url}) already exists.",
            )
        row = conn.execute("SELECT * FROM watchlist_sources WHERE id = ?", (cur.lastrowid,)).fetchone()
        return serialize_watchlist_row(row)
    finally:
        conn.close()


@router.patch("/watchlist/{item_id}", dependencies=[Depends(require_auth)])
async def patch_watchlist_source(item_id: int, body: WatchlistPatchRequest) -> dict[str, Any]:
    conn = get_connection()
    try:
        existing = conn.execute("SELECT * FROM watchlist_sources WHERE id = ?", (item_id,)).fetchone()
        if existing is None:
            raise HTTPException(status_code=404, detail=f"Watchlist source {item_id} not found.")

        raw_name = body.company_name if body.company_name is not None else existing["company_name"]
        ats_type = body.ats_type if body.ats_type is not None else existing["ats_type"]
        raw_slug = body.board_slug_or_url if body.board_slug_or_url is not None else existing["board_slug_or_url"]
        company_name, board_slug = _validate_watchlist_fields(raw_name, ats_type, raw_slug)
        enabled = (1 if body.enabled else 0) if body.enabled is not None else int(existing["enabled"])

        try:
            conn.execute(
                """
                UPDATE watchlist_sources
                SET company_name = ?, ats_type = ?, board_slug_or_url = ?, enabled = ?
                WHERE id = ?
                """,
                (company_name, ats_type, board_slug, enabled, item_id),
            )
            conn.commit()
        except sqlite3.IntegrityError:
            raise HTTPException(
                status_code=409,
                detail=f"Watchlist source ({ats_type}: {board_slug}) already exists.",
            )
        row = conn.execute("SELECT * FROM watchlist_sources WHERE id = ?", (item_id,)).fetchone()
        return serialize_watchlist_row(row)
    finally:
        conn.close()


@router.delete("/watchlist/{item_id}", dependencies=[Depends(require_auth)])
async def delete_watchlist_source(item_id: int) -> dict[str, bool]:
    conn = get_connection()
    try:
        cur = conn.execute("DELETE FROM watchlist_sources WHERE id = ?", (item_id,))
        conn.commit()
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail=f"Watchlist source {item_id} not found.")
        return {"ok": True}
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# 6. Morning Hunt Pipeline
# ---------------------------------------------------------------------------


class HuntStopRequest(BaseModel):
    run_id: str | None = None


@router.post("/hunt/stop", dependencies=[Depends(require_auth)])
async def stop_morning_hunt(body: HuntStopRequest | None = Body(default=None)) -> dict[str, Any]:
    """Stop the running Morning Hunt. Jobs already saved are kept; the run is marked 'stopped'."""
    from app.harness import hunt_control
    from app.pipeline.morning_hunt import _finalize_stopped
    from app.platform.headless_lock import is_headless_hunt_running

    def _running_row(run_id: str | None) -> sqlite3.Row | None:
        conn = get_connection()
        try:
            if run_id:
                return conn.execute(
                    "SELECT * FROM hunt_runs WHERE id = ? AND status = 'running'", (run_id,)
                ).fetchone()
            return conn.execute(
                "SELECT * FROM hunt_runs WHERE status = 'running' ORDER BY started_at DESC LIMIT 1"
            ).fetchone()
        finally:
            conn.close()

    row = _running_row(body.run_id if body else None)
    if row is None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="No Morning Hunt is running right now.")
    run_id = str(row["id"])

    in_this_process = hunt_control.request_stop(run_id)
    # In-process hunts stop within a moment; a headless (Windows Task) hunt notices within ~1.5 s.
    for _ in range(40):
        await asyncio.sleep(0.25)
        if _running_row(run_id) is None:
            break
    else:
        if not in_this_process and not is_headless_hunt_running():
            # Nothing is actually running it (left over from a crash): close it out directly.
            await _finalize_stopped(run_id)
            if get_setting(hunt_control.STOP_SETTING_KEY, "") == run_id:
                set_setting(hunt_control.STOP_SETTING_KEY, "")

    conn = get_connection()
    try:
        final = conn.execute("SELECT * FROM hunt_runs WHERE id = ?", (run_id,)).fetchone()
    finally:
        conn.close()
    out = serialize_hunt_run_row(final) or {"id": run_id}
    out["stopping"] = out.get("status") == "running"
    return out


async def _execute_hunt_safe(
    run_id: str,
    trigger_type: str,
    hours_old: int,
    skip_jobspy: bool,
    skip_llm: bool,
    max_jobs_per_source: int,
) -> dict[str, Any]:
    try:
        from app.pipeline.morning_hunt import run_morning_hunt
    except ImportError as exc:
        err = f"Morning hunt pipeline module not yet available: {exc}"
        conn = get_connection()
        try:
            conn.execute(
                """
                UPDATE hunt_runs
                SET status = 'failed', current_step = 'failed', error_message = ?, finished_at = datetime('now')
                WHERE id = ?
                """,
                (err, run_id),
            )
            conn.commit()
            row = conn.execute("SELECT * FROM hunt_runs WHERE id = ?", (run_id,)).fetchone()
            return serialize_hunt_run_row(row) or {"id": run_id, "status": "failed", "error_message": err}
        finally:
            conn.close()

    try:
        return await run_morning_hunt(
            run_id=run_id,
            trigger_type=trigger_type,
            hours_old=hours_old,
            skip_jobspy=skip_jobspy,
            skip_llm=skip_llm,
            max_jobs_per_source=max_jobs_per_source,
        )
    except Exception as exc:
        err = str(exc)
        conn = get_connection()
        try:
            conn.execute(
                """
                UPDATE hunt_runs
                SET status = 'failed', current_step = 'failed', error_message = ?, finished_at = datetime('now')
                WHERE id = ?
                """,
                (err, run_id),
            )
            conn.commit()
            row = conn.execute("SELECT * FROM hunt_runs WHERE id = ?", (run_id,)).fetchone()
            out = serialize_hunt_run_row(row) or {"id": run_id, "status": "failed", "error_message": err}
        finally:
            conn.close()
        await event_bus.publish(
            "hunt_progress",
            {
                "run_id": run_id,
                "status": "failed",
                "current_step": "failed",
                "jobs_found": out.get("jobs_found", 0),
                "jobs_new": out.get("jobs_new", 0),
                "duplicates_skipped": out.get("duplicates_skipped", 0),
                "ask_me_created": out.get("ask_me_created", 0),
                "warnings": [err],
            },
        )
        return out


@router.post("/hunt/run", dependencies=[Depends(require_auth)])
async def trigger_morning_hunt(
    body: HuntRunRequest | None = Body(default=None),
    sync: bool = Query(False),
) -> JSONResponse:
    req = body or HuntRunRequest()
    run_sync = bool(sync or req.sync)

    hours_old = req.hours_old
    if hours_old is None:
        try:
            hours_old = int(get_setting("default_hours_old", "24"))
        except ValueError:
            hours_old = 24

    async with _HUNT_LOCK:
        conn = get_connection()
        try:
            active = conn.execute(
                "SELECT id FROM hunt_runs WHERE status = 'running' LIMIT 1"
            ).fetchone()
            if active is not None:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"A Morning Hunt ({active['id']}) is already running.",
                )

            run_id = str(uuid.uuid4())
            conn.execute(
                """
                INSERT INTO hunt_runs (id, trigger_type, status, current_step, hours_old)
                VALUES (?, ?, 'running', 'initializing', ?)
                """,
                (run_id, req.trigger_type, int(hours_old)),
            )
            conn.commit()
            row = conn.execute("SELECT * FROM hunt_runs WHERE id = ?", (run_id,)).fetchone()
            initial_run = serialize_hunt_run_row(row)
        finally:
            conn.close()

    await event_bus.publish(
        "hunt_progress",
        {
            "run_id": run_id,
            "status": "running",
            "current_step": "initializing",
            "jobs_found": 0,
            "jobs_new": 0,
            "duplicates_skipped": 0,
            "ask_me_created": 0,
            "warnings": [],
        },
    )

    if run_sync:
        final_run = await _execute_hunt_safe(
            run_id=run_id,
            trigger_type=req.trigger_type,
            hours_old=int(hours_old),
            skip_jobspy=req.skip_jobspy,
            skip_llm=req.skip_llm,
            max_jobs_per_source=req.max_jobs_per_source,
        )
        return JSONResponse(status_code=status.HTTP_200_OK, content=final_run)

    task = asyncio.create_task(
        _execute_hunt_safe(
            run_id=run_id,
            trigger_type=req.trigger_type,
            hours_old=int(hours_old),
            skip_jobspy=req.skip_jobspy,
            skip_llm=req.skip_llm,
            max_jobs_per_source=req.max_jobs_per_source,
        )
    )
    _BACKGROUND_TASKS.add(task)
    task.add_done_callback(_BACKGROUND_TASKS.discard)
    return JSONResponse(status_code=status.HTTP_202_ACCEPTED, content=initial_run)


@router.get("/hunt/runs", dependencies=[Depends(require_auth)])
async def list_hunt_runs(limit: int = Query(50, ge=1, le=200)) -> list[dict[str, Any]]:
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT * FROM hunt_runs ORDER BY started_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return [serialize_hunt_run_row(r) for r in rows if r is not None]
    finally:
        conn.close()


@router.get("/hunt/runs/{run_id}", dependencies=[Depends(require_auth)])
async def get_hunt_run(run_id: str) -> dict[str, Any]:
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM hunt_runs WHERE id = ?", (run_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail=f"Hunt run '{run_id}' not found.")
        return serialize_hunt_run_row(row) or {}
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# 7. Jobs Ledger & PA Sir Drawer
# ---------------------------------------------------------------------------


@router.get("/jobs", dependencies=[Depends(require_auth)])
async def list_jobs(
    q: str | None = Query(None),
    work_mode: str = Query("All"),
    exp_bucket: str = Query("all"),
    min_score: int = Query(0, ge=0, le=100),
    source: str = Query("All"),
    window: str = Query("all"),
    status_filter: str = Query("all", alias="status"),
    triage_bucket: str = Query("all"),
    opportunity_type: str = Query("all"),
    max_applicants: int | None = Query(None, ge=1, le=10000),
    scam: str = Query("all"),  # v6 Scam shield: all | hide_high | risky
    ghost: str = Query("all"),  # v7 Ghost-job signals: all | hide_likely | flagged
    sort_by: str = Query("score"),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
) -> dict[str, Any]:
    clauses: list[str] = []
    params: list[Any] = []

    if q and q.strip():
        pattern = f"%{q.strip().lower()}%"
        clauses.append(
            "(LOWER(j.title) LIKE ? OR LOWER(j.company) LIKE ? OR LOWER(j.core_skills_json) LIKE ? "
            "OR LOWER(j.match_summary) LIKE ? OR LOWER(j.normalized_role) LIKE ? OR LOWER(j.location) LIKE ?)"
        )
        params.extend([pattern, pattern, pattern, pattern, pattern, pattern])

    if work_mode and work_mode.lower() != "all":
        clauses.append("LOWER(j.work_mode) = ?")
        params.append(work_mode.lower())

    eb = (exp_bucket or "all").lower()
    if eb == "0-1":
        clauses.append(
            "(j.experience_min IS NOT NULL AND j.experience_min <= 1 AND COALESCE(j.experience_max, j.experience_min) <= 2.0)"
        )
    elif eb == "1-3":
        clauses.append(
            "(COALESCE(j.experience_min, 0) <= 3 AND COALESCE(j.experience_max, j.experience_min, 0) >= 1)"
        )
    elif eb == "3-5":
        clauses.append(
            "(COALESCE(j.experience_min, 0) <= 5 AND COALESCE(j.experience_max, j.experience_min, 0) >= 3)"
        )
    elif eb == "5+":
        clauses.append("(COALESCE(j.experience_max, j.experience_min, 0) >= 5)")

    if min_score > 0:
        clauses.append("j.match_score >= ?")
        params.append(min_score)

    if source and source.lower() != "all":
        clauses.append("LOWER(j.source) LIKE ?")
        params.append(f"%{source.strip().lower()}%")

    cutoff = _window_cutoff_utc(window)
    if cutoff is not None:
        clauses.append("j.scraped_at >= ?")
        params.append(cutoff)

    if status_filter and status_filter.lower() != "all":
        clauses.append("j.status = ?")
        params.append(status_filter.lower())

    if triage_bucket and triage_bucket.lower() != "all":
        clauses.append("j.triage_bucket = ?")
        params.append(triage_bucket.lower())

    ot = (opportunity_type or "all").strip().lower()
    if ot in ("job", "internship"):
        clauses.append("j.opportunity_type = ?")
        params.append(ot)

    if max_applicants is not None:
        clauses.append("j.applicants_count IS NOT NULL AND j.applicants_count <= ?")
        params.append(int(max_applicants))

    # v6 Scam shield filter
    scam_mode = (scam or "all").strip().lower()
    if scam_mode == "hide_high":
        clauses.append("COALESCE(j.scam_risk, 'none') != 'high'")
    elif scam_mode == "risky":
        clauses.append("COALESCE(j.scam_risk, 'none') IN ('caution', 'high')")

    # v7 Ghost-job signals filter
    ghost_mode = (ghost or "all").strip().lower()
    if ghost_mode == "hide_likely":
        clauses.append("COALESCE(j.ghost_risk, 'none') != 'likely'")
    elif ghost_mode == "flagged":
        clauses.append("COALESCE(j.ghost_risk, 'none') IN ('maybe', 'likely')")

    sb = (sort_by or "score").strip().lower()
    if sb == "newest":
        order_sql = "ORDER BY COALESCE(j.posted_at, j.scraped_at) DESC, j.match_score DESC"
    elif sb == "fit":  # v6 ats: sort by quick Job Fit
        order_sql = "ORDER BY CASE WHEN j.fit_score IS NULL THEN 1 ELSE 0 END ASC, j.fit_score DESC, j.match_score DESC"
    elif sb == "applicants_asc":
        order_sql = "ORDER BY CASE WHEN j.applicants_count IS NULL THEN 1 ELSE 0 END ASC, j.applicants_count ASC, j.match_score DESC"
    else:
        order_sql = "ORDER BY j.match_score DESC, j.scraped_at DESC"

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""

    # v6 ats: lazily fill/refresh jobs.fit_score (cheap, no LLM; full refresh only when the resume changed)
    from app.ats.service import ensure_fit_scores

    await asyncio.to_thread(ensure_fit_scores)

    conn = get_connection()
    try:
        total = int(
            conn.execute(f"SELECT COUNT(*) AS c FROM jobs j {where_sql}", params).fetchone()["c"]
        )
        rows = conn.execute(
            f"""
            SELECT j.*,
                   EXISTS(SELECT 1 FROM job_drafts d WHERE d.job_id = j.id) AS has_draft,
                   EXISTS(SELECT 1 FROM tailored_resumes tr WHERE tr.job_id = j.id) AS has_tailored_resume
            FROM jobs j
            {where_sql}
            {order_sql}
            LIMIT ? OFFSET ?
            """,
            [*params, limit, offset],
        ).fetchall()
        items = [serialize_job_row(r) for r in rows]
        return {"items": items, "total": total}
    finally:
        conn.close()


@router.get("/jobs/{job_id}", dependencies=[Depends(require_auth)])
async def get_job_detail(job_id: str) -> dict[str, Any]:
    conn = get_connection()
    try:
        row = conn.execute(
            """
            SELECT j.*,
                   EXISTS(SELECT 1 FROM job_drafts d WHERE d.job_id = j.id) AS has_draft,
                   EXISTS(SELECT 1 FROM tailored_resumes tr WHERE tr.job_id = j.id) AS has_tailored_resume
            FROM jobs j
            WHERE j.id = ?
            """,
            (job_id,),
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found.")
        draft_row = conn.execute("SELECT * FROM job_drafts WHERE job_id = ?", (job_id,)).fetchone()
        tailored_row = conn.execute("SELECT * FROM tailored_resumes WHERE job_id = ?", (job_id,)).fetchone()
        detail = serialize_job_row(row, include_raw=True)
        detail["draft"] = serialize_draft_row(draft_row)
        detail["tailored_resume"] = serialize_tailored_resume_row(tailored_row)
        return detail
    finally:
        conn.close()


@router.post("/jobs/{job_id}/check-applicants", dependencies=[Depends(require_auth)])
async def check_job_applicants(job_id: str) -> dict[str, Any]:
    conn = get_connection()
    try:
        row = conn.execute(
            """
            SELECT j.*, EXISTS(SELECT 1 FROM job_drafts d WHERE d.job_id = j.id) AS has_draft
            FROM jobs j WHERE j.id = ?
            """,
            (job_id,),
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found.")
        apply_url = str(row["apply_url"] or "")
    finally:
        conn.close()

    cnt, disp = await fetch_linkedin_applicants(apply_url)
    conn = get_connection()
    try:
        if disp:
            conn.execute(
                "UPDATE jobs SET applicants_count = ?, applicants_display = ? WHERE id = ?",
                (cnt, disp, job_id),
            )
            conn.commit()
        updated_row = conn.execute(
            """
            SELECT j.*, EXISTS(SELECT 1 FROM job_drafts d WHERE d.job_id = j.id) AS has_draft
            FROM jobs j WHERE j.id = ?
            """,
            (job_id,),
        ).fetchone()
        return serialize_job_row(updated_row)
    finally:
        conn.close()


@router.post("/feedback", dependencies=[Depends(require_auth)])
async def submit_feedback(body: FeedbackSubmitRequest) -> dict[str, Any]:
    """Relay anonymous feedback from desktop UI to the Vercel feedback endpoint (zero PII)."""
    msg = body.message.strip()
    if len(msg) < 5:
        raise HTTPException(status_code=400, detail="Please enter at least 5 characters of feedback.")

    payload = {
        "category": body.category,
        "message": msg,
        "source": "desktop-app",
        "app_version": APP_VERSION if body.include_version else "",
    }
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(FEEDBACK_ENDPOINT, json=payload)
        if resp.status_code >= 400:
            detail = "Feedback server rejected the request."
            try:
                err_json = resp.json()
                if isinstance(err_json, dict) and err_json.get("error"):
                    detail = str(err_json["error"])
            except Exception:
                pass
            raise HTTPException(status_code=502, detail=detail)
        data = resp.json() if resp.content else {}
        return {"ok": True, "id": data.get("id")}
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Could not reach feedback server (check internet connection): {exc}",
        )


@router.patch("/jobs/{job_id}", dependencies=[Depends(require_auth)])
async def patch_job_status(job_id: str, body: JobPatchRequest) -> dict[str, Any]:
    conn = get_connection()
    try:
        prev = conn.execute("SELECT status FROM jobs WHERE id = ?", (job_id,)).fetchone()
        cur = conn.execute("UPDATE jobs SET status = ? WHERE id = ?", (body.status, job_id))
        conn.commit()
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found.")
        # v7 Applications register: 'applied' opens a file; moving back before any reply closes it again
        from app.applications import service as applications

        applications.on_job_status_change(conn, job_id, prev["status"] if prev else None, body.status)
        row = conn.execute(
            """
            SELECT j.*,
                   EXISTS(SELECT 1 FROM job_drafts d WHERE d.job_id = j.id) AS has_draft
            FROM jobs j
            WHERE j.id = ?
            """,
            (job_id,),
        ).fetchone()
        return serialize_job_row(row)
    finally:
        conn.close()


@router.post("/jobs/{job_id}/pa-sir", dependencies=[Depends(require_auth)])
async def invoke_pa_sir_draft(
    job_id: str,
    body: PASirDraftRequest | None = Body(default=None),
) -> dict[str, Any]:
    conn = get_connection()
    try:
        exists = conn.execute("SELECT 1 FROM jobs WHERE id = ?", (job_id,)).fetchone()
    finally:
        conn.close()
    if exists is None:
        raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found.")

    try:
        from app.agents.pa_sir import generate_job_draft
    except ImportError as exc:
        raise HTTPException(
            status_code=503,
            detail=f"PA Sir agent module not yet available: {exc}",
        )

    req = body or PASirDraftRequest()
    try:
        return await generate_job_draft(job_id=job_id, custom_instruction=req.custom_instruction)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"PA Sir draft generation failed: {exc}")


@router.get("/jobs/{job_id}/tailor-resume", dependencies=[Depends(require_auth)])
async def get_tailored_resume(job_id: str) -> dict[str, Any]:
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM tailored_resumes WHERE job_id = ?", (job_id,)).fetchone()
    finally:
        conn.close()
    if row is None:
        raise HTTPException(status_code=404, detail=f"No tailored resume saved for job '{job_id}'.")
    return serialize_tailored_resume_row(row) or {}


@router.post("/jobs/{job_id}/tailor-resume", dependencies=[Depends(require_auth)])
async def create_tailored_resume(
    job_id: str,
    body: PASirDraftRequest | None = Body(default=None),
) -> dict[str, Any]:
    conn = get_connection()
    try:
        exists = conn.execute("SELECT 1 FROM jobs WHERE id = ?", (job_id,)).fetchone()
    finally:
        conn.close()
    if exists is None:
        raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found.")

    from app.agents.pa_sir import tailor_resume_for_job

    req = body or PASirDraftRequest()
    try:
        return await tailor_resume_for_job(job_id=job_id, custom_instruction=req.custom_instruction)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Resume tailoring failed: {exc}")


@router.put("/jobs/{job_id}/tailor-resume", dependencies=[Depends(require_auth)])
async def save_tailored_resume_edits(
    job_id: str,
    body: TailoredResumeUpdateRequest,
) -> dict[str, Any]:
    from app.agents.pa_sir import update_tailored_resume

    try:
        return update_tailored_resume(
            job_id=job_id,
            tailored_summary=body.tailored_summary,
            tailored_resume_markdown=body.tailored_resume_markdown,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.get("/jobs/{job_id}/tailor-resume/export", dependencies=[Depends(require_auth)])
async def export_tailored_resume(
    job_id: str,
    format: Literal["docx", "pdf", "md"] = Query("docx"),
) -> Response:
    conn = get_connection()
    try:
        job_row = conn.execute("SELECT title, company FROM jobs WHERE id = ?", (job_id,)).fetchone()
        tr_row = conn.execute("SELECT * FROM tailored_resumes WHERE job_id = ?", (job_id,)).fetchone()
    finally:
        conn.close()

    if job_row is None:
        raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found.")
    if tr_row is None:
        raise HTTPException(status_code=404, detail="Generate a tailored resume first before exporting.")

    profile = get_profile_dict()
    full_name = (profile.get("full_name") or "").strip() or "Candidate"
    company = str(job_row["company"] or "Company")
    role = str(tr_row["target_role"] or job_row["title"] or "Role")
    summary = str(tr_row["tailored_summary"] or "")
    markdown = str(tr_row["tailored_resume_markdown"] or "")

    slug_base = re.sub(r"[^A-Za-z0-9]+", "_", f"{full_name}_{company}_{role}").strip("_")[:64] or "tailored_resume"

    from app.agents.resume_export import build_resume_docx_bytes, build_resume_pdf_bytes

    if format == "md":
        content = markdown.encode("utf-8")
        return Response(
            content=content,
            media_type="text/markdown; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{slug_base}.md"'},
        )
    if format == "pdf":
        pdf_bytes = await asyncio.to_thread(
            build_resume_pdf_bytes,
            full_name=full_name,
            target_role=role,
            company=company,
            tailored_summary=summary,
            resume_markdown=markdown,
        )
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{slug_base}.pdf"'},
        )

    docx_bytes = await asyncio.to_thread(
        build_resume_docx_bytes,
        full_name=full_name,
        target_role=role,
        company=company,
        tailored_summary=summary,
        resume_markdown=markdown,
    )
    return Response(
        content=docx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f'attachment; filename="{slug_base}.docx"'},
    )


# ---------------------------------------------------------------------------
# 8. Ask Me Inbox (Vidhayak Ji Escalations)
# ---------------------------------------------------------------------------


@router.get("/ask-me", dependencies=[Depends(require_auth)])
async def list_ask_me(
    window: str = Query("all"),
    status_filter: str = Query("pending", alias="status"),
) -> dict[str, Any]:
    conn = get_connection()
    try:
        base_clauses: list[str] = []
        base_params: list[Any] = []
        st = (status_filter or "pending").lower()
        if st == "resolved":
            base_clauses.append("a.status IN ('approved', 'saved', 'dismissed')")
        elif st != "all":
            base_clauses.append("a.status = ?")
            base_params.append(st)

        base_where = f"WHERE {' AND '.join(base_clauses)}" if base_clauses else ""

        today_cut = _window_cutoff_utc("today") or ""
        h24_cut = _window_cutoff_utc("24h") or ""
        h48_cut = _window_cutoff_utc("48h") or ""
        d7_cut = _window_cutoff_utc("7d") or ""

        count_row = conn.execute(
            f"""
            SELECT
                COALESCE(SUM(CASE WHEN a.created_at >= ? THEN 1 ELSE 0 END), 0) AS today_c,
                COALESCE(SUM(CASE WHEN a.created_at >= ? THEN 1 ELSE 0 END), 0) AS h24_c,
                COALESCE(SUM(CASE WHEN a.created_at >= ? THEN 1 ELSE 0 END), 0) AS h48_c,
                COALESCE(SUM(CASE WHEN a.created_at >= ? THEN 1 ELSE 0 END), 0) AS d7_c,
                COUNT(*) AS all_c
            FROM ask_me_items a
            {base_where}
            """,
            [today_cut, h24_cut, h48_cut, d7_cut, *base_params],
        ).fetchone()

        counts = {
            "today": int(count_row["today_c"]),
            "h24": int(count_row["h24_c"]),
            "h48": int(count_row["h48_c"]),
            "d7": int(count_row["d7_c"]),
            "all": int(count_row["all_c"]),
        }

        query_clauses = list(base_clauses)
        query_params = list(base_params)
        cutoff = _window_cutoff_utc(window)
        if cutoff is not None:
            query_clauses.append("a.created_at >= ?")
            query_params.append(cutoff)
        where_sql = f"WHERE {' AND '.join(query_clauses)}" if query_clauses else ""

        rows = conn.execute(
            f"""
            SELECT
                a.id AS a_id,
                a.job_id AS a_job_id,
                a.agent_id AS a_agent_id,
                a.title AS a_title,
                a.question AS a_question,
                a.recommendation AS a_recommendation,
                a.status AS a_status,
                a.created_at AS a_created_at,
                a.resolved_at AS a_resolved_at,
                j.id AS j_id,
                j.title AS j_title,
                j.normalized_role AS j_normalized_role,
                j.company AS j_company,
                j.location AS j_location,
                j.work_mode AS j_work_mode,
                j.experience_min AS j_experience_min,
                j.experience_max AS j_experience_max,
                j.seniority AS j_seniority,
                j.salary_display AS j_salary_display,
                j.source AS j_source,
                j.source_layer AS j_source_layer,
                j.apply_url AS j_apply_url,
                j.description_clean AS j_description_clean,
                j.core_skills_json AS j_core_skills_json,
                j.red_flags_json AS j_red_flags_json,
                j.match_score AS j_match_score,
                j.match_summary AS j_match_summary,
                j.triage_bucket AS j_triage_bucket,
                j.status AS j_status,
                j.hunt_run_id AS j_hunt_run_id,
                j.posted_at AS j_posted_at,
                j.scraped_at AS j_scraped_at,
                j.classified_at AS j_classified_at,
                EXISTS(SELECT 1 FROM job_drafts d WHERE d.job_id = j.id) AS j_has_draft
            FROM ask_me_items a
            LEFT JOIN jobs j ON j.id = a.job_id
            {where_sql}
            ORDER BY a.created_at DESC
            LIMIT 200
            """,
            query_params,
        ).fetchall()

        items: list[dict[str, Any]] = []
        for r in rows:
            d = dict(r)
            job_obj = None
            if d.get("j_id") is not None:
                job_obj = serialize_job_row(
                    {
                        "id": d["j_id"],
                        "title": d["j_title"],
                        "normalized_role": d["j_normalized_role"],
                        "company": d["j_company"],
                        "location": d["j_location"],
                        "work_mode": d["j_work_mode"],
                        "experience_min": d["j_experience_min"],
                        "experience_max": d["j_experience_max"],
                        "seniority": d["j_seniority"],
                        "salary_display": d["j_salary_display"],
                        "source": d["j_source"],
                        "source_layer": d["j_source_layer"],
                        "apply_url": d["j_apply_url"],
                        "description_clean": d["j_description_clean"],
                        "core_skills_json": d["j_core_skills_json"],
                        "red_flags_json": d["j_red_flags_json"],
                        "match_score": d["j_match_score"],
                        "match_summary": d["j_match_summary"],
                        "triage_bucket": d["j_triage_bucket"],
                        "status": d["j_status"],
                        "hunt_run_id": d["j_hunt_run_id"],
                        "posted_at": d["j_posted_at"],
                        "scraped_at": d["j_scraped_at"],
                        "classified_at": d["j_classified_at"],
                        "has_draft": d["j_has_draft"],
                    }
                )
            items.append(
                {
                    "id": d["a_id"],
                    "job_id": d["a_job_id"],
                    "agent_id": d["a_agent_id"],
                    "title": d["a_title"],
                    "question": d["a_question"],
                    "recommendation": d.get("a_recommendation") or "",
                    "status": d["a_status"],
                    "created_at": normalize_utc_ts(d["a_created_at"]),
                    "resolved_at": normalize_utc_ts(d.get("a_resolved_at")),
                    "job": job_obj,
                }
            )
        return {"items": items, "counts": counts}
    finally:
        conn.close()


async def _prepare_application_kit(job_id: str) -> None:
    """v6.1.0: 'Prepare application' on an Ask Me card runs PA Sir's draft in the background."""
    try:
        from app.agents.pa_sir import generate_job_draft

        await generate_job_draft(job_id=job_id)
        await event_bus.publish("application_kit_ready", {"job_id": job_id})
    except Exception as exc:  # never crash the server over a background draft
        logger.warning("Application kit for job %s failed: %s", job_id, exc)
        await event_bus.publish("application_kit_failed", {"job_id": job_id, "error": str(exc)[:300]})


@router.patch("/ask-me/{item_id}", dependencies=[Depends(require_auth)])
async def resolve_ask_me(item_id: str, body: AskMePatchRequest) -> dict[str, Any]:
    action_to_ask_status = {
        "approve": "approved",
        "save": "saved",
        "dismiss": "dismissed",
    }
    action_to_job_status = {
        "approve": "saved",
        "save": "saved",
        "dismiss": "dismissed",
    }
    new_ask_status = action_to_ask_status[body.action]
    new_job_status = action_to_job_status[body.action]

    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM ask_me_items WHERE id = ?", (item_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail=f"Ask Me item '{item_id}' not found.")

        job_id = row["job_id"]
        conn.execute(
            """
            UPDATE ask_me_items
            SET status = ?, resolved_at = datetime('now')
            WHERE id = ?
            """,
            (new_ask_status, item_id),
        )
        conn.execute("UPDATE jobs SET status = ? WHERE id = ?", (new_job_status, job_id))
        conn.commit()

        # v6.1.0: approve = save + have PA Sir prepare the application kit (unless one exists already)
        kit_queued = False
        if body.action == "approve":
            has_draft = conn.execute("SELECT 1 FROM job_drafts WHERE job_id = ?", (job_id,)).fetchone()
            if has_draft is None:
                task = asyncio.create_task(_prepare_application_kit(job_id))
                _BACKGROUND_TASKS.add(task)
                task.add_done_callback(_BACKGROUND_TASKS.discard)
                kit_queued = True

        updated = dict(conn.execute("SELECT * FROM ask_me_items WHERE id = ?", (item_id,)).fetchone())
        job_row = conn.execute(
            """
            SELECT j.*,
                   EXISTS(SELECT 1 FROM job_drafts d WHERE d.job_id = j.id) AS has_draft
            FROM jobs j
            WHERE j.id = ?
            """,
            (job_id,),
        ).fetchone()
        return {
            "id": updated["id"],
            "job_id": updated["job_id"],
            "agent_id": updated["agent_id"],
            "title": updated["title"],
            "question": updated["question"],
            "recommendation": updated.get("recommendation") or "",
            "status": updated["status"],
            "created_at": normalize_utc_ts(updated["created_at"]),
            "resolved_at": normalize_utc_ts(updated.get("resolved_at")),
            "job": serialize_job_row(job_row) if job_row is not None else None,
            "kit_queued": kit_queued,
        }
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# 9. Bottom Command Bar Chat
# ---------------------------------------------------------------------------


@router.get("/chat/messages", dependencies=[Depends(require_auth)])
async def list_chat_messages(limit: int = Query(50, ge=1, le=200)) -> list[dict[str, Any]]:
    conn = get_connection()
    try:
        rows = conn.execute(
            """
            SELECT * FROM (
                SELECT rowid AS _rid, * FROM chat_messages
                ORDER BY created_at DESC, rowid DESC
                LIMIT ?
            ) sub
            ORDER BY created_at ASC, _rid ASC
            """,
            (limit,),
        ).fetchall()
        return [serialize_chat_row(r) for r in rows]
    finally:
        conn.close()


@router.post("/chat/send", dependencies=[Depends(require_auth)])
async def send_chat_message(body: ChatSendRequest) -> dict[str, Any]:
    try:
        from app.agents.pa_sir import handle_chat_message
    except ImportError as exc:
        raise HTTPException(
            status_code=503,
            detail=f"Chat handler module not yet available: {exc}",
        )

    try:
        return await handle_chat_message(
            target_agent_id=body.target_agent_id,
            message=body.message.strip(),
            job_id=body.job_id,
        )
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Chat message failed: {exc}")


# ---------------------------------------------------------------------------
# 10. Automations (Windows 8:00 AM Task Scheduler)
# ---------------------------------------------------------------------------


@router.get("/automations/background-status", dependencies=[Depends(require_auth)])
async def get_background_status() -> dict[str, Any]:
    startup = await asyncio.to_thread(get_windows_startup_status)
    return {
        "run_in_background": get_setting("run_in_background", "true").strip().lower() != "false",
        "start_on_boot": get_setting("start_on_boot", "true").strip().lower() != "false",
        "auto_hunt_enabled": get_setting("auto_hunt_enabled", "true").strip().lower() != "false",
        "schedule_time": get_setting("schedule_time", "08:00").strip() or "08:00",
        "last_auto_hunt_date": get_setting("last_auto_hunt_date", "").strip(),
        "startup": startup,
    }


async def _apply_schedule_time(clean_time: str) -> None:
    """Save the user's daily hunt time and keep every scheduler in step with it."""
    previous = get_setting("schedule_time", "08:00").strip()
    set_setting("schedule_time", clean_time)
    if previous == clean_time:
        return
    # A newly chosen time that already passed today starts tomorrow, instead of firing a hunt right now.
    m = _SCHEDULE_TIME_RE.fullmatch(clean_time)
    now = datetime.now()
    if m and now >= now.replace(hour=int(m.group(1)), minute=int(m.group(2)), second=0, microsecond=0):
        from app.pipeline.scheduler import claim_daily_run

        claim_daily_run(now.strftime("%Y-%m-%d"))
    # Move the Windows Task Scheduler entry too, if the user installed one.
    try:
        status_now = await asyncio.to_thread(query_scheduled_task_status)
        if status_now.get("registered"):
            await asyncio.to_thread(register_daily_scheduled_task, clean_time)
    except Exception:
        logger.exception("Could not move the Windows scheduled task to %s", clean_time)


@router.patch("/automations/background-config", dependencies=[Depends(require_auth)])
async def patch_background_config(body: BackgroundConfigPatchRequest) -> dict[str, Any]:
    if body.run_in_background is not None:
        set_setting("run_in_background", "true" if body.run_in_background else "false")
    if body.auto_hunt_enabled is not None:
        set_setting("auto_hunt_enabled", "true" if body.auto_hunt_enabled else "false")
    if body.schedule_time is not None:
        clean_time = body.schedule_time.strip()
        if not _SCHEDULE_TIME_RE.fullmatch(clean_time):
            raise HTTPException(status_code=400, detail="schedule_time must be in 24-hour HH:MM format (e.g. 08:00).")
        await _apply_schedule_time(clean_time)
    if body.start_on_boot is not None:
        try:
            await asyncio.to_thread(set_windows_startup, bool(body.start_on_boot))
        except Exception as exc:
            raise HTTPException(status_code=500, detail=f"Failed to update Windows startup entry: {exc}")
    return await get_background_status()


@router.get("/automations/task-status", dependencies=[Depends(require_auth)])
async def get_task_status() -> dict[str, Any]:
    return await asyncio.to_thread(_query_windows_task_status)


@router.post("/automations/register-task", dependencies=[Depends(require_auth)])
async def register_scheduled_task(body: RegisterTaskRequest | None = Body(default=None)) -> dict[str, Any]:
    req = body or RegisterTaskRequest()
    schedule_time = (req.schedule_time or "08:00").strip()
    if not _SCHEDULE_TIME_RE.fullmatch(schedule_time):
        raise HTTPException(
            status_code=400,
            detail="Invalid schedule_time. Expected 24-hour HH:MM format (e.g. 08:00).",
        )

    try:
        res = await asyncio.to_thread(register_daily_scheduled_task, schedule_time)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))

    set_setting("schedule_time", schedule_time)
    return res


# ---------------------------------------------------------------------------
# 11. Authentication & First-Time Onboarding (Public)
# ---------------------------------------------------------------------------


class EmailSignupRequest(BaseModel):
    full_name: str = Field(..., min_length=1, max_length=120)
    email: str = Field(..., min_length=3, max_length=180)
    password: str = Field(..., min_length=6, max_length=128)


class EmailLoginRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=180)
    password: str = Field(..., min_length=1, max_length=128)


class GoogleLocalLoginRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=180)
    full_name: str = ""


def _get_google_oauth_creds() -> tuple[str, str]:
    cid = (os.environ.get("GOOGLE_CLIENT_ID") or get_setting("google_client_id", "")).strip()
    csec = (os.environ.get("GOOGLE_CLIENT_SECRET") or get_setting("google_client_secret", "")).strip()
    return cid, csec


def _get_public_origin(request: Request) -> str:
    env_base = os.environ.get("FRONTEND_BASE_URL", "").strip().rstrip("/")
    if env_base:
        return env_base
    xf_host = (request.headers.get("x-forwarded-host") or "").strip()
    if xf_host:
        xf_proto = (request.headers.get("x-forwarded-proto") or request.url.scheme or "http").strip()
        return f"{xf_proto}://{xf_host}".rstrip("/")
    base = str(request.base_url).rstrip("/")
    parsed = urllib.parse.urlparse(base)
    if parsed.netloc in ("127.0.0.1:8000", "localhost:8000"):
        return "http://localhost:3000"
    return base


def _sync_user_to_profile(full_name: str, email: str) -> None:
    conn = get_connection()
    try:
        row = conn.execute("SELECT full_name, email FROM user_profile WHERE id = 1").fetchone()
        if row is not None:
            cur_name = (row["full_name"] or "").strip()
            cur_email = (row["email"] or "").strip()
            new_name = full_name.strip() if (not cur_name or cur_name in ("Director", "Job Seeker", "You")) else cur_name
            new_email = email.strip() if not cur_email else cur_email
            conn.execute(
                "UPDATE user_profile SET full_name = ?, email = ?, updated_at = datetime('now') WHERE id = 1",
                (new_name, new_email),
            )
            conn.commit()
    finally:
        conn.close()


def _set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        path="/",
        max_age=365 * 24 * 3600,
    )


@router.get("/auth/me")
async def auth_me(
    response: Response,
    ysy_session: str | None = Cookie(default=None),
) -> dict[str, Any]:
    user = get_auth_user_by_session(ysy_session)
    if user is None:
        # Single-user local desktop app: auto-provision/resume user without login wall
        user = get_or_create_local_desktop_user()
        token = create_auth_session(user["id"], ttl_days=365)
        _set_session_cookie(response, token)
    return {
        "authenticated": True,
        "user": user,
        "google_oauth_configured": False,
        "suggested_google_email": "",
    }


@router.post("/auth/signup", status_code=201)
async def auth_signup(body: EmailSignupRequest, response: Response) -> dict[str, Any]:
    email = body.email.strip().lower()
    full_name = body.full_name.strip()
    if not _EMAIL_RE.match(email):
        raise HTTPException(status_code=400, detail="Please enter a valid email address.")
    if not full_name:
        raise HTTPException(status_code=400, detail="Please enter your name.")

    pw_hash = await asyncio.to_thread(hash_password, body.password)
    user_id = f"usr-{uuid.uuid4().hex[:12]}"
    conn = get_connection()
    try:
        try:
            conn.execute(
                """
                INSERT INTO auth_users (id, email, full_name, password_hash, auth_provider, onboarding_completed)
                VALUES (?, ?, ?, ?, 'email', 0)
                """,
                (user_id, email, full_name, pw_hash),
            )
            conn.commit()
        except sqlite3.IntegrityError:
            raise HTTPException(
                status_code=409,
                detail="An account with this email already exists.",
            )
        user_row = conn.execute("SELECT * FROM auth_users WHERE id = ?", (user_id,)).fetchone()
    finally:
        conn.close()

    _sync_user_to_profile(full_name, email)
    token = create_auth_session(user_id)
    _set_session_cookie(response, token)
    return {"authenticated": True, "user": serialize_auth_user(user_row)}


@router.post("/auth/login")
async def auth_login(body: EmailLoginRequest, response: Response) -> dict[str, Any]:
    email = body.email.strip().lower()
    if not _EMAIL_RE.match(email):
        raise HTTPException(status_code=400, detail="Please enter a valid email address.")

    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM auth_users WHERE email = ?", (email,)).fetchone()
    finally:
        conn.close()

    if row is None:
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    if row["auth_provider"] == "google" and not row["password_hash"]:
        raise HTTPException(
            status_code=400,
            detail="This email uses Google Sign-In. Click 'Continue with Google' instead.",
        )
    valid = await asyncio.to_thread(verify_password, body.password, row["password_hash"] or "")
    if not valid:
        raise HTTPException(status_code=401, detail="Invalid email or password.")

    _sync_user_to_profile(row["full_name"] or "", email)
    token = create_auth_session(row["id"])
    _set_session_cookie(response, token)
    return {"authenticated": True, "user": serialize_auth_user(row)}


@router.post("/auth/google/local")
async def auth_google_local(body: GoogleLocalLoginRequest, response: Response) -> dict[str, Any]:
    email = body.email.strip().lower()
    if not _EMAIL_RE.match(email):
        raise HTTPException(status_code=400, detail="Please enter a valid Google email address.")

    fallback_name = email.split("@", 1)[0].replace(".", " ").replace("_", " ").title()
    full_name = body.full_name.strip() or fallback_name

    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM auth_users WHERE email = ?", (email,)).fetchone()
        if row is not None and row["auth_provider"] == "email" and (row["password_hash"] or "").strip():
            raise HTTPException(
                status_code=409,
                detail="This email uses password sign-in. Please sign in with your password.",
            )
        if row is None:
            user_id = f"usr-{uuid.uuid4().hex[:12]}"
            conn.execute(
                """
                INSERT INTO auth_users (id, email, full_name, password_hash, auth_provider, onboarding_completed)
                VALUES (?, ?, ?, '', 'google', 0)
                """,
                (user_id, email, full_name),
            )
            conn.commit()
            row = conn.execute("SELECT * FROM auth_users WHERE id = ?", (user_id,)).fetchone()
        elif body.full_name.strip() and not (row["full_name"] or "").strip():
            conn.execute("UPDATE auth_users SET full_name = ? WHERE id = ?", (full_name, row["id"]))
            conn.commit()
            row = conn.execute("SELECT * FROM auth_users WHERE id = ?", (row["id"],)).fetchone()
    finally:
        conn.close()

    user_dict = serialize_auth_user(row)
    assert user_dict is not None
    _sync_user_to_profile(user_dict["full_name"], email)
    token = create_auth_session(user_dict["id"])
    _set_session_cookie(response, token)
    return {"authenticated": True, "user": user_dict}


@router.get("/auth/google/start")
async def auth_google_start(request: Request) -> RedirectResponse:
    cid, csec = _get_google_oauth_creds()
    if not cid or not csec:
        raise HTTPException(
            status_code=400,
            detail="Google OAuth Client ID/Secret not configured on this local server.",
        )
    origin = _get_public_origin(request)
    redirect_uri = f"{origin}/api/auth/google/callback"
    state_nonce = secrets.token_urlsafe(24)
    params = urllib.parse.urlencode(
        {
            "client_id": cid,
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "scope": "openid email profile",
            "access_type": "offline",
            "prompt": "select_account",
            "state": state_nonce,
        }
    )
    resp = RedirectResponse(f"https://accounts.google.com/o/oauth2/v2/auth?{params}")
    resp.set_cookie(
        key=OAUTH_STATE_COOKIE_NAME,
        value=state_nonce,
        httponly=True,
        samesite="lax",
        path="/",
        max_age=600,
    )
    return resp


@router.get("/auth/google/callback")
async def auth_google_callback(
    request: Request,
    code: str = "",
    state: str = "",
    ysy_oauth_state: str | None = Cookie(default=None),
) -> RedirectResponse:
    origin = _get_public_origin(request)
    cid, csec = _get_google_oauth_creds()

    def _err_redirect(err_code: str) -> RedirectResponse:
        r = RedirectResponse(f"{origin}/welcome?auth_error={err_code}")
        r.delete_cookie(key=OAUTH_STATE_COOKIE_NAME, path="/")
        return r

    if not cid or not csec or not code:
        return _err_redirect("google_oauth_unavailable")
    if not state or not ysy_oauth_state or not hmac.compare_digest(state, ysy_oauth_state):
        return _err_redirect("google_oauth_state_mismatch")

    redirect_uri = f"{origin}/api/auth/google/callback"
    async with httpx.AsyncClient(timeout=15.0) as client:
        tok_resp = await client.post(
            "https://oauth2.googleapis.com/token",
            data={
                "code": code,
                "client_id": cid,
                "client_secret": csec,
                "redirect_uri": redirect_uri,
                "grant_type": "authorization_code",
            },
        )
        if tok_resp.status_code != 200:
            return _err_redirect("google_token_exchange_failed")
        access_token = tok_resp.json().get("access_token", "")
        ui_resp = await client.get(
            "https://www.googleapis.com/oauth2/v3/userinfo",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        if ui_resp.status_code != 200:
            return _err_redirect("google_userinfo_failed")
        info = ui_resp.json()

    if info.get("email_verified") is not True:
        return _err_redirect("google_email_unverified")

    email = str(info.get("email") or "").strip().lower()
    full_name = str(info.get("name") or email.split("@", 1)[0]).strip()
    avatar_url = str(info.get("picture") or "").strip()
    if not email:
        return _err_redirect("google_email_missing")

    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM auth_users WHERE email = ?", (email,)).fetchone()
        if row is None:
            user_id = f"usr-{uuid.uuid4().hex[:12]}"
            conn.execute(
                """
                INSERT INTO auth_users (id, email, full_name, password_hash, auth_provider, avatar_url, onboarding_completed)
                VALUES (?, ?, ?, '', 'google', ?, 0)
                """,
                (user_id, email, full_name, avatar_url),
            )
            conn.commit()
            row = conn.execute("SELECT * FROM auth_users WHERE id = ?", (user_id,)).fetchone()
    finally:
        conn.close()

    user_dict = serialize_auth_user(row)
    assert user_dict is not None
    _sync_user_to_profile(user_dict["full_name"], email)
    token = create_auth_session(user_dict["id"])
    dest = f"{origin}/" if user_dict["onboarding_completed"] else f"{origin}/onboarding"
    redirect = RedirectResponse(dest)
    redirect.delete_cookie(key=OAUTH_STATE_COOKIE_NAME, path="/")
    _set_session_cookie(redirect, token)
    return redirect


@router.post("/auth/complete-onboarding")
async def auth_complete_onboarding(ysy_session: str | None = Cookie(default=None)) -> dict[str, Any]:
    user = get_auth_user_by_session(ysy_session)
    if user is None:
        raise HTTPException(status_code=401, detail="Not signed in.")

    conn = get_connection()
    try:
        conn.execute(
            "UPDATE auth_users SET onboarding_completed = 1 WHERE id = ?",
            (user["id"],),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM auth_users WHERE id = ?", (user["id"],)).fetchone()
    finally:
        conn.close()

    # Prevent surprise Day-1 scheduled run immediately after finishing onboarding in the afternoon
    if not get_setting("last_auto_hunt_date", "").strip():
        sched_str = get_setting("schedule_time", "08:00").strip()
        m = _SCHEDULE_TIME_RE.fullmatch(sched_str)
        now = datetime.now()
        sched_dt = now.replace(
            hour=int(m.group(1)) if m else 8,
            minute=int(m.group(2)) if m else 0,
            second=0,
            microsecond=0,
        )
        if now >= sched_dt:
            set_setting("last_auto_hunt_date", now.strftime("%Y-%m-%d"))

    return {"ok": True, "user": serialize_auth_user(row)}


@router.post("/auth/logout")
async def auth_logout(response: Response, ysy_session: str | None = Cookie(default=None)) -> dict[str, Any]:
    delete_auth_session(ysy_session)
    response.delete_cookie(key=SESSION_COOKIE_NAME, path="/")
    return {"ok": True}
