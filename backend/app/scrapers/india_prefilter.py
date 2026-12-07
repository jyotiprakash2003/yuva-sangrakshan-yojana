"""v6 India relevance pack: deterministic filters that run before Vidhayak Ji's LLM, plus scam-shield storage.

- ``split_for_llm(jobs, profile)``: jobs that clearly don't fit the profile (needs 5+ years for a fresher,
  onsite abroad for an India-only user, obvious other-field roles like telecaller/driver for a developer)
  skip the LLM (saves quota) and get a deterministic low score instead. Borderline jobs still go to the
  LLM and just get a note added to their red flags. Nothing is deleted: skipped jobs stay in the ledger.
- ``filter_ats_jobs(jobs, profile)``: company-watchlist (Greenhouse/Lever/Ashby) boards list *every*
  opening worldwide; keep the ones whose role and location fit the profile.
- ``store_scam_assessments`` / ``backfill_scam_risk``: persist ``jobs.scam_risk`` / ``jobs.scam_flags_json``.
"""

from __future__ import annotations

import json
import re
import sqlite3
from typing import Any, Iterable

from app.scrapers.jobspy_scraper import _explicit_country, default_country_for_locations
from app.scrapers.scam_shield import assess

# ---------------------------------------------------------------------------
# Profile helpers
# ---------------------------------------------------------------------------

_GLOBAL_REMOTE_RE = re.compile(r"^\s*(?:remote|anywhere|worldwide|global|remote\s*\(?(?:global|worldwide|anywhere)\)?)\s*$", re.IGNORECASE)
_STOPWORDS = {
    "and", "the", "for", "with", "of", "in", "a", "an", "to", "or", "at", "on", "jr", "sr", "i", "ii", "iii",
    "role", "roles", "job", "jobs", "position", "remote", "intern", "internship", "trainee", "fresher", "entry",
    "level", "associate", "junior", "senior", "graduate",
}


def _profile_years(profile: dict[str, Any]) -> float:
    try:
        return max(0.0, float(profile.get("years_experience") or 0))
    except (TypeError, ValueError):
        return 0.0


def profile_country_scope(profile: dict[str, Any]) -> tuple[str | None, bool]:
    """(home_country, open_to_global_remote) from the profile's preferred locations.

    home_country is None when the user listed places in more than one country (no country filter then).
    """
    locs = [str(x).strip() for x in (profile.get("preferred_locations") or []) if str(x).strip()]
    countries = {c for c in (_explicit_country(loc) for loc in locs) if c}
    global_remote = any(_GLOBAL_REMOTE_RE.match(loc) for loc in locs)
    if len(countries) > 1:
        return None, True
    home = next(iter(countries), None) or default_country_for_locations(locs)
    return home, global_remote


def _role_tokens(profile: dict[str, Any]) -> set[str]:
    from app.agents.role_families import industry_tokens, related_titles

    roles = list(profile.get("target_roles") or [])
    industry = str(profile.get("industry") or "")
    # v6.0.1: related titles ("Roto/Paint Artist" for "Paint Artist") and the industry count as role words
    words: set[str] = set(industry_tokens(industry))
    for item in roles + related_titles(roles, industry) + list(profile.get("core_skills") or []):
        for tok in re.findall(r"[a-z0-9+#.]+", str(item).lower()):
            tok = tok.strip(".")
            if len(tok) >= 2 and tok not in _STOPWORDS:
                words.add(tok)
    return words


# ---------------------------------------------------------------------------
# Rules
# ---------------------------------------------------------------------------

