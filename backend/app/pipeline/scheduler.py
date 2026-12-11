"""In-app daily automation scheduler for background tray runs."""

from __future__ import annotations

import asyncio
import logging
import re
import uuid
from datetime import datetime

from app.db.database import get_connection, get_setting, set_setting

logger = logging.getLogger(__name__)

_TIME_RE = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")
_SCHEDULER_TASK: asyncio.Task[None] | None = None


def _is_onboarding_completed() -> bool:
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT onboarding_completed FROM auth_users ORDER BY onboarding_completed DESC LIMIT 1"
        ).fetchone()
        return bool(row and int(row["onboarding_completed"] or 0) == 1)
    except Exception:
        return False
    finally:
        conn.close()


def _is_hunt_currently_running() -> bool:
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT 1 FROM hunt_runs WHERE status = 'running' LIMIT 1"
        ).fetchone()
        return row is not None
    except Exception:
        return False
    finally:
        conn.close()


def auto_hunt_enabled() -> bool:
    return get_setting("auto_hunt_enabled", "true").strip().lower() != "false"


def scheduled_time() -> tuple[int, int, str]:
    sched_str = get_setting("schedule_time", "08:00").strip()
    m = _TIME_RE.fullmatch(sched_str)
    if not m:
        return 8, 0, "08:00"
    return int(m.group(1)), int(m.group(2)), sched_str


def claim_daily_run(day: str) -> bool:
    """Atomically claim today's scheduled hunt.

    Both the in-app (tray) scheduler and the Windows Task Scheduler entry call this.
    SQLite serialises writers across processes, so exactly one caller gets rowcount == 1.
    """
    conn = get_connection()
    try:
        conn.execute(
            "INSERT OR IGNORE INTO app_settings (key, value) VALUES ('last_auto_hunt_date', '')"
        )
        cur = conn.execute(
            "UPDATE app_settings SET value = ?, updated_at = datetime('now') "
            "WHERE key = 'last_auto_hunt_date' AND value != ?",
            (day, day),
        )
        conn.commit()
        return cur.rowcount == 1
    finally:
        conn.close()


async def _scheduler_loop() -> None:
    from app.pipeline.morning_hunt import run_morning_hunt

    # Wait briefly after boot so server initialization finishes cleanly
    await asyncio.sleep(10)

    while True:
        try:
            if auto_hunt_enabled() and _is_onboarding_completed():
                hour, minute, sched_str = scheduled_time()

                now = datetime.now()
                today_str = now.strftime("%Y-%m-%d")
                scheduled_dt = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
                last_run_date = get_setting("last_auto_hunt_date", "").strip()

                if now >= scheduled_dt and last_run_date != today_str:
                    if not _is_hunt_currently_running() and claim_daily_run(today_str):
                        try:
                            hours_old = max(1, min(168, int(get_setting("default_hours_old", "24"))))
                        except ValueError:
                            hours_old = 24
                        run_id = f"run-{uuid.uuid4().hex[:12]}"
                        logger.info("Background daily scheduler triggering Morning Hunt (%s at %s)", run_id, sched_str)
                        await run_morning_hunt(
                            run_id=run_id,
                            trigger_type="scheduled_8am",
                            hours_old=hours_old,
                            skip_jobspy=False,
                            skip_llm=False,
                            max_jobs_per_source=30,
                        )
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Background scheduler tick error")

        # v7 Applications register: once a day, file ignored 30-day applications as ghosted and nudge check-ins
        try:
            if _is_onboarding_completed() and not _is_hunt_currently_running():
                from app.applications.service import daily_tick

                await asyncio.to_thread(daily_tick)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Applications daily tick error")

        await asyncio.sleep(30)


def start_background_scheduler() -> None:
    global _SCHEDULER_TASK
    if (
        _SCHEDULER_TASK is not None
        and not _SCHEDULER_TASK.done()
        and _SCHEDULER_TASK.get_loop() is asyncio.get_running_loop()
    ):
        return
    _SCHEDULER_TASK = asyncio.create_task(_scheduler_loop(), name="ysy_daily_scheduler")


async def stop_background_scheduler() -> None:
    global _SCHEDULER_TASK
    if _SCHEDULER_TASK is None:
        return
    task, _SCHEDULER_TASK = _SCHEDULER_TASK, None
    task.cancel()
    # A task from another event loop (several app lifespans in one process, e.g. tests) can't be awaited here.
    if task.get_loop() is not asyncio.get_running_loop():
        return
    try:
        await task
    except asyncio.CancelledError:
        pass
