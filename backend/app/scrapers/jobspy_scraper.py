"""Layer 1 Scraper: Async/threaded wrapper around python-jobspy."""

from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor
import math
import re
from typing import Any

import httpx

from .normalizer import extract_applicants_from_text, normalize_job

DEFAULT_JOBSPY_SITES = ["linkedin", "indeed", "glassdoor", "google", "naukri"]
_JOBSPY_EXECUTOR = ThreadPoolExecutor(max_workers=4, thread_name_prefix="jobspy")

_INDIA_LOCATION_MARKERS = (
    "india",
    "bengaluru",
    "bangalore",
    "blr",
    "hyderabad",
    "hyd",
    "mumbai",
    "navi mumbai",
    "thane",
    "delhi",
    "ncr",
    "noida",
    "gurgaon",
    "gurugram",
    "faridabad",
    "ghaziabad",
    "pune",
    "chennai",
    "kolkata",
    "bhubaneswar",
    "bhubaneshwar",
    "bbsr",
    "odisha",
    "orissa",
    "cuttack",
    "rourkela",
    "puri",
    "sambalpur",
    "ahmedabad",
    "gandhinagar",
    "surat",
    "vadodara",
    "rajkot",
    "jaipur",
    "jodhpur",
    "udaipur",
    "kota",
    "chandigarh",
    "mohali",
    "panchkula",
    "kochi",
    "cochin",
    "thiruvananthapuram",
    "trivandrum",
    "kozhikode",
    "indore",
    "bhopal",
    "coimbatore",
    "madurai",
    "tiruchirappalli",
    "trichy",
    "visakhapatnam",
    "vizag",
    "vijayawada",
    "tirupati",
    "warangal",
    "mysuru",
    "mysore",
    "mangaluru",
    "mangalore",
    "hubballi",
    "nagpur",
    "nashik",
    "aurangabad",
    "lucknow",
    "kanpur",
    "varanasi",
    "prayagraj",
    "patna",
    "ranchi",
    "jamshedpur",
    "dhanbad",
    "raipur",
    "bhilai",
    "guwahati",
    "dehradun",
    "haridwar",
    "shimla",
    "goa",
    "puducherry",
    "jammu",
    "srinagar",
    "durgapur",
    "siliguri",
    # v6 India: Odisha towns and districts (so a Berhampur/Balasore search isn't sent to the US)
    "berhampur",
    "brahmapur",
    "balasore",
    "baleswar",
    "baripada",
    "mayurbhanj",
    "jharsuguda",
    "angul",
    "talcher",
    "bhadrak",
    "jajpur",
    "kendrapara",
    "paradip",
    "paradeep",
    "jagatsinghpur",
    "koraput",
    "jeypore",
    "bargarh",
    "bolangir",
    "balangir",
    "titlagarh",
    "dhenkanal",
    "keonjhar",
    "kendujhar",
    "barbil",
    "rayagada",
    "sundargarh",
    "nayagarh",
    "khordha",
    "khurda",
    "jatni",
    "ganjam",
    "gopalpur",
    "kalahandi",
    "bhawanipatna",
    "nabarangpur",
    "malkangiri",
    "kandhamal",
    "phulbani",
    "boudh",
    "subarnapur",
    "sonepur",
    "deogarh",
    "gajapati",
    "paralakhemundi",
    "nuapada",
    "rairangpur",
    "burla",
    "hirakud",
    "choudwar",
    "konark",
    # v6 India: all states and union territories
    "andhra pradesh",
    "arunachal pradesh",
    "assam",
    "bihar",
    "chhattisgarh",
    "gujarat",
    "haryana",
    "himachal pradesh",
    "jharkhand",
    "karnataka",
    "kerala",
    "madhya pradesh",
    "maharashtra",
    "manipur",
    "meghalaya",
    "mizoram",
    "nagaland",
    "punjab",
    "rajasthan",
    "sikkim",
    "tamil nadu",
    "telangana",
    "tripura",
    "uttar pradesh",
    "uttarakhand",
    "west bengal",
    "andaman",
    "nicobar",
    "dadra",
    "nagar haveli",
    "daman",
    "kashmir",
    "ladakh",
    "lakshadweep",
    "pondicherry",
    # v6 India: common tier-2/3 cities and tech parks
    "new delhi",
    "greater noida",
    "secunderabad",
    "gachibowli",
    "hitec city",
    "madhapur",
    "whitefield",
    "electronic city",
    "hinjewadi",
    "pimpri",
    "chinchwad",
    "powai",
    "andheri",
    "kalyan",
    "panvel",
    "bhiwandi",
    "manesar",
    "bhiwadi",
    "amritsar",
    "ludhiana",
    "jalandhar",
    "patiala",
    "bathinda",
    "zirakpur",
    "agra",
    "meerut",
    "aligarh",
    "bareilly",
    "gorakhpur",
    "moradabad",
    "saharanpur",
    "jhansi",
    "allahabad",
    "gwalior",
    "jabalpur",
    "ujjain",
    "bilaspur",
    "korba",
    "durg",
    "bokaro",
    "hazaribagh",
    "gaya",
    "muzaffarpur",
    "bhagalpur",
    "darbhanga",
    "asansol",
    "kharagpur",
    "howrah",
    "haldia",
    "shillong",
    "imphal",
    "agartala",
    "aizawl",
    "kohima",
    "itanagar",
    "gangtok",
    "dibrugarh",
    "silchar",
    "jorhat",
    "tezpur",
    "nellore",
    "guntur",
    "kakinada",
    "rajahmundry",
    "kurnool",
    "anantapur",
    "karimnagar",
    "nizamabad",
    "khammam",
    "salem",
    "erode",
    "tiruppur",
    "vellore",
    "tirunelveli",
    "thoothukudi",
    "hosur",
    "thanjavur",
    "kanchipuram",
    "sriperumbudur",
    "belagavi",
    "belgaum",
    "dharwad",
    "davangere",
    "shivamogga",
    "ballari",
    "kalaburagi",
    "gulbarga",
    "udupi",
    "manipal",
    "thrissur",
    "kollam",
    "kannur",
    "palakkad",
    "kottayam",
    "calicut",
    "solapur",
    "kolhapur",
    "sangli",
    "amravati",
    "akola",
    "nanded",
    "jalgaon",
    "latur",
    "ahmednagar",
    "satara",
    "navsari",
    "vapi",
    "bharuch",
    "jamnagar",
    "bhavnagar",
    "junagadh",
    "gandhidham",
    "mehsana",
    "ajmer",
    "bikaner",
    "alwar",
    "bhilwara",
    "sikar",
    "panipat",
    "sonipat",
    "karnal",
    "ambala",
    "hisar",
    "rohtak",
    "roorkee",
    "rishikesh",
    "haldwani",
    "dharamshala",
    "baddi",
)