# Obvious other-field titles. Only used when none of the user's target roles/skills share the field's words.
_OTHER_FIELD_TITLES: list[tuple[re.Pattern[str], set[str], str]] = [
    (re.compile(r"\b(?:tele\s*caller|tele\s*sales|telecalling|voice\s+process|non[\s-]?voice\s+process|bpo|call\s+cent(?:er|re))\b", re.I), {"telecaller", "telesales", "bpo", "voice", "call", "customer", "support"}, "telecalling/BPO"),
    (re.compile(r"\b(?:field\s+sales|sales\s+(?:executive|officer|associate|representative)|business\s+development\s+executive|insurance\s+(?:advisor|agent)|loan\s+(?:officer|agent))\b", re.I), {"sales", "business", "development", "bde", "insurance", "loan", "marketing"}, "field sales"),
    (re.compile(r"\b(?:delivery\s+(?:boy|executive|partner|associate)|driver|rider|security\s+guard|housekeeping|warehouse\s+(?:associate|helper|picker)|picker|packer|helper|cook|chef|waiter|electrician|plumber|fitter|welder)\b", re.I), {"delivery", "driver", "logistics", "warehouse", "operations", "security", "hospitality", "electrician", "mechanical", "electrical"}, "field/manual work"),
    (re.compile(r"\b(?:staff\s+nurse|nurse|nursing|pharmacist|lab\s+technician|medical\s+representative|physiotherapist|doctor|dentist)\b", re.I), {"nurse", "nursing", "medical", "pharmacy", "pharmacist", "healthcare", "doctor", "clinical", "lab"}, "healthcare"),
    (re.compile(r"\b(?:teacher|tutor|faculty|lecturer|professor|counsel+or)\b", re.I), {"teacher", "teaching", "tutor", "faculty", "education", "lecturer", "professor", "counsellor", "counselor", "trainer"}, "teaching"),
    (re.compile(r"\b(?:accountant|accounts\s+executive|tally|chartered\s+accountant|ca\s+articleship|audit\s+assistant)\b", re.I), {"accountant", "accounts", "accounting", "finance", "tally", "audit", "ca", "gst"}, "accounting"),
]
_SENIOR_TITLE_RE = re.compile(
    r"\b(?:senior|sr\.?|principal|staff\s+(?:software|engineer|data|ml|machine)|director|head\s+of|vice\s+president|vp|chief)\b",
    re.I,
)
_SOFT_SENIOR_TITLE_RE = re.compile(r"\b(?:lead|architect|manager)\b", re.I)


def assess_fit(job: dict[str, Any], profile: dict[str, Any]) -> tuple[str, str]:
    """Return (decision, reason). decision: 'keep' | 'mark' (borderline, still classified) | 'skip'."""
    user_years = _profile_years(profile)
    title = str(job.get("title") or "")
    marks: list[str] = []

    # 1. Experience far above the user's
    exp_min = job.get("experience_min")
    try:
        exp_min_f = float(exp_min) if exp_min is not None else None
    except (TypeError, ValueError):
        exp_min_f = None
    if exp_min_f is not None:
        gap = exp_min_f - user_years
        if exp_min_f >= 3 and gap >= 3:
            return "skip", f"needs {exp_min_f:g}+ years (you have {user_years:g})"
        if exp_min_f >= 2 and gap >= 2:
            marks.append(f"Asks for {exp_min_f:g}+ years (you have {user_years:g})")

    # 2. Clearly senior titles for a fresher
    if user_years < 1.5 and str(job.get("opportunity_type") or "job") != "internship":
        if _SENIOR_TITLE_RE.search(title):
            return "skip", "senior-level title for a fresher profile"
        if _SOFT_SENIOR_TITLE_RE.search(title):
            marks.append("Title sounds senior for a fresher")

    # 3. Location outside the user's country
    home, global_remote = profile_country_scope(profile)
    job_country = _explicit_country(str(job.get("location") or ""))
    if home and job_country and job_country != home:
        is_remote = str(job.get("work_mode") or "") == "Remote"
        if not is_remote:
            return "skip", f"located outside {home} ({job.get('location')})"
        if not global_remote:
            return "skip", f"remote role limited to {job_country}"
        marks.append(f"Remote role listed for {job_country}; check it hires from {home}")

    # 4. Obvious other-field role
    tokens = _role_tokens(profile)
    if tokens:
        for pat, field_words, label in _OTHER_FIELD_TITLES:
            if pat.search(title) and not (tokens & field_words):
                return "skip", f"{label} role doesn't match your target roles"

    if marks:
        return "mark", "; ".join(marks)
    return "keep", ""


def split_for_llm(
    jobs: list[dict[str, Any]],
    profile: dict[str, Any],
) -> tuple[list[dict[str, Any]], list[tuple[dict[str, Any], str]], dict[str, str], list[str]]:
    """Partition jobs before Vidhayak Ji.

    Returns (to_llm, skipped[(job, reason)], marks{job_id: note}, summary_notes).
    """
    to_llm: list[dict[str, Any]] = []
    skipped: list[tuple[dict[str, Any], str]] = []
    marks: dict[str, str] = {}
    for job in jobs:
        try:
            decision, reason = assess_fit(job, profile)
        except Exception:
            decision, reason = "keep", ""
        if decision == "skip":
            skipped.append((job, reason))
            continue
        if decision == "mark":
            marks[str(job.get("id"))] = reason
        to_llm.append(job)
    return to_llm, skipped, marks, summarize(skipped, marks)


