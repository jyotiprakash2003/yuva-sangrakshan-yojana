"""Job Fit: deterministic resume-vs-job score out of 100.

Weights: must-have skills 40, nice-to-have 15, title alignment 10, experience fit 15,
education/certifications 10, parseability 10, minus up to 5 for keyword stuffing.

Requirements come either from ``quick_requirements`` (regex + synonym table, no LLM) or from
a cached LLM extraction (deep). The scorer itself never calls an LLM.
"""

from __future__ import annotations

import hashlib
import re
from datetime import datetime, timezone
from typing import Any

from app.ats.readiness import compute_readiness, parse_ratio as _parse_ratio
from app.ats.resume_parse import DEGREE_RANK, find_degrees, highest_degree_rank
from app.ats.synonyms import SKILLS, canonicalize, find_skill_counts, find_skills, term_present

MAX_MUST = 12
MAX_NICE = 10

_NICE_HEADING_RE = re.compile(
    r"\b(?:nice|good)[\s\-]to[\s\-]have\b|\bpreferred\b|\bbonus\b|\bplus points?\b|\bdesirable\b|\badded advantage\b|\boptional\b|\bwould be great\b|\bextra credit\b",
    re.IGNORECASE,
)
_MUST_HEADING_RE = re.compile(
    r"requirement|qualification|must[\s\-]have|what you(?:'|’)?ll need|what you need|skills|you have|who you are|eligibility|looking for|responsibilit|required|what you(?:'|’)?ll do|role|job description|criteria|competenc",
    re.IGNORECASE,
)
_IGNORE_HEADING_RE = re.compile(
    r"about (?:us|the company|company|our)|who we are|benefits|perks|what we offer|why join|our culture|life at|equal opportunity|compensation|about [A-Z]",
    re.IGNORECASE,
)
_NICE_INLINE_RE = re.compile(
    r"\bpreferred\b|\b(?:is|are|would be) a (?:big )?plus\b|\ba plus\b|\b(?:nice|good)[\s\-]to[\s\-]have\b|\bbonus\b|\badded advantage\b|\bdesirable\b|\bfamiliarity with\b|\bexposure to\b|\badvantageous\b",
    re.IGNORECASE,
)

CERT_PATTERNS: list[tuple[str, str]] = [
    ("AWS certification", r"\baws certified\b|\baws (?:solutions architect|cloud practitioner|developer associate)\b|\baws certification\b"),
    ("Azure certification", r"\baz-\d{3}\b|\bazure (?:fundamentals|certification|certified)\b|\bmicrosoft certified\b"),
    ("Google Cloud certification", r"\bgoogle cloud certified\b|\bgcp certification\b|\bassociate cloud engineer\b"),
    ("CCNA", r"\bccna\b"),
    ("PMP", r"\bpmp\b"),
    ("Scrum certification", r"\bcsm\b|\bpsm\b|\bcertified scrum\b|\bscrum master certification\b"),
    ("Salesforce certification", r"\bsalesforce certified\b|\bsalesforce certification\b"),
    ("Oracle certification", r"\boracle certified\b|\bocjp\b|\bocp\b"),
    ("CompTIA Security+", r"\bcomptia\b|\bsecurity\+"),
    ("CEH", r"\bceh\b|\bcertified ethical hacker\b"),
    ("Six Sigma", r"\bsix sigma\b|\blean six sigma\b"),
    ("ITIL", r"\bitil\b"),
    ("NISM", r"\bnism\b"),
    ("Tally certification", r"\btally (?:certified|certification)\b"),
    ("Google Ads certification", r"\bgoogle ads certif\w*\b"),
    ("Google Analytics certification", r"\bgoogle analytics (?:certif\w*|iq)\b|\bgaiq\b"),
    ("HubSpot certification", r"\bhubspot (?:certified|certification)\b"),
]

