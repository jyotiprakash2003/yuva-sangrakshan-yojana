"""Text normalization, deterministic deduplication, and heuristic field extraction."""

from __future__ import annotations

import hashlib
import html
import re
from datetime import date, datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

_BLOCK_TAG_RE = re.compile(r"</?(?:p|div|br|li|ul|ol|h[1-6]|tr|section|article)\b[^>]*>", re.IGNORECASE)
_TAG_RE = re.compile(r"<[^>]+>")
_MULTI_SPACE_RE = re.compile(r"[ \t\r\f\v]+")
_MULTI_NEWLINE_RE = re.compile(r"\n{3,}")
_COMPANY_SUFFIX_RE = re.compile(
    r"\b(?:inc|incorporated|llc|ltd|limited|pvt|private|corp|corporation|co|gmbh|plc|technologies|labs)\b\.?",
    re.IGNORECASE,
)
_NON_ALNUM_RE = re.compile(r"[^a-z0-9]+")

_TRACKING_PARAM_PREFIXES = ("utm_", "lever-", "ashby_", "fbclid", "gclid", "mc_")
_TRACKING_PARAM_NAMES = {"ref", "referrer", "source", "src", "trk", "trkinfo", "currentjobid", "trackingid", "gh_src"}

_EXP_RANGE_RE = re.compile(
    r"\b(\d{1,2}(?:\.\d)?)\s*(?:-|–|—|to)\s*(\d{1,2}(?:\.\d)?)\s*\+?\s*(?:years?|yrs?)\b",
    re.IGNORECASE,
)
_EXP_SINGLE_RE = re.compile(
    r"(?:(?:at\s+least|minimum|min\.?|over)\s+)?(\d{1,2}(?:\.\d)?)\s*\+?\s*(?:years?|yrs?)\s+(?:of\s+)?(?:experience|exp\b|work|industry|professional|hands-on|software|engineering)",
    re.IGNORECASE,
)
_EXP_PLUS_RE = re.compile(r"\b(\d{1,2}(?:\.\d)?)\+\s*(?:years?|yrs?)\b", re.IGNORECASE)

_SALARY_PATTERNS = [
    # USD / EUR / GBP ranges e.g. $120,000 - $160,000 or $120k - $160k
    re.compile(
        r"([\$€£]\s?\d{2,3}(?:,\d{3})*(?:\.\d+)?\s?[kK]?\s*(?:-|–|—|to)\s*[\$€£]?\s?\d{2,3}(?:,\d{3})*(?:\.\d+)?\s?[kK]?(?:\s*(?:/|\bper\b)\s*(?:yr|year|annum|hr|hour|mo|month))?)",
        re.IGNORECASE,
    ),
    # INR LPA / monthly stipend ranges e.g. ₹15 - 25 LPA or ₹25,000 - ₹40,000 /month
    re.compile(
        r"((?:₹|INR|Rs\.?)\s*\d{1,3}(?:,\d{3})*(?:\.\d+)?\s?[kK]?\s*(?:-|–|—|to)\s*(?:₹|INR|Rs\.?)?\s*\d{1,3}(?:,\d{3})*(?:\.\d+)?\s*(?:LPA|lakhs?|L|K|CR|/\s*(?:mo|month)|per\s+month)?|\b\d{1,2}(?:\.\d+)?\s*(?:-|–|—|to)\s*\d{1,2}(?:\.\d+)?\s*LPA\b|(?:₹|INR|Rs\.?)\s*\d{1,3}(?:,\d{3})+(?:\s*(?:/|\bper\b)\s*(?:mo|month))?)",
        re.IGNORECASE,
    ),
    # USD/EUR/GBP explicit currency code e.g. USD 100,000 - 140,000
    re.compile(
        r"\b((?:USD|EUR|GBP|CAD|AUD|SGD|INR)\s*\d{2,3}(?:,\d{3})+(?:\s*(?:-|–|—|to)\s*(?:USD|EUR|GBP|CAD|AUD|SGD|INR)?\s*\d{2,3}(?:,\d{3})+)?)\b",
        re.IGNORECASE,
    ),
]

VALID_WORK_MODES = {"Remote", "Hybrid", "Onsite", "Unknown"}
VALID_SENIORITIES = {"Intern", "Junior", "Mid", "Senior", "Lead", "Staff", "Unknown"}


