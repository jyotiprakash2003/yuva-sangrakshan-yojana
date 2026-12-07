"""Layer 2 Scraper: Async httpx ATS fetchers for Greenhouse, Lever, and Ashby."""

from __future__ import annotations

import asyncio
import re
from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import parse_qs, quote, urlparse

import httpx

from .normalizer import normalize_job, parse_utc_datetime

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)
HTTP_TIMEOUT_SEC = 20.0
SUPPORTED_ATS_TYPES = {"greenhouse", "lever", "ashby"}
_VALID_SLUG_RE = re.compile(r"^[A-Za-z0-9._-]+$")
_MIN_UTC = datetime(1970, 1, 1, tzinfo=timezone.utc)


def _extract_slug(board_slug_or_url: str) -> str:
    raw = board_slug_or_url.strip().rstrip("/")
    if not raw:
        raise ValueError("ATS board slug is empty")

    slug = raw
    if "://" in raw:
        parsed = urlparse(raw)
        parts = [p for p in parsed.path.split("/") if p]
        query_for = parse_qs(parsed.query).get("for")
        if parts and parts[0].lower() == "embed" and query_for and query_for[0].strip():
            slug = query_for[0].strip()
        elif parts and parts[0] in ("v1", "v0", "posting-api") and len(parts) >= 3:
            slug = parts[2]
        elif parts:
            slug = parts[0]
        else:
            raise ValueError(f"Could not extract ATS board slug from URL: {raw!r}")

    if not _VALID_SLUG_RE.fullmatch(slug):
        raise ValueError(f"Invalid ATS board slug: {slug!r}")
    return slug


def _select_recent_jobs(
    jobs: list[dict[str, Any]],
    max_jobs: int,
    hours_old: int,
) -> list[dict[str, Any]]:
    """Sort normalized jobs newest-first (undated last) and filter by hours_old with fallback."""
    if not jobs:
        return []

    def _sort_key(job: dict[str, Any]) -> tuple[int, datetime]:
        dt = parse_utc_datetime(job.get("posted_at"))
        return (1, dt) if dt is not None else (0, _MIN_UTC)

    sorted_jobs = sorted(jobs, key=_sort_key, reverse=True)
    if hours_old and hours_old > 0:
        cutoff = datetime.now(timezone.utc) - timedelta(hours=int(hours_old))
        fresh = [
            j
            for j in sorted_jobs
            if (dt := parse_utc_datetime(j.get("posted_at"))) is not None and dt >= cutoff
        ]
        if fresh:
            return fresh[:max_jobs]
    return sorted_jobs[:max_jobs]


async def _fetch_greenhouse(
    client: httpx.AsyncClient,
    company_name: str,
    slug_or_url: str,
    max_jobs: int,
    hours_old: int = 24,
) -> list[dict[str, Any]]:
    slug = _extract_slug(slug_or_url)
    url = f"https://boards-api.greenhouse.io/v1/boards/{quote(slug, safe='')}/jobs?content=true"
    resp = await client.get(url)
    resp.raise_for_status()
    payload = resp.json()
    raw_jobs = payload.get("jobs", []) if isinstance(payload, dict) else []

    normalized: list[dict[str, Any]] = []
    for item in raw_jobs:
        if not isinstance(item, dict):
            continue
        apply_url = str(item.get("absolute_url") or "").strip()
        if not apply_url:
            continue
        loc_obj = item.get("location") or {}
        location = loc_obj.get("name", "") if isinstance(loc_obj, dict) else str(loc_obj)
        job = normalize_job(
            {
                "title": item.get("title", ""),
                "company": company_name or slug.title(),
                "location": location,
                "source": "greenhouse",
                "source_layer": "ats",
                "apply_url": apply_url,
                "description_raw": item.get("content", ""),
                "posted_at": item.get("first_published") or item.get("updated_at"),
            }
        )
        if job["apply_url"]:
            normalized.append(job)

    return _select_recent_jobs(normalized, max_jobs=max_jobs, hours_old=hours_old)


async def _fetch_lever(
    client: httpx.AsyncClient,
    company_name: str,
    slug_or_url: str,
    max_jobs: int,
    hours_old: int = 24,
) -> list[dict[str, Any]]:
    slug = _extract_slug(slug_or_url)
    url = f"https://api.lever.co/v0/postings/{quote(slug, safe='')}?mode=json"
    resp = await client.get(url)
    resp.raise_for_status()
    raw_jobs = resp.json()
    if not isinstance(raw_jobs, list):
        return []

    normalized: list[dict[str, Any]] = []
    for item in raw_jobs:
        if not isinstance(item, dict):
            continue
        apply_url = str(item.get("hostedUrl") or item.get("applyUrl") or "").strip()
        if not apply_url:
            continue
        categories = item.get("categories") or {}
        location = categories.get("location", "") if isinstance(categories, dict) else ""
        lists_text = []
        for section in item.get("lists") or []:
            if isinstance(section, dict):
                heading = section.get("text", "")
                content = section.get("content", "")
                lists_text.append(f"{heading}\n{content}")
        desc_raw = "\n".join(
            part
            for part in [
                str(item.get("description") or ""),
                "\n".join(lists_text),
                str(item.get("additional") or ""),
            ]
            if part
        )
        desc_plain = str(item.get("descriptionPlain") or "").strip()
        job = normalize_job(
            {
                "title": item.get("text", ""),
                "company": company_name or slug.title(),
                "location": location,
                "workplace_type": str(item.get("workplaceType") or ""),
                "source": "lever",
                "source_layer": "ats",
                "apply_url": apply_url,
                "description_raw": desc_raw or desc_plain,
                "description_clean": desc_plain if not lists_text else "",
                "posted_at": item.get("createdAt"),
            }
        )
        if job["apply_url"]:
            normalized.append(job)

    return _select_recent_jobs(normalized, max_jobs=max_jobs, hours_old=hours_old)