def summarize(skipped: list[tuple[dict[str, Any], str]], marks: dict[str, str]) -> list[str]:
    """Human-readable hunt-log lines, e.g. 'India filter: skipped 34 jobs needing 3+ years (you have 0)'."""
    if not skipped and not marks:
        return []
    groups: dict[str, int] = {}
    for _job, reason in skipped:
        key = reason
        m = re.match(r"needs (\d+(?:\.\d+)?)\+ years \(you have ([\d.]+)\)", reason)
        if m:
            key = f"needing {int(float(m.group(1)))}+ years"
        elif reason.startswith("located outside"):
            key = reason.split(" (")[0]
        elif reason.startswith("remote role limited to"):
            key = "remote only for another country"
        groups[key] = groups.get(key, 0) + 1
    notes: list[str] = []
    if skipped:
        # Collapse "needing N+ years" buckets into one line
        exp_total = sum(v for k, v in groups.items() if k.startswith("needing "))
        parts: list[str] = []
        if exp_total:
            mins = sorted(int(re.findall(r"\d+", k)[0]) for k in groups if k.startswith("needing "))
            parts.append(f"{exp_total} needing {mins[0]}+ years")
        for k, v in sorted(groups.items(), key=lambda kv: -kv[1]):
            if not k.startswith("needing "):
                parts.append(f"{v} {k}")
        notes.append(
            f"India filter: skipped {len(skipped)} job{'s' if len(skipped) != 1 else ''} before Vidhayak Ji "
            f"(saves AI quota): " + "; ".join(parts) + ". They stay in the ledger as low priority."
        )
    if marks:
        notes.append(f"India filter: {len(marks)} borderline job{'s' if len(marks) != 1 else ''} flagged for a closer look.")
    return notes


def skipped_classifications(
    skipped: list[tuple[dict[str, Any], str]],
    profile: dict[str, Any],
) -> list[dict[str, Any]]:
    """Deterministic low-priority classifications for skipped jobs (same shape as Vidhayak Ji's)."""
    from app.agents.vidhayak_ji import _heuristic_classify

    out: list[dict[str, Any]] = []
    for job, reason in skipped:
        cls = _heuristic_classify(job, profile)
        cls["match_score"] = min(int(cls.get("match_score") or 0), 30)
        cls["triage_bucket"] = "low"
        cls["ask_user_question"] = ""
        flag = f"Skipped by India filter: {reason}"
        cls["red_flags"] = [flag] + [f for f in (cls.get("red_flags") or []) if f != flag][:4]
        cls["match_summary"] = f"{flag}. {cls.get('match_summary') or ''}".strip()[:450]
        out.append(cls)
    return out


def apply_marks(classifications: list[dict[str, Any]], marks: dict[str, str]) -> None:
    """Add the borderline note as the first red flag of LLM-classified jobs (in place)."""
    if not marks:
        return
    for cls in classifications:
        note = marks.get(str(cls.get("job_id")))
        if note:
            flags = [f for f in (cls.get("red_flags") or []) if f != note]
            cls["red_flags"] = [note] + flags[:7]


# ---------------------------------------------------------------------------
# ATS watchlist role/location filter
# ---------------------------------------------------------------------------

_TECH_FAMILY = {
    "software", "engineer", "engineering", "developer", "sde", "programmer", "frontend",
    "front-end", "backend", "back-end", "fullstack", "full-stack", "full", "stack", "web", "mobile", "android",
    "ios", "data", "analyst", "analytics", "scientist", "ml", "ai", "machine", "learning", "devops", "cloud",
    "sre", "qa", "test", "testing", "automation", "security", "platform", "infrastructure", "python", "java",
    "javascript", "typescript", "react", "node", "go", "golang", "product", "design", "designer", "ui", "ux",
}


def ats_job_matches_profile(job: dict[str, Any], profile: dict[str, Any]) -> tuple[bool, str]:
    """Role + location relevance for a single company-board posting (conservative)."""
    title = str(job.get("title") or "").lower()
    title_tokens = set(re.findall(r"[a-z0-9+#]+", title))
    tokens = _role_tokens(profile)

    # Role: at least one meaningful word shared with target roles/skills, or both clearly tech.
    if tokens:
        if not (title_tokens & tokens):
            profile_tech = bool(tokens & _TECH_FAMILY)
            job_tech = bool(title_tokens & _TECH_FAMILY)
            if not (profile_tech and job_tech):
                return False, "role"

    # Location: drop non-remote roles in another country; keep unknown locations.
    home, global_remote = profile_country_scope(profile)
    loc = str(job.get("location") or "")
    job_country = _explicit_country(loc)
    if home and job_country and job_country != home:
        if str(job.get("work_mode") or "") != "Remote" or not global_remote:
            return False, "location"
    return True, ""