# Whole-word match so short markers don't fire inside other names ("kota" in "Dakota", "hyd" in "Hyde Park")
_INDIA_LOCATION_RE = re.compile(
    r"\b(?:" + "|".join(re.escape(m) for m in sorted(_INDIA_LOCATION_MARKERS, key=len, reverse=True)) + r")\b"
)

_LOCATION_ALIAS_NORMALIZATION: dict[str, str] = {
    "bbsr": "Bhubaneswar",
    "bhubaneshwar": "Bhubaneswar",
    "blr": "Bengaluru",
    "bangalore": "Bengaluru",
    "hyd": "Hyderabad",
    "ggn": "Gurugram",
    "gurgaon": "Gurugram",
    "vizag": "Visakhapatnam",
    "trivandrum": "Thiruvananthapuram",
    "tvm": "Thiruvananthapuram",
    "cochin": "Kochi",
    "mysore": "Mysuru",
    "mangalore": "Mangaluru",
    "trichy": "Tiruchirappalli",
    "ctc": "Cuttack",
    "rkl": "Rourkela",
    "amd": "Ahmedabad",
    "pnq": "Pune",
    "bom": "Mumbai",
    "ccu": "Kolkata",
    "maa": "Chennai",
    # v6 India: location presets ("Remote (India)" searches as Remote with country India)
    "remote (india)": "Remote",
    "remote india": "Remote",
    "remote, india": "Remote",
    "remote - india": "Remote",
    "brahmapur": "Berhampur",
    "baleswar": "Balasore",
    "balangir": "Bolangir",
    "kendujhar": "Keonjhar",
    "paradeep": "Paradip",
}


def _normalize_search_location(location: str) -> str:
    clean = (location or "").strip()
    if not clean:
        return "Remote"
    return _LOCATION_ALIAS_NORMALIZATION.get(clean.lower(), clean)