_TITLE_STOP = {
    "senior", "sr", "junior", "jr", "i", "ii", "iii", "iv", "intern", "internship", "trainee", "fresher",
    "freshers", "graduate", "grad", "associate", "lead", "principal", "staff", "the", "and", "of", "for",
    "a", "an", "in", "at", "to", "with", "remote", "india", "hybrid", "onsite", "new", "entry", "level",
    "job", "role", "opening", "urgent", "hiring", "wfh", "work", "from", "home", "full", "time", "part",
    "contract", "f", "m", "x", "immediate", "joiner", "joiners", "summer", "winter", "2024", "2025", "2026",
}
_TITLE_ALIASES = {
    "sde": "software engineer",
    "swe": "software engineer",
    "dev": "developer",
    "developers": "developer",
    "engineers": "engineer",
    "frontend": "front end",
    "front-end": "front end",
    "backend": "back end",
    "back-end": "back end",
    "fullstack": "full stack",
    "full-stack": "full stack",
    "ml": "machine learning",
    "ai": "artificial intelligence",
    "qa": "quality assurance",
    "ui": "user interface",
    "ux": "user experience",
    "bde": "business development executive",
    "hr": "human resources",
    "mern": "full stack",
    "mean": "full stack",
}
_ROLE_EQUIV = {"developer": "engineer", "programmer": "engineer", "coder": "engineer", "executive": "associate"}
_SENIOR_TITLE_RE = re.compile(r"\b(?:senior|sr\.?|lead|principal|staff|manager|architect|head|director|vp)\b", re.IGNORECASE)
_FRESHER_TITLE_RE = re.compile(r"\b(?:intern|internship|trainee|fresher|freshers|graduate|entry[\s\-]level|apprentice|junior|jr\.?)\b", re.IGNORECASE)


def jd_text(job: dict[str, Any]) -> str:
    desc = str(job.get("description_clean") or "")
    if not desc and job.get("description_raw"):
        from app.scrapers.normalizer import strip_html

        desc = strip_html(str(job.get("description_raw") or ""))
    return desc


def jd_hash(job: dict[str, Any]) -> str:
    payload = f"{job.get('title') or ''}\n{job.get('company') or ''}\n{jd_text(job)}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _job_core_skills(job: dict[str, Any]) -> list[str]:
    raw = job.get("core_skills")
    if raw is None and job.get("core_skills_json"):
        import json

        try:
            raw = json.loads(job.get("core_skills_json") or "[]")
        except Exception:
            raw = []
    return [str(s) for s in (raw or []) if str(s).strip()]


def _degree_level_from_text(text: str) -> str | None:
    degs = [d for d in find_degrees(text) if d in DEGREE_RANK]
    if not degs:
        if re.search(r"\bany (?:graduate|degree)\b|\bgraduates?\b", text, re.IGNORECASE):
            return "bachelor"
        return None
    # The minimum degree mentioned is the bar ("B.Tech / MCA" -> bachelor's).
    return min(degs, key=lambda d: DEGREE_RANK[d])


def quick_requirements(job: dict[str, Any]) -> dict[str, Any]:
    """Deterministically extract requirements from a JD with regex + the synonym table."""
    title = str(job.get("title") or "")
    desc = jd_text(job)
    must: list[str] = []
    nice: list[str] = []

    def add(bucket: list[str], name: str) -> None:
        if name not in must and name not in nice and name not in bucket:
            bucket.append(name)

    for s in sorted(find_skills(title), key=lambda n: title.lower().find(n.lower()) if n.lower() in title.lower() else 999):
        add(must, s)

    mode = "must"
    edu_lines: list[str] = []
    cert_lines: list[str] = []
    for raw_line in desc.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        short = len(line) <= 70 and len(line.split()) <= 9
        if short and _IGNORE_HEADING_RE.search(line) and not find_skills(line):
            mode = "ignore"
            continue
        if short and _NICE_HEADING_RE.search(line) and (line.endswith(":") or len(line.split()) <= 6):
            mode = "nice"
            continue
        if short and _MUST_HEADING_RE.search(line) and (line.endswith(":") or len(line.split()) <= 5):
            mode = "must"
            continue
        if mode == "ignore":
            continue
        if re.search(r"degree|graduat|b\.?\s?tech|b\.?\s?e\b|bca|mca|mba|diploma|bachelor|master|b\.?\s?sc|b\.?\s?com|12th|10th", line, re.IGNORECASE):
            edu_lines.append(line)
        if re.search(r"certif|ccna|pmp|itil|six sigma|nism|az-\d{3}|comptia|ceh\b", line, re.IGNORECASE):
            cert_lines.append(line)
        counts = find_skill_counts(line)
        if not counts:
            continue
        # Order skills by where they appear in the line for stable output.
        ordered = sorted(counts.keys(), key=lambda n: (line.lower().find(n.lower()) if n.lower() in line.lower() else 500, n))
        target = nice if (mode == "nice" or _NICE_INLINE_RE.search(line)) else must
        for s in ordered:
            add(target, s)

    for s in _job_core_skills(job):
        canon = canonicalize(s) or s
        if canon not in nice:
            add(must, canon)

    min_years = job.get("experience_min")
    if min_years is None:
        from app.scrapers.normalizer import extract_experience

        min_years, _ = extract_experience(desc, title)
    education_text = " ".join(edu_lines)[:400]
    certs: list[str] = []
    cert_blob = "\n".join(cert_lines)
    for name, pat in CERT_PATTERNS:
        if re.search(pat, cert_blob, re.IGNORECASE):
            certs.append(name)

    return {
        "must_have": must[:MAX_MUST],
        "nice_to_have": nice[:MAX_NICE],
        "min_years": float(min_years) if min_years is not None else None,
        "education": _degree_level_from_text(education_text) if education_text else None,
        "education_text": education_text,
        "certifications": certs,
        "title": title,
        "source": "quick",
    }


