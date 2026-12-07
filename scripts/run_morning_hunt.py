"""Standalone daily scheduled Morning Hunt runner for Yuva Sangrakshan Yojana.

If the local backend server (http://127.0.0.1:8000) is running, triggers
POST /api/hunt/run synchronously (authenticating with X-YSY-Service-Token) so
the live dashboard receives SSE events. Otherwise, initializes SQLite directly
and runs `run_morning_hunt` in-process.
"""

from __future__ import annotations

import argparse
import asyncio
from datetime import datetime, timezone
import json
import sqlite3
import sys
import urllib.error
import urllib.request
import uuid
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = REPO_ROOT / "backend"
DATA_DIR = BACKEND_DIR / "data"
DB_PATH = DATA_DIR / "ysy.db"
LOG_PATH = DATA_DIR / "morning_hunt.log"
DEFAULT_BASE_URL = "http://127.0.0.1:8000"


def _configure_utf8_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            if hasattr(stream, "reconfigure"):
                stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def _append_log(level: str, payload: Any) -> None:
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        line = payload if isinstance(payload, str) else json.dumps(payload, ensure_ascii=False)
        with LOG_PATH.open("a", encoding="utf-8", errors="replace") as fh:
            fh.write(f"[{ts}] [{level}] {line}\n")
    except Exception:
        pass


def _read_app_setting(key: str, default: str = "") -> str:
    if not DB_PATH.exists():
        return default
    try:
        conn = sqlite3.connect(str(DB_PATH), timeout=5.0)
        try:
            row = conn.execute("SELECT value FROM app_settings WHERE key = ?", (key,)).fetchone()
            return str(row[0]).strip() if row and row[0] is not None else default
        finally:
            conn.close()
    except Exception:
        return default


def _resolve_service_token() -> str:
    token = _read_app_setting("local_service_token", "")
    if token:
        return token
    backend_str = str(BACKEND_DIR)
    if backend_str not in sys.path:
        sys.path.insert(0, backend_str)
    try:
        from app.db.database import get_or_create_service_token

        return str(get_or_create_service_token() or "").strip()
    except Exception:
        return ""


def _resolve_hours_old(cli_hours_old: int | None) -> int:
    if cli_hours_old is not None:
        return max(1, int(cli_hours_old))
    raw = _read_app_setting("default_hours_old", "24")
    try:
        val = int(raw)
        return val if 1 <= val <= 720 else 24
    except ValueError:
        return 24


def _is_server_healthy(base_url: str, timeout_sec: float = 4.0) -> bool:
    health_url = f"{base_url.rstrip('/')}/api/health"
    req = urllib.request.Request(health_url, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
            if resp.status != 200:
                return False
            data = json.loads(resp.read().decode("utf-8"))
            return bool(data.get("ok"))
    except Exception:
        return False


def _trigger_via_http(
    base_url: str,
    *,
    trigger_type: str,
    hours_old: int,
    skip_jobspy: bool,
    skip_llm: bool,
    max_jobs_per_source: int,
    service_token: str = "",
) -> dict[str, Any]:
    url = f"{base_url.rstrip('/')}/api/hunt/run?sync=true"
    payload = {
        "trigger_type": trigger_type,
        "hours_old": hours_old,
        "skip_jobspy": skip_jobspy,
        "skip_llm": skip_llm,
        "max_jobs_per_source": max_jobs_per_source,
        "sync": True,
    }
    body = json.dumps(payload).encode("utf-8")
    headers = {"Content-Type": "application/json"}
    if service_token:
        headers["X-YSY-Service-Token"] = service_token
    req = urllib.request.Request(
        url,
        data=body,
        headers=headers,
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=600) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _run_direct(
    *,
    trigger_type: str,
    hours_old: int,
    skip_jobspy: bool,
    skip_llm: bool,
    max_jobs_per_source: int,
) -> dict[str, Any]:
    backend_str = str(BACKEND_DIR)
    if backend_str not in sys.path:
        sys.path.insert(0, backend_str)

    from app.db.database import init_db
    from app.pipeline.morning_hunt import run_morning_hunt

    init_db()
    run_id = f"run-{uuid.uuid4().hex[:12]}"
    return asyncio.run(
        run_morning_hunt(
            run_id=run_id,
            trigger_type=trigger_type,
            hours_old=hours_old,
            skip_jobspy=skip_jobspy,
            skip_llm=skip_llm,
            max_jobs_per_source=max_jobs_per_source,
        )
    )


def main() -> int:
    _configure_utf8_stdio()

    parser = argparse.ArgumentParser(description="Run Yuva Sangrakshan Yojana Morning Hunt")
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL, help="Backend base URL")
    parser.add_argument(
        "--trigger-type",
        default="scheduled_8am",
        choices=["manual", "scheduled_8am", "smoke_test"],
    )
    parser.add_argument(
        "--hours-old",
        type=int,
        default=None,
        help="Freshness window in hours (defaults to app_settings.default_hours_old or 24)",
    )
    parser.add_argument("--skip-jobspy", action="store_true")
    parser.add_argument("--skip-llm", action="store_true")
    parser.add_argument("--max-jobs-per-source", type=int, default=30)
    parser.add_argument("--force", action="store_true", help="Run even if today's scheduled hunt already ran")
    args = parser.parse_args()

    if args.trigger_type == "scheduled_8am" and not args.force:
        backend_str = str(BACKEND_DIR)
        if backend_str not in sys.path:
            sys.path.insert(0, backend_str)
        from app.db.database import init_db
        from app.pipeline.scheduler import auto_hunt_enabled, claim_daily_run

        init_db()
        if not auto_hunt_enabled():
            _append_log("INFO", {"ok": True, "skipped": True, "reason": "Daily auto-hunt disabled in Settings"})
            return 0
        if not claim_daily_run(datetime.now().strftime("%Y-%m-%d")):
            _append_log("INFO", {"ok": True, "skipped": True, "reason": "Today's scheduled hunt already claimed"})
            return 0

    hours_old = _resolve_hours_old(args.hours_old)

    try:
        if _is_server_healthy(args.base_url):
            token = _resolve_service_token()
            result = _trigger_via_http(
                args.base_url,
                trigger_type=args.trigger_type,
                hours_old=hours_old,
                skip_jobspy=args.skip_jobspy,
                skip_llm=args.skip_llm,
                max_jobs_per_source=args.max_jobs_per_source,
                service_token=token,
            )
            mode = "http"
        else:
            result = _run_direct(
                trigger_type=args.trigger_type,
                hours_old=hours_old,
                skip_jobspy=args.skip_jobspy,
                skip_llm=args.skip_llm,
                max_jobs_per_source=args.max_jobs_per_source,
            )
            mode = "direct"

        output = {"mode": mode, "hours_old": hours_old, "result": result}
        _append_log("INFO", output)
        print(json.dumps(output, indent=2, ensure_ascii=False))
        return 0 if result.get("status") != "failed" else 1
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        if exc.code == 409:
            info = {"ok": True, "skipped": True, "reason": "Hunt already running (HTTP 409)", "detail": detail}
            _append_log("INFO", info)
            print(json.dumps(info, indent=2, ensure_ascii=False))
            return 0
        err_obj = {"ok": False, "error": f"HTTP {exc.code}: {detail}"}
        _append_log("ERROR", err_obj)
        print(json.dumps(err_obj, ensure_ascii=False), file=sys.stderr)
        return 1
    except Exception as exc:
        err_obj = {"ok": False, "error": str(exc)}
        _append_log("ERROR", err_obj)
        print(json.dumps(err_obj, ensure_ascii=False), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