def strip_html(raw_html: str | None) -> str:
    """Convert HTML job descriptions into clean, readable plain text."""
    if not raw_html:
        return ""
    text = html.unescape(str(raw_html))
    # Unescape twice in case upstream double-encoded entities (common in Greenhouse/RSS)
    if "&lt;" in text or "&gt;" in text or "&amp;" in text:
        text = html.unescape(text)
    text = _BLOCK_TAG_RE.sub("\n", text)
    text = _TAG_RE.sub(" ", text)
    text = text.replace("\xa0", " ")
    lines = [_MULTI_SPACE_RE.sub(" ", line).strip() for line in text.splitlines()]
    cleaned = "\n".join(line for line in lines if line)
    cleaned = _MULTI_NEWLINE_RE.sub("\n\n", cleaned)
    return cleaned.strip()


def clean_inline(text: str | None) -> str:
    """Collapse whitespace for single-line fields like title, company, and location."""
    if not text:
        return ""
    unescaped = html.unescape(str(text)).replace("\xa0", " ")
    return _MULTI_SPACE_RE.sub(" ", unescaped.replace("\n", " ")).strip()


def canonicalize_url(url: str | None) -> str:
    """Normalize a job URL by stripping tracking params and trailing slashes."""
    if not url:
        return ""
    raw = str(url).strip()
    if not raw:
        return ""
    try:
        parsed = urlparse(raw)
        if not parsed.scheme or not parsed.netloc:
            return raw.lower().rstrip("/")
        filtered_params = [
            (k, v)
            for k, v in parse_qsl(parsed.query, keep_blank_values=False)
            if k.lower() not in _TRACKING_PARAM_NAMES
            and not any(k.lower().startswith(pref) for pref in _TRACKING_PARAM_PREFIXES)
        ]
        filtered_params.sort()
        normalized = urlunparse(
            (
                parsed.scheme.lower(),
                parsed.netloc.lower(),
                parsed.path.rstrip("/"),
                "",
                urlencode(filtered_params),
                "",
            )
        )
        return normalized
    except Exception:
        return raw.lower().rstrip("/")


def _norm_token(value: str, strip_company_suffix: bool = False) -> str:
    s = clean_inline(value).lower()
    if strip_company_suffix:
        s = _COMPANY_SUFFIX_RE.sub(" ", s)
    return _NON_ALNUM_RE.sub(" ", s).strip()


def compute_dedupe_hash(
    company: str,
    title: str,
    apply_url: str = "",
    location: str = "",
) -> str:
    """Deterministic SHA-256 hash of normalized (company|title|apply_url_or_location)."""
    norm_company = _norm_token(company, strip_company_suffix=True)
    norm_title = _norm_token(title)
    url_or_loc = canonicalize_url(apply_url) if apply_url else _norm_token(location)
    payload = f"{norm_company}|{norm_title}|{url_or_loc}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def infer_work_mode(
    title: str = "",
    location: str = "",
    description: str = "",
    is_remote: bool | None = None,
    workplace_type: str = "",
) -> str:
    """Heuristically classify Remote / Hybrid / Onsite / Unknown."""
    wp = clean_inline(workplace_type).lower()
    if wp:
        if "hybrid" in wp:
            return "Hybrid"
        if "remote" in wp:
            return "Remote"
        if "on-site" in wp or "onsite" in wp or "in-office" in wp or "office" in wp:
            return "Onsite"

    header = f"{title} {location}".lower()
    if "hybrid" in header:
        return "Hybrid"
    if "remote" in header or "work from home" in header or "wfh" in header or is_remote is True:
        return "Remote"
    if "on-site" in header or "onsite" in header or "in-office" in header or "in office" in header:
        return "Onsite"

    desc_sample = description[:2500].lower()
    if re.search(r"\bhybrid\b", desc_sample):
        return "Hybrid"
    if re.search(r"\b(?:fully\s+remote|100%\s+remote|remote-first|remote\s+role|work\s+from\s+home)\b", desc_sample):
        return "Remote"
    if re.search(r"\b(?:on-site|onsite|in-office|in\s+office|5\s+days\s+a\s+week\s+in\s+office)\b", desc_sample):
        return "Onsite"

    return "Unknown"