def normalize_llm_requirements(payload: dict[str, Any], job: dict[str, Any]) -> dict[str, Any]:
    """Clean an LLM extraction into the same shape as ``quick_requirements``."""

    def clean_list(raw: Any, limit: int) -> list[str]:
        out: list[str] = []
        if not isinstance(raw, list):
            return out
        for item in raw:
            s = re.sub(r"\s+", " ", str(item or "")).strip(" .;:-")
            if not s or len(s) > 60:
                continue
            canon = canonicalize(s)
            name = canon or s
            if name.lower() not in {o.lower() for o in out}:
                out.append(name)
            if len(out) >= limit:
                break
        return out

    must = clean_list(payload.get("must_have"), MAX_MUST)
    nice = [n for n in clean_list(payload.get("nice_to_have"), MAX_NICE + 5) if n.lower() not in {m.lower() for m in must}][:MAX_NICE]
    min_years: float | None
    try:
        raw_y = payload.get("min_years")
        min_years = float(raw_y) if raw_y not in (None, "", "null") else None
        if min_years is not None and not (0 <= min_years <= 30):
            min_years = None
    except (TypeError, ValueError):
        min_years = None
    edu_raw = payload.get("education")
    if isinstance(edu_raw, list):
        edu_raw = ", ".join(str(e) for e in edu_raw)
    edu_text = str(edu_raw or "")[:300]
    certs_raw = payload.get("certifications")
    certs: list[str] = []
    if isinstance(certs_raw, list):
        for c in certs_raw:
            s = str(c or "").strip()
            if s and len(s) <= 80 and s not in certs:
                certs.append(s)
    return {
        "must_have": must,
        "nice_to_have": nice,
        "min_years": min_years,
        "education": _degree_level_from_text(edu_text) if edu_text else None,
        "education_text": edu_text,
        "certifications": certs[:6],
        "title": str(payload.get("title") or job.get("title") or "")[:160],
        "source": "llm",
    }


def _title_tokens(text: str) -> set[str]:
    low = re.sub(r"[^a-z0-9+#.\s\-]", " ", (text or "").lower())
    out: set[str] = set()
    for tok in re.split(r"[\s/,|()\-]+", low):
        tok = tok.strip(".")
        if not tok:
            continue
        expanded = _TITLE_ALIASES.get(tok, tok)
        for t in expanded.split():
            t = _ROLE_EQUIV.get(t, t)
            if t and t not in _TITLE_STOP and len(t) > 1:
                out.add(t)
    return out


def _cert_present(cert: str, resume_text: str) -> bool:
    for name, pat in CERT_PATTERNS:
        if name == cert:
            return re.search(pat, resume_text, re.IGNORECASE) is not None
    return term_present(cert, resume_text)