def _is_nan(val: Any) -> bool:
    if val is None:
        return True
    if isinstance(val, float) and math.isnan(val):
        return True
    return str(val).strip().lower() in ("nan", "none", "nat")


def _safe_str(val: Any) -> str:
    return "" if _is_nan(val) else str(val).strip()


def _safe_bool(val: Any) -> bool | None:
    if _is_nan(val):
        return None
    if isinstance(val, bool):
        return val
    s = str(val).strip().lower()
    if s in ("true", "1", "yes"):
        return True
    if s in ("false", "0", "no"):
        return False
    return None


_INDIA_NAME_RE = re.compile(r"\b(?:india|bharat)\b")
_USA_NAME_RE = re.compile(r"\b(?:usa|u\.s\.a?\.?|united states(?: of america)?)(?:\W|$)")
_UK_RE = re.compile(r"\b(?:uk|u\.k\.|united kingdom|england|london|manchester|edinburgh)\b")
_CANADA_RE = re.compile(r"\b(?:canada|toronto|vancouver|montreal|ottawa)\b")
_GERMANY_RE = re.compile(r"\b(?:germany|deutschland|berlin|munich|hamburg)\b")
_USA_RE = re.compile(
    r"\b(?:usa|u\.s\.a?\.?|united states|new york|san francisco|seattle|austin|boston|chicago|"
    r"los angeles|california|texas|washington dc|bay area)\b"
)


def _explicit_country(location: str) -> str | None:
    """Country named or clearly implied by a location string, or None when it is unknown/'Remote'."""
    low = (location or "").lower()
    # Explicit country names win over city markers ("Salem, Oregon, United States" is not India)
    if _INDIA_NAME_RE.search(low):
        return "India"
    if _USA_NAME_RE.search(low):
        return "USA"
    if _INDIA_LOCATION_RE.search(low):
        return "India"
    if _UK_RE.search(low):
        return "UK"
    if _CANADA_RE.search(low):
        return "Canada"
    if _GERMANY_RE.search(low):
        return "Germany"
    if _USA_RE.search(low):
        return "USA"
    return None


def default_country_for_locations(locations: list[str] | None) -> str | None:
    """v6 India: the country a user's location list points to (first explicit match wins)."""
    for loc in locations or []:
        c = _explicit_country(str(loc or ""))
        if c:
            return c
    return None


def default_country_for_profile(profile: dict[str, Any] | None) -> str:
    """v6 India: default country for 'Remote'/unknown searches, from the profile's preferred locations.

    YSY targets Indian job seekers, so a profile with no recognisable location defaults to India.
    """
    locs = (profile or {}).get("preferred_locations") or []
    return default_country_for_locations([str(x) for x in locs if x]) or "India"


def _country_for_location(location: str, default_country: str | None = None) -> str:
    """Resolve the Indeed/Glassdoor country for a search location.

    'Remote' and unrecognised places fall back to ``default_country`` (from the user's profile),
    and only to USA when nothing else is known.
    """
    return _explicit_country(location) or default_country or "USA"


def _google_recency_phrase(hours_old: int) -> str:
    if hours_old <= 24:
        return "since yesterday"
    if hours_old <= 72:
        return "in the last 3 days"
    if hours_old <= 168:
        return "in the last week"
    return "in the last month"


