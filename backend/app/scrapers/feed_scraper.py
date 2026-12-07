"""Layer 3 Scraper: RSS feeds (feedparser) + Remotive & Arbeitnow public JSON APIs."""

from __future__ import annotations

import asyncio
import ipaddress
import socket
from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

import httpx

from .normalizer import clean_inline, normalize_job, parse_utc_datetime

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)
HTTP_TIMEOUT_SEC = 20.0
SUPPORTED_FEED_TYPES = {"rss", "remotive", "arbeitnow"}

DEFAULT_REMOTIVE_URL = "https://remotive.com/api/remote-jobs"
DEFAULT_ARBEITNOW_URL = "https://www.arbeitnow.com/api/job-board-api"
_MIN_UTC = datetime(1970, 1, 1, tzinfo=timezone.utc)


def _is_disallowed_ip(ip_str: str) -> bool:
    try:
        ip = ipaddress.ip_address(ip_str)
    except ValueError:
        return True
    return (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    )


async def _validate_public_http_url(url: str) -> str:
    """Validate that a feed URL uses http/https and resolves only to public IP addresses."""
    raw = (url or "").strip()
    parsed = urlparse(raw)
    if parsed.scheme.lower() not in ("http", "https") or not parsed.hostname:
        raise ValueError(f"Feed URL must use http:// or https://: {raw!r}")

    hostname = parsed.hostname.lower().strip(".")
    if hostname in ("localhost", "ip6-localhost", "ip6-loopback") or hostname.endswith((".local", ".internal")):
        raise ValueError(f"Blocked local/internal feed host: {hostname!r}")

    try:
        infos = await asyncio.to_thread(socket.getaddrinfo, hostname, None)
    except OSError as exc:
        raise ValueError(f"Could not resolve feed host {hostname!r}: {exc}") from exc

    if not infos:
        raise ValueError(f"Feed host {hostname!r} resolved to no addresses")

    for info in infos:
        sockaddr = info[4]
        ip_str = sockaddr[0] if sockaddr else ""
        if _is_disallowed_ip(ip_str):
            raise ValueError(f"Blocked private/loopback/link-local feed address: {hostname!r} ({ip_str})")

    return raw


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


def _with_query_param(url: str, key: str, value: str) -> str:
    parsed = urlparse(url)
    params = [(k, v) for k, v in parse_qsl(parsed.query, keep_blank_values=True) if k.lower() != key.lower()]
    params.append((key, value))
    return urlunparse(
        (parsed.scheme, parsed.netloc, parsed.path, parsed.params, urlencode(params), parsed.fragment)
    )


def _split_rss_title_company(raw_title: str, fallback_company: str) -> tuple[str, str]:
    """We Work Remotely & similar feeds often format titles as 'Company: Job Title'."""
    cleaned = clean_inline(raw_title)
    if ": " in cleaned:
        left, right = cleaned.split(": ", 1)
        if 1 <= len(left) <= 60 and len(right) >= 3:
            return right.strip(), left.strip()
    return cleaned, fallback_company or "RSS Source"


async def _safe_get(client: httpx.AsyncClient, url: str) -> httpx.Response:
    safe_url = await _validate_public_http_url(url)
    resp = await client.get(safe_url)
    # Also validate final redirect target against SSRF
    final_url = str(resp.url)
    if final_url != safe_url:
        await _validate_public_http_url(final_url)
    resp.raise_for_status()
    return resp


async def _fetch_rss(
    client: httpx.AsyncClient,
    source_name: str,
    url: str,
    max_jobs: int,
    hours_old: int = 24,
) -> list[dict[str, Any]]:
    import feedparser

    resp = await _safe_get(client, url)
    parsed = feedparser.parse(resp.text)
    entries = getattr(parsed, "entries", []) or []

    normalized: list[dict[str, Any]] = []
    for entry in entries:
        apply_url = str(entry.get("link") or "").strip()
        if not apply_url:
            continue
        raw_title = str(entry.get("title") or "")
        author = str(entry.get("author") or "").strip()
        title, company = _split_rss_title_company(raw_title, author or source_name)
        desc_raw = ""
        if entry.get("content") and isinstance(entry["content"], list):
            desc_raw = str(entry["content"][0].get("value") or "")
        if not desc_raw:
            desc_raw = str(entry.get("summary") or entry.get("description") or "")

        location = str(entry.get("region") or entry.get("location") or "")
        is_remote = "remote" in url.lower() or "remote" in source_name.lower()

        job = normalize_job(
            {
                "title": title,
                "company": company,
                "location": location or ("Remote" if is_remote else ""),
                "is_remote": True if is_remote else None,
                "source": "rss",
                "source_layer": "feed",
                "apply_url": apply_url,
                "description_raw": desc_raw,
                "posted_at": entry.get("published") or entry.get("updated"),
            }
        )
        if job["apply_url"]:
            normalized.append(job)

    return _select_recent_jobs(normalized, max_jobs=max_jobs, hours_old=hours_old)