def filter_ats_jobs(
    jobs: list[dict[str, Any]],
    profile: dict[str, Any] | None,
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """Keep ATS-board jobs relevant to the profile. Returns (kept, {'role': n, 'location': n})."""
    if not profile:
        return list(jobs), {}
    kept: list[dict[str, Any]] = []
    dropped: dict[str, int] = {}
    for job in jobs:
        try:
            ok, why = ats_job_matches_profile(job, profile)
        except Exception:
            ok, why = True, ""
        if ok:
            kept.append(job)
        else:
            dropped[why] = dropped.get(why, 0) + 1
    return kept, dropped


# ---------------------------------------------------------------------------
# Scam shield persistence
# ---------------------------------------------------------------------------

SCAM_BACKFILL_SETTING = "scam_shield_rowid_watermark"


def scam_columns_present(conn: sqlite3.Connection) -> bool:
    cols = {r[1] for r in conn.execute("PRAGMA table_info(jobs)").fetchall()}
    return "scam_risk" in cols and "scam_flags_json" in cols


def store_scam_assessments(conn: sqlite3.Connection, jobs: Iterable[dict[str, Any]]) -> dict[str, int]:
    """Assess and store scam risk for jobs that already have an ``id`` in the DB."""
    counts = {"none": 0, "caution": 0, "high": 0}
    if not scam_columns_present(conn):
        return counts
    for job in jobs:
        jid = job.get("id")
        if not jid:
            continue
        try:
            risk, reasons = assess(job)
        except Exception:
            continue
        counts[risk] = counts.get(risk, 0) + 1
        conn.execute(
            "UPDATE jobs SET scam_risk = ?, scam_flags_json = ? WHERE id = ?",
            (risk, json.dumps(reasons, ensure_ascii=False), jid),
        )
    return counts


def assess_and_store_job(job_id: str) -> tuple[str, list[str]] | None:
    """Re-assess one job by id (e.g. right after a job is pasted). Returns (risk, reasons) or None."""
    from app.db.database import get_connection

    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
        if row is None:
            return None
        job = dict(row)
        store_scam_assessments(conn, [job])
        conn.commit()
        return assess(job)
    finally:
        conn.close()


def backfill_scam_risk(batch_size: int = 500) -> int:
    """Assess jobs not yet seen by the scam shield (rowid watermark in app_settings). Cheap and idempotent."""
    from app.db.database import get_connection

    conn = get_connection()
    done = 0
    try:
        if not scam_columns_present(conn):
            return 0
        row = conn.execute("SELECT value FROM app_settings WHERE key = ?", (SCAM_BACKFILL_SETTING,)).fetchone()
        try:
            watermark = int(row["value"]) if row is not None else 0
        except (TypeError, ValueError):
            watermark = 0
        while True:
            rows = conn.execute(
                """
                SELECT rowid AS _rid, id, title, company, description_clean, description_raw, apply_url, salary_display
                FROM jobs WHERE rowid > ? ORDER BY rowid ASC LIMIT ?
                """,
                (watermark, batch_size),
            ).fetchall()
            if not rows:
                break
            store_scam_assessments(conn, [dict(r) for r in rows])
            watermark = int(rows[-1]["_rid"])
            conn.execute(
                """
                INSERT INTO app_settings (key, value, updated_at) VALUES (?, ?, datetime('now'))
                ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = datetime('now')
                """,
                (SCAM_BACKFILL_SETTING, str(watermark)),
            )
            conn.commit()
            done += len(rows)
        return done
    finally:
        conn.close()


def known_dedupe_hashes(conn: sqlite3.Connection, hashes: Iterable[str]) -> set[str]:
    """Which of these dedupe hashes are already in the jobs table (so we don't re-fetch their details)."""
    wanted = [h for h in {str(h) for h in hashes if h}]
    found: set[str] = set()
    for i in range(0, len(wanted), 500):
        chunk = wanted[i : i + 500]
        placeholders = ",".join("?" for _ in chunk)
        for r in conn.execute(f"SELECT dedupe_hash FROM jobs WHERE dedupe_hash IN ({placeholders})", chunk):
            found.add(str(r[0]))
    return found
