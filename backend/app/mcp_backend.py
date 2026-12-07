"""v6 MCP: how the MCP server process reaches the user's YSY data.

Primary path: HTTP to the running YSY backend on 127.0.0.1, authenticated with the local
service token (the same ``X-YSY-Service-Token`` header the tray icon uses).
Fallback (read-only tools only): a read-only SQLite connection to ``ysy.db``.

This module must never print to stdout: in stdio mode stdout carries the MCP protocol.
"""

from __future__ import annotations

import json
import logging
import os
import sqlite3
from typing import Any

import httpx

from app.config import APP_NAME, DB_PATH
from app.mcp_runtime import read_runtime_file

logger = logging.getLogger(__name__)

SERVICE_TOKEN_HEADER = "X-YSY-Service-Token"
DEFAULT_PORTS = (18420, 8000)

OPEN_APP_MESSAGE = (
    f"{APP_NAME} isn't running. Open Yuva Sangrakshan Yojana first (it can stay minimised in the "
    "system tray), then try again."
)
ATS_UNSUPPORTED_MESSAGE = (
    "This YSY version doesn't support ATS yet. Update Yuva Sangrakshan Yojana to v6 or later."
)


class YSYError(Exception):
    """A failure with a message that is safe and useful to show to the model/user."""


class AppNotRunning(YSYError):
    def __init__(self, message: str = OPEN_APP_MESSAGE) -> None:
        super().__init__(message)


class FeatureUnsupported(YSYError):
    pass


class NotFound(YSYError):
    pass


def _norm_path(p: str) -> str:
    return os.path.normcase(os.path.abspath(p))


def db_exists() -> bool:
    return DB_PATH.is_file()