async def _fetch_remotive(
    client: httpx.AsyncClient,
    url: str,
    max_jobs: int,
    hours_old: int = 24,
) -> list[dict[str, Any]]:
    base_url = url.strip() if url and url.strip().startswith(("http://", "https://")) else DEFAULT_REMOTIVE_URL
    fetch_limit = max(max_jobs, 50)
    target_url = _with_query_param(base_url, "limit", str(fetch_limit))
    resp = await _safe_get(client, target_url)
    payload = resp.json()
    raw_jobs = payload.get("jobs", []) if isinstance(payload, dict) else []

    normalized: list[dict[str, Any]] = []
    for item in raw_jobs:
        if not isinstance(item, dict):
            continue
        apply_url = str(item.get("url") or "").strip()
        if not apply_url:
            continue
        job = normalize_job(
            {
                "title": item.get("title", ""),
                "company": item.get("company_name", ""),
                "location": item.get("candidate_required_location") or "Worldwide / Remote",
                "work_mode": "Remote",
                "salary_display": str(item.get("salary") or ""),
                "source": "remotive",
                "source_layer": "feed",
                "apply_url": apply_url,
                "description_raw": str(item.get("description") or ""),
                "posted_at": item.get("publication_date"),
            }
        )
        if job["apply_url"]:
            normalized.append(job)

    return _select_recent_jobs(normalized, max_jobs=max_jobs, hours_old=hours_old)


async def _fetch_arbeitnow(
    client: httpx.AsyncClient,
    url: str,
    max_jobs: int,
    hours_old: int = 24,
) -> list[dict[str, Any]]:
    target_url = url.strip() if url and url.strip().startswith(("http://", "https://")) else DEFAULT_ARBEITNOW_URL
    resp = await _safe_get(client, target_url)
    payload = resp.json()
    raw_jobs = payload.get("data", []) if isinstance(payload, dict) else []

    normalized: list[dict[str, Any]] = []
    for item in raw_jobs:
        if not isinstance(item, dict):
            continue
        apply_url = str(item.get("url") or "").strip()
        if not apply_url:
            continue
        job = normalize_job(
            {
                "title": item.get("title", ""),
                "company": item.get("company_name", ""),
                "location": item.get("location", ""),
                "is_remote": bool(item.get("remote")),
                "source": "arbeitnow",
                "source_layer": "feed",
                "apply_url": apply_url,
                "description_raw": str(item.get("description") or ""),
                "posted_at": item.get("created_at"),
            }
        )
        if job["apply_url"]:
            normalized.append(job)

    return _select_recent_jobs(normalized, max_jobs=max_jobs, hours_old=hours_old)


async def scrape_feed_sources(
    sources: list[dict[str, Any]],
    max_jobs_per_source: int = 30,
    hours_old: int = 24,
) -> tuple[list[dict[str, Any]], dict[str, int], list[str], dict[int, str]]:
    """
    Fetch jobs from enabled RSS, Remotive, and Arbeitnow watchlist sources.

    Returns (normalized_jobs, source_counts, warnings, errors_by_source_id).
    """
    feed_sources = [
        s
        for s in sources
        if s.get("enabled", 1) and str(s.get("ats_type", "")).lower() in SUPPORTED_FEED_TYPES
    ]
    if not feed_sources:
        return [], {}, [], {}

    all_jobs: list[dict[str, Any]] = []
    source_counts: dict[str, int] = {}
    warnings: list[str] = []
    errors_by_id: dict[int, str] = {}
    semaphore = asyncio.Semaphore(5)

    async with httpx.AsyncClient(
        timeout=httpx.Timeout(HTTP_TIMEOUT_SEC),
        follow_redirects=True,
        headers={"User-Agent": USER_AGENT},
    ) as client:

        async def _fetch_one(src: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]], str]:
            feed_type = str(src.get("ats_type", "")).lower()
            name = str(src.get("company_name", "")).strip()
            url = str(src.get("board_slug_or_url", "")).strip()
            async with semaphore:
                try:
                    if feed_type == "rss":
                        jobs = await _fetch_rss(client, name, url, max_jobs_per_source, hours_old)
                    elif feed_type == "remotive":
                        jobs = await _fetch_remotive(client, url, max_jobs_per_source, hours_old)
                    elif feed_type == "arbeitnow":
                        jobs = await _fetch_arbeitnow(client, url, max_jobs_per_source, hours_old)
                    else:
                        return src, [], f"Unsupported feed type: {feed_type}"
                    return src, jobs, ""
                except Exception as exc:
                    return src, [], f"Feed [{feed_type}:{name or url}] failed: {exc}"

        results = await asyncio.gather(*[_fetch_one(src) for src in feed_sources])

    for src, jobs, err in results:
        feed_type = str(src.get("ats_type", "")).lower()
        src_id = src.get("id")
        if err:
            warnings.append(err)
            if src_id is not None:
                errors_by_id[int(src_id)] = err
        else:
            if src_id is not None:
                errors_by_id[int(src_id)] = ""
            all_jobs.extend(jobs)
            source_counts[feed_type] = source_counts.get(feed_type, 0) + len(jobs)

    return all_jobs, source_counts, warnings, errors_by_id
