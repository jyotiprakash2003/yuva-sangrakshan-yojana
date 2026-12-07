"""Layer 1 Scraper: Async/threaded wrapper around python-jobspy."""

from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor
import math
from typing import Any

from .normalizer import normalize_job

DEFAULT_JOBSPY_SITES = ["linkedin", "indeed", "glassdoor", "google", "naukri"]
_JOBSPY_EXECUTOR = ThreadPoolExecutor(max_workers=4, thread_name_prefix="jobspy")

_INDIA_LOCATION_MARKERS = (
    "india",
    "bengaluru",
    "bangalore",
    "hyderabad",
    "mumbai",
    "delhi",
    "ncr",
    "noida",
    "gurgaon",
    "gurugram",
    "pune",
    "chennai",
    "kolkata",
)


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


def _country_for_location(location: str) -> str:
    low = location.lower()
    if any(marker in low for marker in _INDIA_LOCATION_MARKERS):
        return "India"
    if "uk" in low or "london" in low or "united kingdom" in low:
        return "UK"
    if "canada" in low or "toronto" in low or "vancouver" in low:
        return "Canada"
    if "germany" in low or "berlin" in low:
        return "Germany"
    return "USA"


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
) -> list[dict[str, Any]]:
    from jobspy import scrape_jobs  # imported lazily so module loads even if jobspy is absent

    kwargs: dict[str, Any] = {
        "site_name": [site],
        "search_term": search_term,
        "location": location,
        "results_wanted": results_wanted,
        "hours_old": hours_old,
        "country_indeed": _country_for_location(location),
        "verbose": 0,
    }
    if site == "google":
        recency = _google_recency_phrase(hours_old)
        kwargs["google_search_term"] = f"{search_term} jobs in {location} {recency}".strip()
    if site == "linkedin":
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


async def scrape_jobspy_jobs(
    search_queries: list[str],
    locations: list[str],
    hours_old: int = 24,
    max_jobs_per_source: int = 30,
    sites: list[str] | None = None,
) -> tuple[list[dict[str, Any]], dict[str, int], list[str]]:
    """
    Scrape Layer 1 job boards via python-jobspy.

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
    queries = [q.strip() for q in search_queries if q and q.strip()][:3] or ["Software Engineer"]
    locs = [loc.strip() for loc in locations if loc and loc.strip()][:2] or ["Remote"]

    per_query_limit = max(5, max_jobs_per_source // max(1, len(queries)))
    semaphore = asyncio.Semaphore(3)

    loop = asyncio.get_running_loop()

    async def _run_site(site: str) -> tuple[str, list[dict[str, Any]], list[str]]:
        site_jobs: list[dict[str, Any]] = []
        site_warnings: list[str] = []
        seen_hashes: set[str] = set()

        for query in queries:
            if len(site_jobs) >= max_jobs_per_source:
                break
            for loc in locs:
                if len(site_jobs) >= max_jobs_per_source:
                    break
                # Naukri only makes sense for India/Remote queries
                if site == "naukri" and _country_for_location(loc) != "India" and "remote" not in loc.lower():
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