def ro_connect() -> sqlite3.Connection:
    """Open ysy.db read-only. Raises AppNotRunning if there is no database yet."""
    if not db_exists():
        raise AppNotRunning(
            f"No YSY data found yet. Open {APP_NAME} once and set up your profile first."
        )
    uri = DB_PATH.resolve().as_uri() + "?mode=ro"
    conn = sqlite3.connect(uri, uri=True, timeout=10.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout = 10000;")
    return conn


def read_setting(key: str, default: str = "") -> str:
    """Read one app_settings value without writing anything. Never raises."""
    try:
        conn = ro_connect()
    except Exception:
        return default
    try:
        row = conn.execute("SELECT value FROM app_settings WHERE key = ?", (key,)).fetchone()
        return str(row["value"]) if row is not None else default
    except sqlite3.Error:
        return default
    finally:
        conn.close()


def write_tools_enabled() -> bool:
    return read_setting("mcp_write_enabled", "false").strip().lower() == "true"


def _service_token() -> str:
    token = read_setting("local_service_token", "").strip()
    if token:
        return token
    # The running app accepts any token stored in its DB; create one the same way the tray does.
    from app.db.database import get_or_create_service_token

    return get_or_create_service_token()


def _error_detail(resp: httpx.Response) -> str:
    try:
        data = resp.json()
        if isinstance(data, dict) and isinstance(data.get("detail"), str):
            return data["detail"]
        if isinstance(data, dict) and data.get("detail") is not None:
            return json.dumps(data["detail"])[:500]
    except ValueError:
        pass
    return (resp.text or f"HTTP {resp.status_code}")[:500]


def _is_route_missing(resp: httpx.Response) -> bool:
    """True when the endpoint itself doesn't exist (older YSY), not when a job is missing."""
    if resp.status_code == 405:
        return True
    if resp.status_code != 404:
        return False
    return _error_detail(resp).strip() in {"Not Found", "API route not found."}


class YSYBackend:
    """Async HTTP client for the running YSY app, with port discovery."""

    def __init__(self, *, base_url: str | None = None, timeout: float = 30.0) -> None:
        self._fixed_base_url = base_url or os.environ.get("YSY_BASE_URL", "").strip() or None
        self._base_url: str | None = None
        self._timeout = timeout

    def _candidate_ports(self) -> list[int]:
        ports: list[int] = []
        env_port = os.environ.get("YSY_PORT", "").strip()
        if env_port.isdigit():
            ports.append(int(env_port))
        rt = read_runtime_file()
        if rt:
            ports.append(int(rt["port"]))
        for p in DEFAULT_PORTS:
            if p not in ports:
                ports.append(p)
        return ports

    async def _probe(self, client: httpx.AsyncClient, base_url: str) -> bool:
        try:
            r = await client.get(f"{base_url}/api/health", timeout=1.5)
            if r.status_code != 200:
                return False
            data = r.json()
        except Exception:
            return False
        if not isinstance(data, dict) or not data.get("ok") or data.get("app") != APP_NAME:
            return False
        db_path = str(data.get("db_path") or "")
        # Only talk to the instance that owns *our* data dir (its token is the one we hold).
        return bool(db_path) and _norm_path(db_path) == _norm_path(str(DB_PATH))

    async def discover(self, *, force: bool = False) -> str | None:
        if self._base_url and not force:
            return self._base_url
        self._base_url = None
        async with httpx.AsyncClient() as client:
            if self._fixed_base_url:
                url = self._fixed_base_url.rstrip("/")
                if await self._probe(client, url):
                    self._base_url = url
                return self._base_url
            for port in self._candidate_ports():
                url = f"http://127.0.0.1:{port}"
                if await self._probe(client, url):
                    self._base_url = url
                    break
        return self._base_url

    async def is_running(self) -> bool:
        return (await self.discover(force=True)) is not None

    async def request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json_body: Any = None,
        timeout: float | None = None,
        ats: bool = False,
    ) -> Any:
        """Call the running app. Raises AppNotRunning / FeatureUnsupported / NotFound / YSYError."""
        for attempt in (0, 1):
            base = await self.discover(force=attempt == 1)
            if base is None:
                raise AppNotRunning()
            try:
                headers = {SERVICE_TOKEN_HEADER: _service_token()}
                async with httpx.AsyncClient(timeout=timeout or self._timeout) as client:
                    resp = await client.request(
                        method,
                        f"{base}{path}",
                        params={k: v for k, v in (params or {}).items() if v is not None},
                        json=json_body,
                        headers=headers,
                    )
            except (httpx.ConnectError, httpx.ConnectTimeout, httpx.RemoteProtocolError):
                if attempt == 0:
                    continue  # app restarted on another port? rediscover once
                raise AppNotRunning()
            except httpx.TimeoutException:
                raise YSYError(
                    "YSY took too long to answer. The task may still be running in the app; check it there."
                )
            if resp.status_code < 400:
                return resp.json() if resp.content else {}
            if ats and _is_route_missing(resp):
                raise FeatureUnsupported(ATS_UNSUPPORTED_MESSAGE)
            if _is_route_missing(resp):
                raise FeatureUnsupported(
                    "This YSY version doesn't support that action yet. Update Yuva Sangrakshan Yojana."
                )
            detail = _error_detail(resp)
            if resp.status_code == 404:
                raise NotFound(detail)
            if resp.status_code == 401:
                raise YSYError("YSY rejected the local service token. Restart Yuva Sangrakshan Yojana and try again.")
            raise YSYError(detail)
        raise AppNotRunning()


# ---------------------------------------------------------------------------
# Read-only SQLite fallback (used when the app isn't running)
# ---------------------------------------------------------------------------


def _job_columns(conn: sqlite3.Connection) -> set[str]:
    return {str(r["name"]) for r in conn.execute("PRAGMA table_info(jobs)").fetchall()}


def _serialize_job(row: sqlite3.Row, *, include_raw: bool = False) -> dict[str, Any]:
    from app.db.database import serialize_job_row

    out = serialize_job_row(row, include_raw=include_raw)
    r = dict(row)
    # v6 columns from other workers, if this database has them
    if "fit_score" in r:
        out["fit_score"] = r["fit_score"]
    if "scam_risk" in r:
        out["scam_risk"] = r.get("scam_risk") or "none"
        try:
            out["scam_flags"] = json.loads(r.get("scam_flags_json") or "[]")
        except ValueError:
            out["scam_flags"] = []
    return out


