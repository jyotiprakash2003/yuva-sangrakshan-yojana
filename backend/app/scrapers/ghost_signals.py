"""v7 Ghost-job signals: deterministic "is this posting real and still open?" checks.

``assess(job, history) -> (risk, reasons)`` where risk is ``"none" | "maybe" | "likely"``.

Design rules (same spirit as the scam shield):
- No network, no LLM, no randomness. The same data always gives the same verdict.
- Uses only what is already on this machine: earlier hunts (reposts), the posting date, applicant
  counts and the posting text.
- Never hides a job and never changes match_score. It only adds a chip and reasons.

``posting_key`` identifies "the same role at the same company in the same city" across sources and
reposts. Unlike ``compute_dedupe_hash`` it deliberately leaves out the URL, because a repost gets a new URL.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import sqlite3
from datetime import datetime, timezone
from typing import Any, Iterable

from app.scrapers.normalizer import _norm_token

logger = logging.getLogger(__name__)

RISK_NONE = "none"
RISK_MAYBE = "maybe"
RISK_LIKELY = "likely"
VALID_RISKS = (RISK_NONE, RISK_MAYBE, RISK_LIKELY)

STRONG, MEDIUM, WEAK = 3, 2, 1

_CITY_ALIASES = {
    "bangalore": "bengaluru",
    "bengaluru urban": "bengaluru",
    "bombay": "mumbai",
    "navi mumbai": "mumbai",
    "gurgaon": "gurugram",
    "calcutta": "kolkata",
    "madras": "chennai",
    "bbsr": "bhubaneswar",
    "bhubaneshwar": "bhubaneswar",
    "new delhi": "delhi",
    "delhi ncr": "delhi",
    "poona": "pune",
    "trivandrum": "thiruvananthapuram",
    "cuttack odisha": "cuttack",
}
_REMOTE_RE = re.compile(r"\b(?:remote|work from home|wfh|anywhere)\b", re.IGNORECASE)

_FRESHER_RE = re.compile(r"\b(?:fresher|freshers|entry[\s-]level|graduate trainee|0\s*-\s*1\s*(?:yrs?|years?))\b", re.IGNORECASE)
_EVERGREEN_RE = re.compile(
    r"\b(?:always\s+hiring|talent\s+(?:pool|community|network)|future\s+(?:opportunities|openings|roles)|"
    r"general\s+application|expression\s+of\s+interest|evergreen\s+(?:role|position|requisition)|"
    r"pipeline\s+(?:role|position|requisition)|we\s+are\s+always\s+looking)\b",
    re.IGNORECASE,
)

REPOST_LIKELY_MIN_ROWS = 3
REPOST_LIKELY_MIN_DAYS = 30
REPOST_MAYBE_MIN_DAYS = 14
OLD_POSTING_DAYS = 30
FLOODED_APPLICANTS = 500


def normalize_city(location: str) -> str:
    """'Bangalore, Karnataka, India' -> 'bengaluru'; anything remote -> 'remote'."""
    loc = str(location or "")
    if _REMOTE_RE.search(loc):
        return "remote"
    first = loc.split(",")[0].split("/")[0].split("(")[0]
    city = _norm_token(first)
    return _CITY_ALIASES.get(city, city)


def posting_key(company: str, title: str, location: str) -> str:
    """Stable key for one role at one company in one city, independent of source and URL."""
    payload = "|".join(
        (_norm_token(company, strip_company_suffix=True), _norm_token(title), normalize_city(location))
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _parse_ts(val: Any) -> datetime | None:
    s = str(val or "").strip().replace("Z", "+00:00")
    if not s:
        return None
    try:
        dt = datetime.fromisoformat(s)
    except ValueError:
        try:
            dt = datetime.fromisoformat(s[:10])
        except ValueError:
            return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _days_between(a: datetime | None, b: datetime | None) -> float | None:
    if a is None or b is None:
        return None
    return abs((b - a).total_seconds()) / 86400.0


def assess(job: dict[str, Any], history: dict[str, Any] | None = None) -> tuple[str, list[str]]:
    """Return (risk, reasons). `history` = {"rows": n, "first_seen": ts, "last_seen": ts} for this posting_key."""
    points = 0
    strong = False
    reasons: list[str] = []

    # 1. Reposted: the same role at the same company/city keeps coming back under new links.
    h = history or {}
    rows = int(h.get("rows") or 0)
    span = _days_between(_parse_ts(h.get("first_seen")), _parse_ts(h.get("last_seen")))
    if rows >= REPOST_LIKELY_MIN_ROWS and span is not None and span >= REPOST_LIKELY_MIN_DAYS:
        strong = True
        points += STRONG
        reasons.append(f"Reposted {rows} times over {int(span)} days")
    elif rows >= 2 and span is not None and span >= REPOST_MAYBE_MIN_DAYS:
        points += MEDIUM
        reasons.append(f"Posted again after {int(span)} days")

    # 2. Old posting that is still listed.
    posted = _parse_ts(job.get("posted_at"))
    seen = _parse_ts(job.get("scraped_at")) or datetime.now(timezone.utc)
    age = _days_between(posted, seen)
    if posted is not None and posted <= seen and age is not None and age >= OLD_POSTING_DAYS:
        points += MEDIUM
        reasons.append(f"Posted {int(age)} days ago and still listed")

    # 3. A "fresher" job that asks for 2+ years.
    text = f"{job.get('title') or ''}\n{job.get('description_clean') or job.get('description_raw') or ''}"
    exp_min = job.get("experience_min")
    try:
        exp_min_f = float(exp_min) if exp_min is not None else None
    except (TypeError, ValueError):
        exp_min_f = None
    if exp_min_f is not None and exp_min_f >= 2 and _FRESHER_RE.search(text):
        points += MEDIUM
        reasons.append(f"Says fresher but asks for {exp_min_f:g}+ years")

    # 4. Evergreen / talent-pool wording: there may be no actual opening.
    if _EVERGREEN_RE.search(text):
        points += MEDIUM
        reasons.append("Talent-pool or 'always hiring' wording")

    # 5. Flooded: very many applicants already (weak on its own).
    try:
        applicants = int(job.get("applicants_count")) if job.get("applicants_count") is not None else None
    except (TypeError, ValueError):
        applicants = None
    if applicants is not None and applicants > FLOODED_APPLICANTS:
        points += WEAK
        reasons.append(f"Over {FLOODED_APPLICANTS} applicants already")

    if strong or points >= 4:
        return RISK_LIKELY, reasons
    if points >= 2:
        return RISK_MAYBE, reasons
    return RISK_NONE, []


# ── Storage ────────────────────────────────────────────────────────────────


def ghost_columns_present(conn: sqlite3.Connection) -> bool:
    cols = {r[1] for r in conn.execute("PRAGMA table_info(jobs)").fetchall()}
    return {"posting_key", "ghost_risk", "ghost_flags_json"} <= cols


def _fill_missing_keys(conn: sqlite3.Connection, limit: int = 2000) -> int:
    rows = conn.execute(
        "SELECT id, company, title, location FROM jobs WHERE posting_key IS NULL LIMIT ?", (limit,)
    ).fetchall()
    for r in rows:
        conn.execute(
            "UPDATE jobs SET posting_key = ? WHERE id = ?",
            (posting_key(r["company"] or "", r["title"] or "", r["location"] or ""), r["id"]),
        )
    return len(rows)


def refresh(conn: sqlite3.Connection, keys: Iterable[str] | None = None) -> dict[str, int]:
    """Recompute ghost risk for every job sharing one of `keys` (all jobs when None). Commits."""
    counts = {RISK_NONE: 0, RISK_MAYBE: 0, RISK_LIKELY: 0}
    if not ghost_columns_present(conn):
        return counts
    while _fill_missing_keys(conn):
        pass
    if keys is None:
        key_list = [r[0] for r in conn.execute("SELECT DISTINCT posting_key FROM jobs WHERE posting_key IS NOT NULL")]
    else:
        key_list = sorted({k for k in keys if k})
    for i in range(0, len(key_list), 400):
        chunk = key_list[i : i + 400]
        marks = ",".join("?" for _ in chunk)
        hist = {
            r["posting_key"]: {"rows": r["n"], "first_seen": r["first_seen"], "last_seen": r["last_seen"]}
            for r in conn.execute(
                f"SELECT posting_key, COUNT(*) AS n, MIN(scraped_at) AS first_seen, MAX(scraped_at) AS last_seen "
                f"FROM jobs WHERE posting_key IN ({marks}) GROUP BY posting_key",
                chunk,
            )
        }
        for job in conn.execute(f"SELECT * FROM jobs WHERE posting_key IN ({marks})", chunk).fetchall():
            d = dict(job)
            risk, reasons = assess(d, hist.get(d["posting_key"]))
            counts[risk] += 1
            if risk != (d.get("ghost_risk") or RISK_NONE) or json.dumps(reasons) != (d.get("ghost_flags_json") or "[]"):
                conn.execute(
                    "UPDATE jobs SET ghost_risk = ?, ghost_flags_json = ? WHERE id = ?",
                    (risk, json.dumps(reasons), d["id"]),
                )
    conn.commit()
    return counts


def refresh_for_jobs(conn: sqlite3.Connection, job_ids: Iterable[str]) -> dict[str, int]:
    """After a hunt: give new jobs a key, then refresh every job sharing their keys (older copies too)."""
    if not ghost_columns_present(conn):
        return {RISK_NONE: 0, RISK_MAYBE: 0, RISK_LIKELY: 0}
    _fill_missing_keys(conn)
    ids = [i for i in job_ids if i]
    keys: set[str] = set()
    for i in range(0, len(ids), 400):
        chunk = ids[i : i + 400]
        marks = ",".join("?" for _ in chunk)
        keys.update(
            r[0] for r in conn.execute(f"SELECT posting_key FROM jobs WHERE id IN ({marks})", chunk) if r[0]
        )
    return refresh(conn, keys)


def backfill() -> int:
    """One-time pass for databases from before v7 (runs off the startup path). Returns jobs assessed."""
    from app.db.database import get_connection, get_setting, set_setting

    if get_setting("ghost_backfill_v1", "") == "done":
        return 0
    conn = get_connection()
    try:
        counts = refresh(conn, None)
    finally:
        conn.close()
    set_setting("ghost_backfill_v1", "done")
    return sum(counts.values())
