"""Paste any job: turn a URL or pasted text (WhatsApp forward, email, PDF copy) into a job row."""

from __future__ import annotations

import html as html_lib
import ipaddress
import json
import re
import socket
import urllib.parse
import uuid
from typing import Any

import httpx

FETCH_TIMEOUT_SEC = 12.0
MAX_PAGE_BYTES = 3_000_000
_URL_RE = re.compile(r"https?://[^\s<>\"')\]]+", re.IGNORECASE)
_WA_PREFIX_RE = re.compile(
    r"^\s*\[?\d{1,2}[/.\-]\d{1,2}[/.\-]\d{2,4},?\s+\d{1,2}:\d{2}(?::\d{2})?\s*(?:[ap]\.?m\.?)?\]?\s*(?:-\s*)?(?:[^:\n]{1,40}:\s)?",
    re.IGNORECASE,
)
_LABELS = {
    "title": r"(?:job\s*title|position|role|designation|post|profile|opening|vacancy|hiring\s*for|job\s*role)",
    "company": r"(?:company(?:\s*name)?|organi[sz]ation|employer|client|firm)",
    "location": r"(?:job\s*location|location|work\s*location|place\s*of\s*posting|city|based\s*(?:in|at))",
}


class PasteError(Exception):
    """Raised with a user-facing message; routes map it to HTTP 422."""


class PasteFetchError(PasteError):
    pass


# ---------------------------------------------------------------------------
# URL fetching
# ---------------------------------------------------------------------------


def validate_public_url(url: str) -> str:
    cleaned = (url or "").strip()
    parsed = urllib.parse.urlparse(cleaned)
    if parsed.scheme.lower() not in ("http", "https") or not parsed.hostname:
        raise PasteError("That doesn't look like a web link. Paste a full http(s):// job link, or paste the job text instead.")
    host = parsed.hostname.lower().strip(".")
    if host in ("localhost", "localhost.localdomain") or host.endswith(".local"):
        raise PasteError("Local addresses can't be fetched. Paste the job text instead.")
    try:
        ip = ipaddress.ip_address(host)
        addrs = [ip]
    except ValueError:
        try:
            addrs = [ipaddress.ip_address(i[4][0]) for i in socket.getaddrinfo(host, parsed.port or 443)]
        except OSError:
            addrs = []
    for ip in addrs:
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_unspecified or ip.is_multicast:
            raise PasteError("That link points to a private network address. Paste the job text instead.")
    return cleaned


async def fetch_url(url: str) -> tuple[str, str]:
    """Return (final_url, html). Raises PasteFetchError with a friendly message."""
    safe = validate_public_url(url)
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/json;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-IN,en;q=0.9",
    }
    try:
        async with httpx.AsyncClient(timeout=FETCH_TIMEOUT_SEC, follow_redirects=True, headers=headers) as client:
            resp = await client.get(safe)
    except httpx.TimeoutException:
        raise PasteFetchError("The job page took too long to load. Copy the job description and paste it as text instead.")
    except httpx.HTTPError as exc:
        raise PasteFetchError(f"Couldn't open that link ({exc.__class__.__name__}). Copy the job description and paste it as text instead.")
    # Re-validate the final host after redirects.
    validate_public_url(str(resp.url))
    if resp.status_code >= 400:
        raise PasteFetchError(
            f"The site returned HTTP {resp.status_code} (it may need a login or block apps). Copy the job description and paste it as text instead."
        )
    body = resp.content[:MAX_PAGE_BYTES]
    return str(resp.url), body.decode(resp.encoding or "utf-8", errors="replace")


# ---------------------------------------------------------------------------
# HTML parsing
# ---------------------------------------------------------------------------


def _iter_jsonld(html: str) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for m in re.finditer(r"<script[^>]+application/ld\+json[^>]*>(.*?)</script>", html, re.DOTALL | re.IGNORECASE):
        raw = m.group(1).strip()
        try:
            data = json.loads(raw)
        except Exception:
            try:
                data = json.loads(html_lib.unescape(raw))
            except Exception:
                continue
        stack: list[Any] = [data]
        while stack:
            node = stack.pop()
            if isinstance(node, list):
                stack.extend(node)
            elif isinstance(node, dict):
                if "@graph" in node:
                    stack.append(node["@graph"])
                t = node.get("@type")
                types = t if isinstance(t, list) else [t]
                if any(str(x).lower() == "jobposting" for x in types):
                    out.append(node)
    return out


def _jsonld_location(node: dict[str, Any]) -> str:
    loc = node.get("jobLocation")
    locs = loc if isinstance(loc, list) else [loc]
    parts: list[str] = []
    for l in locs:
        if not isinstance(l, dict):
            continue
        addr = l.get("address") if isinstance(l.get("address"), dict) else {}
        bits: list[str] = []
        for k in ("addressLocality", "addressRegion", "addressCountry"):
            v = addr.get(k)
            if isinstance(v, dict):
                v = v.get("name")
            v = str(v or "").strip()
            if v and v not in bits:
                bits.append(v)
        s = ", ".join(bits)
        if s and s not in parts:
            parts.append(s)
    if str(node.get("jobLocationType") or "").upper() == "TELECOMMUTE":
        parts.append("Remote")
    return " / ".join(parts)[:160]


def _meta(html: str, prop: str) -> str:
    m = re.search(
        rf"<meta[^>]+(?:property|name)=[\"']{re.escape(prop)}[\"'][^>]+content=[\"']([^\"']*)[\"']",
        html,
        re.IGNORECASE,
    ) or re.search(
        rf"<meta[^>]+content=[\"']([^\"']*)[\"'][^>]+(?:property|name)=[\"']{re.escape(prop)}[\"']",
        html,
        re.IGNORECASE,
    )
    return html_lib.unescape(m.group(1)).strip() if m else ""