def _scrape_single_site_sync(
    site: str,
    search_term: str,
    location: str,
    hours_old: int,
    results_wanted: int,
    job_type: str | None = None,
    default_country: str | None = None,
) -> list[dict[str, Any]]:
    from jobspy import scrape_jobs  # imported lazily so module loads even if jobspy is absent

    kwargs: dict[str, Any] = {
        "site_name": [site],
        "search_term": search_term,
        "location": location,
        "results_wanted": results_wanted,
        "hours_old": hours_old,
        "country_indeed": _country_for_location(location, default_country),
        "verbose": 0,
    }
    if job_type == "internship":
        kwargs["job_type"] = "internship"
    if site == "google":
        recency = _google_recency_phrase(hours_old)
        kind_word = "internship" if job_type == "internship" else "jobs"
        kwargs["google_search_term"] = f"{search_term} {kind_word} in {location} {recency}".strip()
    if site == "linkedin":
        # Kept off on purpose: descriptions are filled later by enrich_linkedin_jobs() (bounded, see below)
        kwargs["linkedin_fetch_description"] = False

    df = scrape_jobs(**kwargs)
    if df is None or len(df) == 0:
        return []

    records = df.to_dict(orient="records")
    out: list[dict[str, Any]] = []
    for row in records:
        apply_url = _safe_str(row.get("job_url_direct")) or _safe_str(row.get("job_url"))
        if not apply_url:
            continue
        raw = {
            "title": _safe_str(row.get("title")),
            "company": _safe_str(row.get("company")),
            "location": _safe_str(row.get("location")) or location,
            "is_remote": _safe_bool(row.get("is_remote")),
            "min_amount": None if _is_nan(row.get("min_amount")) else row.get("min_amount"),
            "max_amount": None if _is_nan(row.get("max_amount")) else row.get("max_amount"),
            "currency": _safe_str(row.get("currency")),
            "interval": _safe_str(row.get("interval")),
            "job_type": _safe_str(row.get("job_type")) or ("internship" if job_type == "internship" else ""),
            "source": _safe_str(row.get("site")) or site,
            "source_layer": "jobspy",
            "apply_url": apply_url,
            "description_raw": _safe_str(row.get("description")),
            "posted_at": None if _is_nan(row.get("date_posted")) else row.get("date_posted"),
        }
        job = normalize_job(raw)
        if job["apply_url"]:
            out.append(job)
    return out


_LINKEDIN_JOB_ID_RE = re.compile(
    r"(?:linkedin\.com/jobs/(?:view/[^/?#]*-|view/)|currentJobId=)(\d{6,15})",
    re.IGNORECASE,
)


async def fetch_linkedin_applicants(
    apply_url: str,
    client: httpx.AsyncClient | None = None,
) -> tuple[int | None, str]:
    """Fetch public LinkedIn guest posting snippet and parse disclosed applicant count."""
    m = _LINKEDIN_JOB_ID_RE.search(apply_url or "")
    if not m:
        return None, ""
    job_id = m.group(1)
    guest_url = f"https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/{job_id}"
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
        )
    }

    async def _do(c: httpx.AsyncClient) -> tuple[int | None, str]:
        resp = await c.get(guest_url, headers=headers)
        if resp.status_code != 200:
            return None, ""
        return extract_applicants_from_text(resp.text)

    try:
        if client is not None:
            return await _do(client)
        async with httpx.AsyncClient(timeout=6.0, follow_redirects=True) as owned:
            return await _do(owned)
    except Exception:
        return None, ""


async def enrich_linkedin_applicants(
    jobs: list[dict[str, Any]],
    max_fetches: int = 25,
) -> None:
    """Enrich up to `max_fetches` LinkedIn postings in-place with disclosed applicant counts."""
    targets = [
        j
        for j in jobs
        if not j.get("applicants_display")
        and _LINKEDIN_JOB_ID_RE.search(str(j.get("apply_url") or ""))
    ][:max_fetches]
    if not targets:
        return

    sem = asyncio.Semaphore(4)
    async with httpx.AsyncClient(timeout=6.0, follow_redirects=True) as client:

        async def _enrich_one(job: dict[str, Any]) -> None:
            async with sem:
                cnt, disp = await fetch_linkedin_applicants(str(job.get("apply_url") or ""), client=client)
                if disp:
                    job["applicants_count"] = cnt
                    job["applicants_display"] = disp

        await asyncio.gather(*[_enrich_one(j) for j in targets], return_exceptions=True)


# ---------------------------------------------------------------------------
# v6 India: LinkedIn descriptions (bug fix: LinkedIn jobs used to arrive with no description)
#
# Why not `linkedin_fetch_description=True` in JobSpy? JobSpy then fetches every result one by one
# with built-in sleeps inside the scrape (minutes per query) and gets rate-limited quickly. Instead we
# reuse the single guest-API request we already make for applicant counts: the same HTML carries the
# full description. It runs after scraping, only for LinkedIn jobs we don't already have in the DB,
# capped (default 40) and under a hard time budget (default 25s), and stops at the first HTTP 429.
# ---------------------------------------------------------------------------