async def _fetch_ashby(
    client: httpx.AsyncClient,
    company_name: str,
    slug_or_url: str,
    max_jobs: int,
    hours_old: int = 24,
) -> list[dict[str, Any]]:
    slug = _extract_slug(slug_or_url)
    url = f"https://api.ashbyhq.com/posting-api/job-board/{quote(slug, safe='')}"
    resp = await client.get(url)
    resp.raise_for_status()
    payload = resp.json()
    raw_jobs = payload.get("jobs", []) if isinstance(payload, dict) else []

    normalized: list[dict[str, Any]] = []
    for item in raw_jobs:
        if not isinstance(item, dict):
            continue
        apply_url = str(item.get("jobUrl") or item.get("applyUrl") or "").strip()
        if not apply_url:
            continue
        comp = item.get("compensation") or {}
        salary_hint = ""
        if isinstance(comp, dict):
            salary_hint = str(
                comp.get("compensationTierSummary")
                or comp.get("scrapeableCompensationSalarySummary")
                or ""
            )
        job = normalize_job(
            {
                "title": item.get("title", ""),
                "company": company_name or slug.title(),
                "location": item.get("location", ""),
                "is_remote": item.get("isRemote"),
                "workplace_type": str(item.get("workplaceType") or ""),
                "salary_display": salary_hint,
                "source": "ashby",
                "source_layer": "ats",
                "apply_url": apply_url,
                "description_raw": str(item.get("descriptionHtml") or item.get("descriptionPlain") or ""),
                "description_clean": str(item.get("descriptionPlain") or ""),
                "posted_at": item.get("publishedAt"),
            }
        )
        if job["apply_url"]:
            normalized.append(job)

    return _select_recent_jobs(normalized, max_jobs=max_jobs, hours_old=hours_old)


async def scrape_ats_sources(
    sources: list[dict[str, Any]],
    max_jobs_per_source: int = 30,
    hours_old: int = 24,
    profile: dict[str, Any] | None = None,
    filter_stats: dict[str, int] | None = None,
) -> tuple[list[dict[str, Any]], dict[str, int], list[str], dict[int, str]]:
    """
    Fetch jobs from enabled Greenhouse, Lever, and Ashby watchlist sources.

    v6 India: when ``profile`` is given, company boards (which list every opening worldwide) are
    filtered to roles/locations that fit the profile; drop counts go into ``filter_stats``.

    Returns (normalized_jobs, source_counts, warnings, errors_by_source_id).
    """
    ats_sources = [
        s
        for s in sources
        if s.get("enabled", 1) and str(s.get("ats_type", "")).lower() in SUPPORTED_ATS_TYPES
    ]
    if not ats_sources:
        return [], {}, [], {}

    all_jobs: list[dict[str, Any]] = []
    source_counts: dict[str, int] = {}
    warnings: list[str] = []
    errors_by_id: dict[int, str] = {}
    semaphore = asyncio.Semaphore(6)

    async with httpx.AsyncClient(
        timeout=httpx.Timeout(HTTP_TIMEOUT_SEC),
        follow_redirects=True,
        headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
    ) as client:

        async def _fetch_one(src: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]], str]:
            ats_type = str(src.get("ats_type", "")).lower()
            company = str(src.get("company_name", "")).strip()
            slug = str(src.get("board_slug_or_url", "")).strip()
            # v6 India: with a profile filter, fetch the whole board first and cap after filtering
            limit = 100_000 if profile else max_jobs_per_source
            async with semaphore:
                try:
                    if ats_type == "greenhouse":
                        jobs = await _fetch_greenhouse(client, company, slug, limit, hours_old)
                    elif ats_type == "lever":
                        jobs = await _fetch_lever(client, company, slug, limit, hours_old)
                    elif ats_type == "ashby":
                        jobs = await _fetch_ashby(client, company, slug, limit, hours_old)
                    else:
                        return src, [], f"Unsupported ATS type: {ats_type}"
                    if profile:
                        # v6 India: role/location filter (filter the full board, then cap per source)
                        from .india_prefilter import filter_ats_jobs

                        jobs, dropped = filter_ats_jobs(jobs, profile)
                        jobs = _select_recent_jobs(jobs, max_jobs=max_jobs_per_source, hours_old=hours_old)
                        if filter_stats is not None:
                            for k, v in dropped.items():
                                filter_stats[k] = filter_stats.get(k, 0) + v
                    return src, jobs, ""
                except Exception as exc:
                    return src, [], f"ATS [{ats_type}:{company or slug}] failed: {exc}"

        results = await asyncio.gather(*[_fetch_one(src) for src in ats_sources])

    for src, jobs, err in results:
        ats_type = str(src.get("ats_type", "")).lower()
        src_id = src.get("id")
        if err:
            warnings.append(err)
            if src_id is not None:
                errors_by_id[int(src_id)] = err
        else:
            if src_id is not None:
                errors_by_id[int(src_id)] = ""
            all_jobs.extend(jobs)
            source_counts[ats_type] = source_counts.get(ats_type, 0) + len(jobs)

    return all_jobs, source_counts, warnings, errors_by_id
