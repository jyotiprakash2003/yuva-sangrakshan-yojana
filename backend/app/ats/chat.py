"""v6 ATS: deterministic PA Sir answers for "what's my ATS score" / "how well do I fit the X job"."""

from __future__ import annotations

import re
from typing import Any

ATS_INTENT_RE = re.compile(
    r"\bats\b|\bapplicant tracking\b|\b(?:job\s+)?fit\s+score\b|\bresume\s+score\b|\bcv\s+score\b"
    r"|\bhow\s+(?:well|good|much)\b[^.?!]{0,40}\b(?:resume|cv|profile|i)\b[^.?!]{0,30}\b(?:fit|match)"
    r"|\b(?:resume|cv)\b[^.?!]{0,30}\b(?:fit|match(?:es)?|score|rating|rate)\b[^.?!]{0,10}\b(?:for|with|to|against)\b"
    r"|\b(?:do|does|am)\s+(?:i|my\s+(?:resume|cv))\s+(?:fit|match)\b",
    re.IGNORECASE,
)


def is_ats_question(message: str) -> bool:
    return bool(ATS_INTENT_RE.search(message or ""))


def _pick_job(message: str, context_jobs: list[Any], job_id: str | None) -> Any | None:
    if job_id:
        for r in context_jobs:
            if r["id"] == job_id:
                return r
    low = (message or "").lower()
    for r in context_jobs:
        comp = str(r["company"] or "").strip().lower()
        title = str(r["title"] or "").strip().lower()
        if (len(comp) >= 3 and re.search(rf"\b{re.escape(comp)}\b", low)) or (len(title) >= 4 and title in low):
            return r
    return None


def build_ats_reply(message: str, context_jobs: list[Any], job_id: str | None = None) -> str | None:
    """Return a Markdown reply, or None when this isn't an ATS/fit question."""
    if not is_ats_question(message):
        return None
    from app.ats import service

    job_row = _pick_job(message, context_jobs, job_id)
    wants_fit = job_row is not None or bool(re.search(r"\bfit\b|\bmatch", message or "", re.IGNORECASE))
    try:
        if job_row is not None:
            fit = service.get_job_fit(str(job_row["id"]))
            lines = [
                f"Your resume scores **{fit['score']}/100 Job Fit** for **{job_row['title']} @ {job_row['company']}**"
                + (" (deep check)." if fit.get("deep") else " (quick check: no AI used, same resume + JD always gives the same score)."),
                "",
                "**Breakdown:**",
            ]
            for b in fit["breakdown"]:
                lines.append(f"- {b['label']}: {b['score']}/{b['max']}: {b['detail']}")
            if fit.get("matched_keywords"):
                lines.append("")
                lines.append("**Matched:** " + ", ".join(fit["matched_keywords"][:10]))
            musts = [m["keyword"] for m in fit.get("missing_keywords", []) if m["importance"] == "must"]
            if musts:
                lines.append("**Missing (required):** " + ", ".join(musts[:8]))
            if fit.get("tips"):
                lines.append("")
                lines.append("**Top tips:**")
                lines.extend(f"- {t}" for t in fit["tips"][:3])
            lines.append("")
            lines.append(
                f"Open **{job_row['title']}** below for the full Job Fit, run a Deep check, or tailor your resume and see the score change."
            )
            return "\n".join(lines)

        rd = service.get_readiness()
        if rd is None:
            return "I can't score your resume yet: upload it on the **Profile** page first, then ask me again."
        lines = [f"Your **ATS Readiness is {rd['score']}/100**.", "", "**By category:**"]
        for cat in rd["breakdown"]:
            lines.append(f"- {cat['label']}: {cat['score']}/{cat['max']}")
        if rd.get("tips"):
            lines.append("")
            lines.append("**Top fixes:**")
            lines.extend(f"- {t}" for t in rd["tips"][:3])
        lines.append("")
        lines.append("See every check, and the plain text an ATS reads from your file, in the **ATS Readiness** card on the Profile page.")
        if wants_fit:
            lines.append(
                "\nTo see how well you fit a specific job, name the company or role (e.g. *how well does my resume fit the Infosys job?*)."
            )
        return "\n".join(lines)
    except service.NoResumeError:
        return "I can't score your resume yet: upload it on the **Profile** page first, then ask me again."
    except Exception as exc:  # fall back to the normal chat reply
        return f"I couldn't compute your ATS score right now ({exc})."