LINKEDIN_DESCRIPTION_MAX_FETCHES = 40
LINKEDIN_DESCRIPTION_TIME_BUDGET_SEC = 25.0
_LI_DESC_START_RE = re.compile(r"<div[^>]*class=\"[^\"]*show-more-less-html__markup[^\"]*\"[^>]*>", re.IGNORECASE)
_LI_DESC_END_RE = re.compile(r"</div>\s*(?:<button|</section>)", re.IGNORECASE)


def parse_linkedin_description(html_text: str) -> str:
    """Extract the job description HTML from a LinkedIn guest jobPosting page ('' if absent)."""
    if not html_text:
        return ""
    m = _LI_DESC_START_RE.search(html_text)
    if not m:
        return ""
    rest = html_text[m.end():]
    end = _LI_DESC_END_RE.search(rest)
    body = rest[: end.start()] if end else rest[:30000]
    return body.strip()


def _apply_description(job: dict[str, Any], desc_html: str) -> None:
    """Attach a fetched description and re-derive the fields that depend on it."""
    from .normalizer import (
        extract_experience,
        extract_salary,
        infer_opportunity_type,
        infer_seniority,
        infer_work_mode,
        strip_html,
    )

    clean = strip_html(desc_html)
    if not clean:
        return
    job["description_raw"] = desc_html[:40000]
    job["description_clean"] = clean[:20000]
    if job.get("experience_min") is None and job.get("experience_max") is None:
        lo, hi = extract_experience(clean, str(job.get("title") or ""))
        job["experience_min"], job["experience_max"] = lo, hi
        if (job.get("seniority") or "Unknown") == "Unknown":
            job["seniority"] = infer_seniority(str(job.get("title") or ""), lo)
    if (job.get("work_mode") or "Unknown") == "Unknown":
        job["work_mode"] = infer_work_mode(str(job.get("title") or ""), str(job.get("location") or ""), clean)
    if not job.get("salary_display"):
        job["salary_display"] = extract_salary(description=clean)
    if (job.get("opportunity_type") or "job") == "job":
        job["opportunity_type"] = infer_opportunity_type(str(job.get("title") or ""), "", clean)


async def enrich_linkedin_jobs(
    jobs: list[dict[str, Any]],
    *,
    skip_hashes: set[str] | None = None,
    max_fetches: int = LINKEDIN_DESCRIPTION_MAX_FETCHES,
    time_budget_sec: float = LINKEDIN_DESCRIPTION_TIME_BUDGET_SEC,
    client: httpx.AsyncClient | None = None,
) -> dict[str, int]:
    """Fill LinkedIn descriptions + applicant counts in-place with one guest request per job.

    Returns {"descriptions": n, "applicants": n, "attempted": n}.
    """
    skip = skip_hashes or set()
    targets = [
        j
        for j in jobs
        if _LINKEDIN_JOB_ID_RE.search(str(j.get("apply_url") or ""))
        and j.get("dedupe_hash") not in skip
        and (not str(j.get("description_clean") or "").strip() or not j.get("applicants_display"))
    ]
    # Jobs missing a description first
    targets.sort(key=lambda j: 0 if not str(j.get("description_clean") or "").strip() else 1)
    targets = targets[: max(0, int(max_fetches))]
    stats = {"descriptions": 0, "applicants": 0, "attempted": 0}
    if not targets:
        return stats

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
        )
    }
    sem = asyncio.Semaphore(4)
    rate_limited = asyncio.Event()

    async def _one(c: httpx.AsyncClient, job: dict[str, Any]) -> None:
        if rate_limited.is_set():
            return
        m = _LINKEDIN_JOB_ID_RE.search(str(job.get("apply_url") or ""))
        if not m:
            return
        async with sem:
            if rate_limited.is_set():
                return
            stats["attempted"] += 1
            try:
                resp = await c.get(
                    f"https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/{m.group(1)}", headers=headers
                )
            except Exception:
                return
            if resp.status_code == 429:
                rate_limited.set()
                return
            if resp.status_code != 200:
                return
            text = resp.text
            if not str(job.get("description_clean") or "").strip():
                desc = parse_linkedin_description(text)
                if desc:
                    _apply_description(job, desc)
                    stats["descriptions"] += 1
            if not job.get("applicants_display"):
                cnt, disp = extract_applicants_from_text(text)
                if disp:
                    job["applicants_count"] = cnt
                    job["applicants_display"] = disp
                    stats["applicants"] += 1

    async def _run(c: httpx.AsyncClient) -> None:
        tasks = [asyncio.create_task(_one(c, j)) for j in targets]
        done, pending = await asyncio.wait(tasks, timeout=max(1.0, float(time_budget_sec)))
        for t in pending:
            t.cancel()
        if pending:
            await asyncio.gather(*pending, return_exceptions=True)

    if client is not None:
        await _run(client)
    else:
        async with httpx.AsyncClient(timeout=6.0, follow_redirects=True) as owned:
            await _run(owned)
    return stats