def _visible_text(html: str) -> str:
    from app.scrapers.normalizer import strip_html

    body = re.sub(r"<(script|style|noscript|svg|nav|footer|header|form)[^>]*>.*?</\1>", " ", html, flags=re.DOTALL | re.IGNORECASE)
    m = re.search(r"<main[^>]*>(.*?)</main>", body, re.DOTALL | re.IGNORECASE)
    if m and len(m.group(1)) > 500:
        body = m.group(1)
    return strip_html(body)


def parse_job_html(html: str, url: str) -> dict[str, Any]:
    """Extract {title, company, location, description_raw, apply_url} from a job page."""
    for node in _iter_jsonld(html):
        title = str(node.get("title") or "").strip()
        desc = str(node.get("description") or "")
        if title and len(desc) > 80:
            org = node.get("hiringOrganization")
            company = str(org.get("name") if isinstance(org, dict) else (org or "")).strip()
            exp_req = node.get("experienceRequirements")
            exp_text = ""
            if isinstance(exp_req, dict) and exp_req.get("monthsOfExperience"):
                try:
                    exp_text = f"\n\nExperience: {float(exp_req['monthsOfExperience']) / 12:g} years"
                except (TypeError, ValueError):
                    exp_text = ""
            return {
                "title": html_lib.unescape(title),
                "company": html_lib.unescape(company),
                "location": _jsonld_location(node),
                "description_raw": desc + exp_text,
                "apply_url": url,
                "posted_at": node.get("datePosted"),
                "job_type": str(node.get("employmentType") or ""),
            }
    title = _meta(html, "og:title")
    if not title:
        m = re.search(r"<title[^>]*>(.*?)</title>", html, re.DOTALL | re.IGNORECASE)
        title = html_lib.unescape(m.group(1)).strip() if m else ""
    company = _meta(html, "og:site_name")
    text = _visible_text(html)
    # "Role at Company | Site" / "Role - Company" patterns in page titles
    tm = re.match(r"^(.{3,120}?)\s+(?:at|@|-|–|\|)\s+(.{2,80}?)(?:\s*[|\-–]\s*.*)?$", title)
    if tm:
        title, company = tm.group(1).strip(), tm.group(2).strip() or company
    return {
        "title": title[:240],
        "company": company[:160],
        "location": "",
        "description_raw": text,
        "apply_url": url,
    }


# ---------------------------------------------------------------------------
# Raw text parsing (WhatsApp forwards, emails, copied JDs)
# ---------------------------------------------------------------------------


def clean_pasted_text(text: str) -> str:
    lines = []
    for ln in (text or "").replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        ln = _WA_PREFIX_RE.sub("", ln, count=1)
        ln = re.sub(r"[*_~]{1,3}([^*_~\n]+)[*_~]{1,3}", r"\1", ln)  # WhatsApp bold/italic
        lines.append(ln.rstrip())
    out = "\n".join(lines)
    return re.sub(r"\n{3,}", "\n\n", out).strip()


def _label_value(text: str, key: str) -> str:
    pat = re.compile(rf"^[\W_]*{_LABELS[key]}\s*[:\-–]\s*(.+)$", re.IGNORECASE | re.MULTILINE)
    m = pat.search(text)
    if not m:
        return ""
    return re.sub(r"\s+", " ", m.group(1)).strip(" .*-|")[:160]


def parse_job_text(text: str) -> dict[str, Any]:
    clean = clean_pasted_text(text)
    title = _label_value(clean, "title")
    company = _label_value(clean, "company")
    location = _label_value(clean, "location")
    if not title:
        m = re.search(r"\b(?:we\s*(?:are|'re)\s*hiring|hiring|looking for|urgent(?:ly)?\s*(?:hiring|requirement)(?:\s*for)?|openings?\s*for|vacancy\s*for)\s*[:\-]?\s*(?:an?\s+)?([A-Za-z][A-Za-z0-9 /&+.#()\-]{2,70}?)(?:\s+(?:at|in|@|for)\s+|[\n!.,]|$)", clean, re.IGNORECASE)
        if m:
            title = m.group(1).strip()
    if not company:
        m = re.search(r"\b(?:at|@|join)\s+([A-Z][A-Za-z0-9&.\- ]{1,50}?)(?:\s+(?:in|is|as|for|,)|[\n!.,]|$)", clean)
        if m:
            company = m.group(1).strip()
    if not title:
        for ln in clean.splitlines():
            s = ln.strip(" *-•#|")
            if 3 <= len(s) <= 80 and not _URL_RE.search(s):
                title = s
                break
    if not location:
        from app.ats.resume_parse import INDIAN_PLACES

        low = clean.lower()
        hits = [p for p in INDIAN_PLACES if p != "india" and re.search(rf"\b{re.escape(p)}\b", low)]
        if re.search(r"\b(?:remote|work from home|wfh)\b", low):
            hits.append("remote")
        location = ", ".join(h.title() for h in hits[:2])
    url_m = _URL_RE.search(clean)
    return {
        "title": title[:240],
        "company": company[:160],
        "location": location[:160],
        "description_raw": clean,
        "apply_url": url_m.group(0).rstrip(".,") if url_m else "",
    }


def new_job_id() -> str:
    return f"job-{uuid.uuid4().hex[:12]}"
