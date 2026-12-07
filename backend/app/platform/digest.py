"""Morning digest: after a hunt saves new jobs, show "N new matches today" with the top 5.

Called from ``pipeline/morning_hunt.run_morning_hunt`` (one line in its ``finally``), so it covers
hunts started in the desktop app and headless scheduled runs. Never raises.
"""

from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)

SETTING_KEY = "digest_notifications_enabled"
TOP_N = 5


def digest_enabled() -> bool:
    from app.db.database import get_setting

    return get_setting(SETTING_KEY, "true").strip().lower() != "false"


def set_digest_enabled(enabled: bool) -> None:
    from app.db.database import set_setting

    set_setting(SETTING_KEY, "true" if enabled else "false")


def _score_column(conn: Any) -> str:
    cols = {str(r[1]) for r in conn.execute("PRAGMA table_info(jobs)").fetchall()}
    return "fit_score" if "fit_score" in cols else "match_score"


def build_digest(run_id: str) -> tuple[str, str] | None:
    """(title, body) for a finished hunt with new jobs, else None."""
    from app.db.database import get_connection

    conn = get_connection()
    try:
        run = conn.execute(
            "SELECT status, current_step, jobs_new FROM hunt_runs WHERE id = ?", (run_id,)
        ).fetchone()
        if run is None:
            return None
        status, step, jobs_new = str(run[0] or ""), str(run[1] or ""), int(run[2] or 0)
        if status not in ("completed", "partial") or step == "stopped" or jobs_new <= 0:
            return None
        col = _score_column(conn)
        # fit_score may be NULL for some rows: fall back to match_score per row
        order_expr = f"COALESCE({col}, match_score, 0)" if col == "fit_score" else "COALESCE(match_score, 0)"
        rows = conn.execute(
            f"""
            SELECT title, company, {order_expr} AS score
            FROM jobs
            WHERE hunt_run_id = ? AND status != 'dismissed'
            ORDER BY score DESC, scraped_at DESC
            LIMIT ?
            """,
            (run_id, TOP_N),
        ).fetchall()
    finally:
        conn.close()

    noun = "match" if jobs_new == 1 else "matches"
    title = f"{jobs_new} new {noun} today"
    lines = []
    for r in rows:
        job_title = str(r[0] or "").strip() or "Untitled role"
        company = str(r[1] or "").strip()
        score = int(r[2] or 0)
        line = f"{job_title} · {company}" if company else job_title
        if score > 0:
            line += f" ({score})"
        lines.append(line)
    body = "\n".join(lines) if lines else "Open Yuva Sangrakshan Yojana to see them."
    return title, body


def notify_hunt_digest(run_id: str) -> bool:
    """Send the morning digest for `run_id` if enabled and the hunt found new jobs. Never raises."""
    try:
        if not run_id or not digest_enabled():
            return False
        digest = build_digest(run_id)
        if digest is None:
            return False
        from app.platform.notify import notify

        return notify(*digest)
    except Exception as exc:
        logger.warning("Morning digest notification failed: %s", exc)
        return False