async def scrape_jobspy_jobs(
    search_queries: list[str],
    locations: list[str],
    hours_old: int = 24,
    max_jobs_per_source: int = 30,
    sites: list[str] | None = None,
    opportunity_types: list[str] | None = None,
    default_country: str | None = None,
) -> tuple[list[dict[str, Any]], dict[str, int], list[str]]:
    """
    Scrape Layer 1 job boards via python-jobspy for full-time jobs and/or internships.

    Partial failures per site/query are caught and returned as warnings without crashing.
    """
    warnings: list[str] = []
    source_counts: dict[str, int] = {}
    all_jobs: list[dict[str, Any]] = []

    try:
        import jobspy  # noqa: F401
    except Exception as exc:
        warnings.append(f"JobSpy unavailable: {exc}")
        return all_jobs, source_counts, warnings

    target_sites = sites or list(DEFAULT_JOBSPY_SITES)
    # v6.0.1: up to 5 titles (own roles + related titles such as "Roto/Paint Artist" for "Paint Artist")
    queries = [q.strip() for q in search_queries if q and q.strip()][:5] or ["Software Engineer"]
    locs = [_normalize_search_location(loc) for loc in locations if loc and loc.strip()][:3] or ["Remote"]
    # v6 India: 'Remote'/unknown locations use the user's country (from profile or the other search locations)
    default_country = default_country or default_country_for_locations(list(locations or [])) or "India"
    enabled_types = [t for t in (opportunity_types or ["job", "internship"]) if t in ("job", "internship")]
    if not enabled_types:
        enabled_types = ["job", "internship"]

    # Build (query, job_type) pairs
    sweep_specs: list[tuple[str, str | None]] = []
    if "job" in enabled_types:
        for q in queries:
            sweep_specs.append((q, None))
    if "internship" in enabled_types:
        for q in queries[:2]:
            sweep_specs.append((q, "internship"))

    per_query_limit = max(5, max_jobs_per_source // max(1, len(sweep_specs)))
    semaphore = asyncio.Semaphore(3)

    loop = asyncio.get_running_loop()

    async def _run_site(site: str) -> tuple[str, list[dict[str, Any]], list[str]]:
        site_jobs: list[dict[str, Any]] = []
        site_warnings: list[str] = []
        seen_hashes: set[str] = set()

        for query, jt in sweep_specs:
            if len(site_jobs) >= max_jobs_per_source:
                break
            for loc in locs:
                if len(site_jobs) >= max_jobs_per_source:
                    break
                # Naukri only makes sense for India/Remote queries
                if site == "naukri" and _country_for_location(loc, default_country) != "India":
                    continue
                async with semaphore:
                    try:
                        batch = await asyncio.wait_for(
                            loop.run_in_executor(
                                _JOBSPY_EXECUTOR,
                                _scrape_single_site_sync,
                                site,
                                query,
                                loc,
                                hours_old,
                                min(per_query_limit, max_jobs_per_source - len(site_jobs)),
                                jt,
                                default_country,
                            ),
                            timeout=45.0,
                        )
                        for job in batch:
                            if job["dedupe_hash"] not in seen_hashes:
                                seen_hashes.add(job["dedupe_hash"])
                                site_jobs.append(job)
                                if len(site_jobs) >= max_jobs_per_source:
                                    break
                    except asyncio.TimeoutError:
                        site_warnings.append(f"JobSpy [{site}] timed out for '{query}' in '{loc}'")
                    except Exception as exc:
                        site_warnings.append(f"JobSpy [{site}] failed for '{query}' in '{loc}': {exc}")
        return site, site_jobs, site_warnings

    results = await asyncio.gather(*[_run_site(site) for site in target_sites])
    for site, site_jobs, site_warnings in results:
        source_counts[site] = len(site_jobs)
        all_jobs.extend(site_jobs)
        warnings.extend(site_warnings)

    return all_jobs, source_counts, warnings