def extract_experience(description: str = "", title: str = "") -> tuple[float | None, float | None]:
    """Extract (experience_min, experience_max) in years using regex heuristics."""
    combined = f"{title}\n{description[:4000]}"

    m = _EXP_RANGE_RE.search(combined)
    if m:
        lo, hi = float(m.group(1)), float(m.group(2))
        if 0 <= lo <= hi <= 25:
            return lo, hi

    m = _EXP_SINGLE_RE.search(combined)
    if m:
        lo = float(m.group(1))
        if 0 <= lo <= 25:
            return lo, None

    m = _EXP_PLUS_RE.search(combined)
    if m:
        lo = float(m.group(1))
        if 0 <= lo <= 25:
            return lo, None

    title_lower = title.lower()
    if "intern" in title_lower or "internship" in title_lower:
        return 0.0, 1.0
    if "new grad" in title_lower or "fresher" in title_lower or "entry level" in title_lower:
        return 0.0, 2.0

    return None, None


_INTERNSHIP_TITLE_RE = re.compile(
    r"\b(?:intern|internship|internships|co-?op|apprentice|apprenticeship|summer\s+analyst|trainee)\b",
    re.IGNORECASE,
)
_APPLICANTS_FIRST_RE = re.compile(
    r"(?:be\s+among\s+the\s+first|less\s+than|under|fewer\s+than)\s+(\d{1,4})\s+applicants?",
    re.IGNORECASE,
)
_APPLICANTS_OVER_RE = re.compile(
    r"(?:over|more\s+than|at\s+least)\s+(\d{1,5})\s+applicants?",
    re.IGNORECASE,
)
_APPLICANTS_NUM_RE = re.compile(
    r"\b(\d{1,5})(\+?)\s+applicants?\b",
    re.IGNORECASE,
)


def infer_opportunity_type(title: str = "", job_type: str = "", description: str = "") -> str:
    """Classify posting as 'internship' or 'job' from source job_type and title/description."""
    if str(job_type or "").strip().lower() == "internship":
        return "internship"
    t = clean_inline(title)
    if _INTERNSHIP_TITLE_RE.search(t):
        return "internship"
    d_head = (description or "")[:500]
    if re.search(r"\b(?:summer|winter|paid)\s+internship\b", d_head, re.IGNORECASE):
        return "internship"
    return "job"


def extract_applicants_from_text(text: str | None) -> tuple[int | None, str]:
    """Parse disclosed applicant counts (e.g. from LinkedIn) into (numeric_upper_bound, display)."""
    if not text:
        return None, ""
    plain = strip_html(text) if "<" in text and ">" in text else str(text)
    m_first = _APPLICANTS_FIRST_RE.search(plain)
    if m_first:
        n = int(m_first.group(1))
        return n, f"< {n}"
    m_over = _APPLICANTS_OVER_RE.search(plain)
    if m_over:
        n = int(m_over.group(1))
        return n, f"{n}+"
    m_num = _APPLICANTS_NUM_RE.search(plain)
    if m_num:
        n = int(m_num.group(1))
        plus = m_num.group(2) or ""
        return n, f"{n}{plus}"
    return None, ""


def infer_seniority(title: str = "", experience_min: float | None = None) -> str:
    """Infer seniority bucket from title and optional experience_min."""
    t = clean_inline(title).lower()
    if any(k in t for k in ("intern", "internship", "co-op", "trainee")):
        return "Intern"
    if any(k in t for k in ("staff", "principal", "distinguished", "architect")):
        return "Staff"
    if any(k in t for k in ("lead", "manager", "head of", "director", "vp ", "founding")):
        return "Lead"
    if any(k in t for k in ("senior", "sr.", "sr ", "sde-3", "sde 3", "iii")):
        return "Senior"
    if any(k in t for k in ("junior", "jr.", "jr ", "entry", "associate", "graduate", "fresher", "sde-1", "sde 1")):
        return "Junior"
    if any(k in t for k in ("mid-level", "mid level", "sde-2", "sde 2", " ii")):
        return "Mid"

    if experience_min is not None:
        if experience_min < 1.5:
            return "Junior"
        if experience_min < 4.0:
            return "Mid"
        if experience_min < 7.0:
            return "Senior"
        return "Lead"

    return "Unknown"