def score_fit(
    resume_text: str,
    requirements: dict[str, Any],
    job: dict[str, Any],
    *,
    profile: dict[str, Any] | None = None,
    parse_ratio: float | None = None,
    stuffed: bool | None = None,
) -> dict[str, Any]:
    """Deterministic Job Fit for one resume text against extracted requirements."""
    profile = profile or {}
    text = resume_text or ""
    if parse_ratio is None or stuffed is None:
        rd = compute_readiness(text, years_experience=float(profile.get("years_experience") or 0))
        if parse_ratio is None:
            parse_ratio = _parse_ratio(rd)
        if stuffed is None:
            stuffed = bool(rd.get("keyword_stuffing"))
    resume_skills = find_skills(text)

    def has(term: str) -> bool:
        if term in SKILLS or term in ("Go", "R", "C", "Swift", "Excel"):
            return term in resume_skills
        return term_present(term, text)

    must = list(requirements.get("must_have") or [])
    nice = list(requirements.get("nice_to_have") or [])
    must_hit = [m for m in must if has(m)]
    must_miss = [m for m in must if not has(m)]
    nice_hit = [n for n in nice if has(n)]
    nice_miss = [n for n in nice if not has(n)]

    breakdown: list[dict[str, Any]] = []
    tips: list[str] = []

    if must:
        must_score = round(40 * len(must_hit) / len(must))
        must_detail = f"{len(must_hit)} of {len(must)} required skills found in your resume."
    else:
        must_score = 20
        must_detail = "No clear required skills found in this JD; scored as neutral (20/40)."
    breakdown.append({"key": "must_have", "label": "Must-have skills", "score": must_score, "max": 40, "detail": must_detail})

    if nice:
        nice_score = round(15 * len(nice_hit) / len(nice))
        nice_detail = f"{len(nice_hit)} of {len(nice)} nice-to-have skills found."
    else:
        nice_score = 15
        nice_detail = "The JD lists no nice-to-have skills."
    breakdown.append({"key": "nice_to_have", "label": "Nice-to-have skills", "score": nice_score, "max": 15, "detail": nice_detail})

    # Title alignment
    job_title = str(requirements.get("title") or job.get("title") or "")
    jt = _title_tokens(job_title)
    candidates = [str(r) for r in (profile.get("target_roles") or [])]
    candidates.append("\n".join(text.splitlines()[:12]))
    if not jt:
        title_score, title_detail = 10, "Job title has no specific role words."
    else:
        best = 0.0
        best_src = ""
        for c in candidates:
            ct = _title_tokens(c)
            if not ct:
                continue
            ov = len(jt & ct) / len(jt)
            if ov > best:
                best, best_src = ov, c
        title_score = round(10 * best)
        if best >= 0.99:
            title_detail = f"Your target role/headline matches '{job_title}'."
        elif best > 0:
            title_detail = f"Partly matches '{job_title}' (via '{best_src[:40]}')."
        else:
            title_detail = f"Neither your target roles nor your resume headline mention '{job_title}'."
            tips.append(
                f"If this role fits your goals, add '{job_title}' to your target roles and use a matching headline at the top of your resume."
            )
    breakdown.append({"key": "title", "label": "Title alignment", "score": title_score, "max": 10, "detail": title_detail})

    # Experience fit
    cand_years = float(profile.get("years_experience") or 0)
    min_years = requirements.get("min_years")
    if min_years is None:
        min_years = job.get("experience_min")
    fresher_role = bool(_FRESHER_TITLE_RE.search(job_title)) or str(job.get("opportunity_type") or "") == "internship"
    if min_years is None:
        if _SENIOR_TITLE_RE.search(job_title) and cand_years < 3 and not fresher_role:
            exp_score, exp_detail = 6, "No years stated, but the title suggests a senior role."
            tips.append("This title reads as senior. Apply only if your projects/internships show comparable responsibility.")
        else:
            exp_score, exp_detail = 15, "No minimum experience stated" + (" (fresher-friendly role)." if fresher_role else ".")
    else:
        my = float(min_years)
        if cand_years >= my:
            exp_score, exp_detail = 15, f"Needs {my:g}+ years; you have {cand_years:g}."
        else:
            gap = my - cand_years
            exp_score = 10 if gap <= 1 else (6 if gap <= 2 else 2)
            exp_detail = f"Needs {my:g}+ years; you have {cand_years:g} ({gap:g} short)."
            if gap > 2:
                tips.append(
                    f"This role asks for {my:g}+ years. As a fresher, prioritise roles that say 0-2 years, or apply only if your internships and projects are directly relevant."
                )
            else:
                tips.append("You're slightly under the experience ask. Lead with internships and projects that match the JD.")
    breakdown.append({"key": "experience", "label": "Experience fit", "score": exp_score, "max": 15, "detail": exp_detail})

    # Education + certifications
    edu_req = requirements.get("education")
    if edu_req and edu_req in DEGREE_RANK:
        have = highest_degree_rank(text)
        need = DEGREE_RANK[edu_req]
        if have >= need:
            edu_score, edu_detail = 6, f"Education requirement ({edu_req}) met."
        elif have >= 0:
            edu_score, edu_detail = 2, f"JD asks for {edu_req}; your resume shows a lower qualification."
        else:
            edu_score, edu_detail = 0, f"JD asks for {edu_req}; no degree found in your resume."
            tips.append("Add your education with degree name, college and year so the ATS can match the degree requirement.")
    else:
        edu_score, edu_detail = 6, "No specific degree requirement found."
    certs = list(requirements.get("certifications") or [])
    cert_hit = [c for c in certs if _cert_present(c, text)]
    if certs:
        cert_score = round(4 * len(cert_hit) / len(certs))
        cert_detail = f"{len(cert_hit)} of {len(certs)} certifications found."
    else:
        cert_score, cert_detail = 4, "No certifications required."
    breakdown.append({
        "key": "education",
        "label": "Education & certifications",
        "score": edu_score + cert_score,
        "max": 10,
        "detail": f"{edu_detail} {cert_detail}",
    })

    pr = max(0.0, min(1.0, float(parse_ratio or 0)))
    parse_score = round(10 * pr)
    breakdown.append({
        "key": "parseability",
        "label": "Parseability",
        "score": parse_score,
        "max": 10,
        "detail": "From your ATS Readiness parseability checks.",
    })
    if parse_score < 7:
        tips.append("Fix the parseability issues in ATS Readiness (layout, tables, contact info) so the ATS reads every section.")

    penalty = 0
    if stuffed:
        penalty = 5
        breakdown.append({
            "key": "stuffing",
            "label": "Keyword stuffing penalty",
            "score": -5,
            "max": 0,
            "detail": "Your resume repeats keywords unnaturally. Recruiters treat this as a red flag.",
        })
        tips.append("Remove repeated keywords. Mention each skill where you actually used it.")

    total = must_score + nice_score + title_score + exp_score + edu_score + cert_score + parse_score - penalty
    total = int(max(0, min(100, total)))

    missing = [
        {
            "keyword": m,
            "importance": "must",
            "tip": f"If you have used {m}, add it to your Skills section and show it in a project or internship bullet. If you haven't, don't add it: a short project with {m} is the honest way to close this gap.",
        }
        for m in must_miss
    ] + [
        {
            "keyword": n,
            "importance": "nice",
            "tip": f"Nice to have. If you have real experience with {n}, mention it; otherwise you can still apply.",
        }
        for n in nice_miss
    ]
    if must_miss:
        tips.insert(
            0,
            "Missing required keywords: " + ", ".join(must_miss[:5])
            + ". If you have this experience, add it using the JD's wording. Never claim skills you don't have.",
        )
    for c in certs:
        if c not in cert_hit:
            missing.append({"keyword": c, "importance": "nice", "tip": f"If you hold {c}, list it under Certifications."})

    return {
        "score": total,
        "breakdown": breakdown,
        "matched_keywords": must_hit + nice_hit,
        "missing_keywords": missing,
        "tips": tips[:6],
        "requirements": requirements,
        "computed_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }


def quick_fit_score(
    resume_text: str,
    job: dict[str, Any],
    *,
    profile: dict[str, Any] | None = None,
    parse_ratio: float | None = None,
    stuffed: bool | None = None,
) -> int:
    """Contract function: quick (no-LLM) 0-100 Job Fit for one job."""
    if not (resume_text or "").strip():
        return 0
    return int(
        score_fit(
            resume_text,
            quick_requirements(job),
            job,
            profile=profile,
            parse_ratio=parse_ratio,
            stuffed=stuffed,
        )["score"]
    )