def offline_list_jobs(
    *, q: str | None = None, status: str | None = None, limit: int = 100
) -> dict[str, Any]:
    conn = ro_connect()
    try:
        clauses: list[str] = []
        params: list[Any] = []
        if q and q.strip():
            pattern = f"%{q.strip().lower()}%"
            clauses.append(
                "(LOWER(j.title) LIKE ? OR LOWER(j.company) LIKE ? OR LOWER(j.core_skills_json) LIKE ? "
                "OR LOWER(j.match_summary) LIKE ? OR LOWER(j.normalized_role) LIKE ? OR LOWER(j.location) LIKE ?)"
            )
            params.extend([pattern] * 6)
        if status and status.lower() != "all":
            clauses.append("j.status = ?")
            params.append(status.lower())
        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        total = int(conn.execute(f"SELECT COUNT(*) AS c FROM jobs j {where_sql}", params).fetchone()["c"])
        rows = conn.execute(
            f"""
            SELECT j.*,
                   EXISTS(SELECT 1 FROM job_drafts d WHERE d.job_id = j.id) AS has_draft,
                   EXISTS(SELECT 1 FROM tailored_resumes tr WHERE tr.job_id = j.id) AS has_tailored_resume
            FROM jobs j {where_sql}
            ORDER BY j.match_score DESC, j.scraped_at DESC
            LIMIT ?
            """,
            [*params, int(limit)],
        ).fetchall()
        return {"items": [_serialize_job(r) for r in rows], "total": total}
    finally:
        conn.close()


def offline_get_job(job_id: str) -> dict[str, Any]:
    from app.db.database import serialize_draft_row, serialize_tailored_resume_row

    conn = ro_connect()
    try:
        row = conn.execute(
            """
            SELECT j.*,
                   EXISTS(SELECT 1 FROM job_drafts d WHERE d.job_id = j.id) AS has_draft,
                   EXISTS(SELECT 1 FROM tailored_resumes tr WHERE tr.job_id = j.id) AS has_tailored_resume
            FROM jobs j WHERE j.id = ?
            """,
            (job_id,),
        ).fetchone()
        if row is None:
            raise NotFound(f"Job '{job_id}' not found.")
        detail = _serialize_job(row, include_raw=True)
        detail["draft"] = serialize_draft_row(
            conn.execute("SELECT * FROM job_drafts WHERE job_id = ?", (job_id,)).fetchone()
        )
        detail["tailored_resume"] = serialize_tailored_resume_row(
            conn.execute("SELECT * FROM tailored_resumes WHERE job_id = ?", (job_id,)).fetchone()
        )
        return detail
    finally:
        conn.close()


def offline_get_profile() -> dict[str, Any]:
    conn = ro_connect()
    try:
        row = conn.execute("SELECT * FROM user_profile WHERE id = 1").fetchone()
    finally:
        conn.close()
    if row is None:
        return {}
    raw = dict(row)

    def _list(key: str) -> list[Any]:
        try:
            val = json.loads(raw.get(key) or "[]")
            return val if isinstance(val, list) else []
        except ValueError:
            return []

    return {
        "full_name": (raw.get("full_name") or "").strip(),
        "email": raw.get("email") or "",
        "years_experience": float(raw.get("years_experience") or 0),
        "target_roles": _list("target_roles_json"),
        "industry": (raw.get("industry") or "").strip(),
        "core_skills": _list("core_skills_json"),
        "preferred_locations": _list("preferred_locations_json"),
        "work_modes": _list("work_modes_json"),
        "opportunity_types": _list("opportunity_types_json"),
        "salary_expectation": raw.get("salary_expectation") or "",
        "excluded_keywords": _list("excluded_keywords_json"),
        "resume_filename": raw.get("resume_filename") or "",
        "resume_text": raw.get("resume_text") or "",
        "memory_notes": raw.get("memory_notes") or "",
        "updated_at": raw.get("updated_at") or "",
    }


def offline_hunt_runs(limit: int = 5) -> list[dict[str, Any]]:
    from app.db.database import serialize_hunt_run_row

    conn = ro_connect()
    try:
        rows = conn.execute("SELECT * FROM hunt_runs ORDER BY started_at DESC LIMIT ?", (int(limit),)).fetchall()
        return [r for r in (serialize_hunt_run_row(row) for row in rows) if r]
    finally:
        conn.close()


def offline_fit_score(job_id: str) -> dict[str, Any] | None:
    conn = ro_connect()
    try:
        if "fit_score" not in _job_columns(conn):
            return None
        row = conn.execute("SELECT fit_score FROM jobs WHERE id = ?", (job_id,)).fetchone()
    finally:
        conn.close()
    if row is None:
        raise NotFound(f"Job '{job_id}' not found.")
    return {"job_id": job_id, "score": row["fit_score"]}