def extract_salary(
    description: str = "",
    min_amount: Any = None,
    max_amount: Any = None,
    currency: str = "",
    interval: str = "",
    salary_hint: str = "",
) -> str:
    """Format structured salary values or extract a salary string from text."""
    hint = clean_inline(salary_hint)
    if hint:
        return hint[:120]

    def _to_num(val: Any) -> float | None:
        if val is None:
            return None
        try:
            f = float(val)
            if f != f or f <= 0:  # NaN or non-positive
                return None
            return f
        except (TypeError, ValueError):
            return None

    lo = _to_num(min_amount)
    hi = _to_num(max_amount)
    if lo is not None or hi is not None:
        curr = clean_inline(currency).upper() or "$"
        if curr == "USD":
            curr = "$"
        elif curr == "INR":
            curr = "₹"
        elif curr == "EUR":
            curr = "€"
        elif curr == "GBP":
            curr = "£"
        parts = []
        if lo is not None:
            parts.append(f"{curr}{lo:,.0f}")
        if hi is not None and hi != lo:
            parts.append(f"{curr}{hi:,.0f}")
        span = " - ".join(parts)
        iv = clean_inline(interval).lower()
        return f"{span} / {iv}" if iv else span

    sample = description[:4000]
    for pat in _SALARY_PATTERNS:
        m = pat.search(sample)
        if m:
            return clean_inline(m.group(1))[:120]

    return ""


def is_safe_http_url(url: str | None) -> bool:
    """Return True only for valid http:// or https:// URLs with a non-empty host."""
    if not url:
        return False
    raw = str(url).strip()
    if not raw:
        return False
    try:
        parsed = urlparse(raw)
        return parsed.scheme.lower() in ("http", "https") and bool(parsed.netloc)
    except Exception:
        return False


# v6 India: city spellings that should dedupe together (Bangalore == Bengaluru, Gurgaon == Gurugram ...)
_CITY_ALIASES = {
    "bangalore": "bengaluru",
    "blr": "bengaluru",
    "bengaluru urban": "bengaluru",
    "bhubaneshwar": "bhubaneswar",
    "bbsr": "bhubaneswar",
    "gurgaon": "gurugram",
    "bombay": "mumbai",
    "madras": "chennai",
    "calcutta": "kolkata",
    "new delhi": "delhi",
    "vizag": "visakhapatnam",
    "trivandrum": "thiruvananthapuram",
    "cochin": "kochi",
    "mysore": "mysuru",
    "mangalore": "mangaluru",
    "poona": "pune",
    "brahmapur": "berhampur",
    "baleswar": "balasore",
    "balangir": "bolangir",
}


def normalize_city(location: str = "") -> str:
    """First place-name of a location string, normalized ("Bangalore, Karnataka, India" -> "bengaluru")."""
    first = clean_inline(location).split(",")[0].split("/")[0].split("|")[0]
    first = re.sub(r"\((?:[^)]*)\)", " ", first)
    first = re.sub(r"\b(?:hybrid|on-?site|remote|in office)\b", " ", first, flags=re.IGNORECASE)
    tok = _norm_token(first)
    return _CITY_ALIASES.get(tok, tok)[:40]


def soft_dedupe_key(company: str, title: str, location: str = "", work_mode: str = "") -> tuple[str, str, str]:
    """Secondary cross-source soft-dedupe key: (norm_company, norm_title, loc_bucket).

    v6 India: only Remote roles collapse across locations. Onsite/Hybrid/Unknown keep the
    normalized city, so the same role in Bhubaneswar and Pune stays two separate openings.
    """
    norm_company = _norm_token(company, strip_company_suffix=True)
    norm_title = _norm_token(title)
    wm = clean_inline(work_mode).lower()
    if wm == "remote":
        loc_bucket = "remote"
    else:
        # Sources often disagree on Hybrid vs Onsite for the same posting, so the city alone is the bucket.
        city = normalize_city(location)
        loc_bucket = city or (wm if wm in ("hybrid", "onsite") else "")
    return (norm_company, norm_title, loc_bucket)


def parse_utc_datetime(value: Any) -> datetime | None:
    """Parse datetime, date, epoch seconds/ms, ISO-8601, or RFC-2822 into a UTC datetime."""
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        dt = value if value.tzinfo else value.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    if isinstance(value, date):
        return datetime(value.year, value.month, value.day, tzinfo=timezone.utc)
    if isinstance(value, (int, float)):
        try:
            ts = float(value)
            if ts != ts or ts <= 0:
                return None
            if ts > 1e12:  # epoch milliseconds
                ts = ts / 1000.0
            return datetime.fromtimestamp(ts, tz=timezone.utc)
        except Exception:
            return None

    s = str(value).strip()
    if not s:
        return None

    # ISO-8601 (handles 'Z', '+00:00', '-05:00', space separator, or bare YYYY-MM-DD)
    try:
        iso_candidate = s[:-1] + "+00:00" if s.endswith(("Z", "z")) else s
        dt = datetime.fromisoformat(iso_candidate)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except Exception:
        pass

    # RFC-2822 (RSS feeds: e.g. 'Fri, 06 Dec 2026 14:20:00 +0000')
    try:
        dt = parsedate_to_datetime(s)
        if dt is not None:
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.astimezone(timezone.utc)
    except Exception:
        pass

    # Fallback: leading YYYY-MM-DD
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})\b", s)
    if m:
        try:
            return datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)), tzinfo=timezone.utc)
        except Exception:
            return None

    return None


