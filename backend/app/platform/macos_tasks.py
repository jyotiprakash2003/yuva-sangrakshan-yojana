"""Daily scheduled Morning Hunt on macOS: a LaunchAgent with StartCalendarInterval.

It runs the app binary with ``--run-morning-hunt``: the same headless path and per-day claim as the
Windows Task Scheduler task (desktop_launcher._run_headless_morning_hunt + scheduler.claim_daily_run).
If the Mac is asleep at that time, launchd runs the job once when it wakes.
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta
from typing import Any

from app.config import DATA_DIR, SCHEDULED_TASK_NAME
from app.platform import launchd

_TIME_RE = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")


def _next_run(hour: int, minute: int, now: datetime | None = None) -> str:
    now = now or datetime.now()
    nxt = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if nxt <= now:
        nxt += timedelta(days=1)
    return nxt.strftime("%Y-%m-%d %H:%M:%S")


def hunt_log_path() -> str:
    return str(DATA_DIR / "launchd-morning-hunt.log")


def query_scheduled_task_status() -> dict[str, Any]:
    data = launchd.read_plist(launchd.HUNT_LABEL)
    result: dict[str, Any] = {
        "task_name": launchd.HUNT_LABEL,
        "registered": False,
        "next_run_time": "",
        "last_run_time": "",
        "state": "Not Registered",
        "script_path": str(launchd.plist_path(launchd.HUNT_LABEL)),
        "platform": "macos",
        "legacy_task_name": SCHEDULED_TASK_NAME,
    }
    if not data:
        return result
    result["registered"] = True
    cal = data.get("StartCalendarInterval") or {}
    try:
        result["next_run_time"] = _next_run(int(cal.get("Hour", 8)), int(cal.get("Minute", 0)))
    except (TypeError, ValueError):
        pass
    try:
        from pathlib import Path

        log = Path(hunt_log_path())
        if log.is_file():
            result["last_run_time"] = datetime.fromtimestamp(log.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S")
    except OSError:
        pass
    result["state"] = "Ready" if launchd.is_loaded(launchd.HUNT_LABEL) else "Ready (loads at next login)"
    return result


def register_daily_scheduled_task(schedule_time: str) -> dict[str, Any]:
    m = _TIME_RE.fullmatch((schedule_time or "").strip())
    if not m:
        raise ValueError("schedule_time must be HH:MM")
    problem = launchd.bundle_location_problem()
    if problem:
        raise RuntimeError(problem)
    argv, cwd = launchd.app_executable()
    content = launchd.build_plist(
        launchd.HUNT_LABEL,
        [*argv, "--run-morning-hunt"],
        working_dir=cwd,
        calendar={"Hour": int(m.group(1)), "Minute": int(m.group(2))},
        log_path=hunt_log_path(),
    )
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    launchd.write_plist(launchd.HUNT_LABEL, content)
    ok, err = launchd.load(launchd.HUNT_LABEL)
    status = query_scheduled_task_status()
    if not ok:
        # The plist is in place, so launchd still loads it at the next login.
        status["load_error"] = err[:300]
    return status


def unregister_daily_scheduled_task() -> dict[str, Any]:
    launchd.unload(launchd.HUNT_LABEL)
    launchd.remove_plist(launchd.HUNT_LABEL)
    return query_scheduled_task_status()