def normalize_timestamp(value: Any) -> str | None:
    """Normalize date/datetime/epoch/ISO-8601/RFC-2822 to canonical UTC 'YYYY-MM-DDTHH:MM:SSZ'."""
    dt = parse_utc_datetime(value)
    if dt is None:
        return None
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def normalize_job(raw: dict[str, Any]) -> dict[str, Any]:
    """Normalize a scraped job dict into the canonical shape for SQLite insertion."""
    title = clean_inline(raw.get("title")) or "Untitled Role"
    company = clean_inline(raw.get("company")) or "Unknown Company"
    location = clean_inline(raw.get("location"))
    raw_apply_url = str(raw.get("apply_url") or "").strip()
    apply_url = raw_apply_url if is_safe_http_url(raw_apply_url) else ""

    description_raw = str(raw.get("description_raw") or "")
    description_clean = str(raw.get("description_clean") or "").strip()
    if not description_clean and description_raw:
        description_clean = strip_html(description_raw)
    elif description_clean and "<" in description_clean and ">" in description_clean:
        description_clean = strip_html(description_clean)

    raw_work_mode = clean_inline(raw.get("work_mode"))
    if raw_work_mode in VALID_WORK_MODES and raw_work_mode != "Unknown":
        work_mode = raw_work_mode
    else:
        work_mode = infer_work_mode(
            title=title,
            location=location,
            description=description_clean,
            is_remote=raw.get("is_remote"),
            workplace_type=str(raw.get("workplace_type") or ""),
        )

    exp_min = raw.get("experience_min")
    exp_max = raw.get("experience_max")
    if exp_min is None and exp_max is None:
        exp_min, exp_max = extract_experience(description_clean, title)

    raw_seniority = clean_inline(raw.get("seniority"))
    seniority = (
        raw_seniority
        if raw_seniority in VALID_SENIORITIES and raw_seniority != "Unknown"
        else infer_seniority(title, exp_min)
    )

    salary_display = extract_salary(
        description=description_clean,
        min_amount=raw.get("min_amount"),
        max_amount=raw.get("max_amount"),
        currency=str(raw.get("currency") or ""),
        interval=str(raw.get("interval") or ""),
        salary_hint=str(raw.get("salary_display") or ""),
    )

    source = clean_inline(raw.get("source")).lower() or "unknown"
    source_layer = clean_inline(raw.get("source_layer")).lower() or "ats"
    opportunity_type = (
        str(raw.get("opportunity_type") or "").strip().lower()
        if str(raw.get("opportunity_type") or "").strip().lower() in ("job", "internship")
        else infer_opportunity_type(
            title=title,
            job_type=str(raw.get("job_type") or ""),
            description=description_clean,
        )
    )
    app_count = raw.get("applicants_count")
    app_display = clean_inline(raw.get("applicants_display"))
    if app_count is None and not app_display:
        app_count, app_display = extract_applicants_from_text(description_raw or description_clean)
    posted_at = normalize_timestamp(raw.get("posted_at"))
    dedupe_hash = compute_dedupe_hash(company, title, apply_url, location)

    return {
        "dedupe_hash": dedupe_hash,
        "title": title[:240],
        "normalized_role": clean_inline(raw.get("normalized_role"))[:160],
        "company": company[:160],
        "location": location[:160],
        "work_mode": work_mode,
        "experience_min": exp_min,
        "experience_max": exp_max,
        "seniority": seniority,
        "salary_display": salary_display,
        "opportunity_type": opportunity_type,
        "applicants_count": int(app_count) if app_count is not None else None,
        "applicants_display": app_display[:40],
        "source": source,
        "source_layer": source_layer,
        "apply_url": apply_url,
        "description_raw": description_raw[:40000],
        "description_clean": description_clean[:20000],
        "posted_at": posted_at,
    }
