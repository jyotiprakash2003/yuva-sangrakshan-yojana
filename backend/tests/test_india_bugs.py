"""v6 India: regression tests for the 5 confirmed bugs (no network, no real LLM)."""

from __future__ import annotations

import asyncio
import io
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import httpx
import pytest

import india_testenv  # noqa: F401  (sets YSY_DATA_DIR / sys.path before app imports)


# ---------------------------------------------------------------------------
# Bug 1: local Ollama / LM Studio base URL
# ---------------------------------------------------------------------------


class _FakeOllama(BaseHTTPRequestHandler):
    seen: list[dict] = []

    def do_POST(self) -> None:  # noqa: N802
        length = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(length) or b"{}")
        _FakeOllama.seen.append({"path": self.path, "auth": self.headers.get("Authorization"), "body": body})
        payload = {
            "choices": [{"message": {"content": '{"ok": true, "model": "%s"}' % body.get("model")}}],
            "usage": {"prompt_tokens": 7, "completion_tokens": 5},
        }
        raw = json.dumps(payload).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def log_message(self, *args) -> None:  # silence
        pass


@pytest.fixture()
def fake_ollama():
    server = HTTPServer(("127.0.0.1", 0), _FakeOllama)
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    _FakeOllama.seen = []
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}/v1"
    finally:
        server.shutdown()


def test_secrets_accepts_localhost_ollama_base_url(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    client, headers = india_testenv.client_and_token()
    for url in ("http://localhost:11434/v1", "http://127.0.0.1:1234/v1", "http://192.168.1.20:11434/v1/"):
        r = client.patch("/api/secrets", json={"openai_base_url": url}, headers=headers)
        assert r.status_code == 200, r.text
        assert r.json()["openai_base_url"] == url.rstrip("/")
    # Still http/https only, and the error no longer talks about "Feed URL"
    r = client.patch("/api/secrets", json={"openai_base_url": "ftp://localhost/v1"}, headers=headers)
    assert r.status_code == 400
    assert "Feed" not in r.json()["detail"] and "Base URL" in r.json()["detail"]
    r = client.patch("/api/secrets", json={"openai_base_url": "http://user:pw@localhost:11434/v1"}, headers=headers)
    assert r.status_code == 400
    client.patch("/api/secrets", json={"openai_base_url": ""}, headers=headers)


def test_rss_feed_urls_keep_strict_public_check():
    client, headers = india_testenv.client_and_token()
    r = client.post(
        "/api/watchlist",
        json={"company_name": "Local", "ats_type": "rss", "board_slug_or_url": "http://localhost:8000/feed.rss"},
        headers=headers,
    )
    assert r.status_code == 400
    assert "Feed URL" in r.json()["detail"]


def test_openai_adapter_talks_to_local_server_without_key(monkeypatch, fake_ollama):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_BASE_URL", raising=False)
    from app.harness.api_adapter import DirectAPIAdapter, is_local_base_url
    from app.harness.secrets_store import update_secrets

    update_secrets({"openai_api_key": "", "openai_base_url": fake_ollama})
    try:
        adapter = DirectAPIAdapter("openai_api")
        assert is_local_base_url(fake_ollama)
        assert not is_local_base_url("https://api.openai.com/v1")
        status = adapter.get_status()
        assert status["installed"] is True and "Local" in status["binary_path"]

        res = asyncio.run(adapter.invoke("Say ok as JSON", "llama3.2:3b", timeout_sec=10))
        assert res.ok, res.error
        assert res.structured == {"ok": True, "model": "llama3.2:3b"}
        assert _FakeOllama.seen[-1]["path"] == "/v1/chat/completions"
        assert _FakeOllama.seen[-1]["auth"] == "Bearer ollama"
    finally:
        update_secrets({"openai_base_url": ""})


def test_remote_openai_still_requires_key(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_BASE_URL", raising=False)
    from app.harness.api_adapter import DirectAPIAdapter
    from app.harness.secrets_store import update_secrets

    update_secrets({"openai_api_key": "", "openai_base_url": "https://openrouter.ai/api/v1"})
    try:
        adapter = DirectAPIAdapter("openai_api")
        assert adapter.resolve_binary() is None
        res = asyncio.run(adapter.invoke("hi", "gpt-4o-mini", timeout_sec=5))
        assert not res.ok and "No API key" in res.error
    finally:
        update_secrets({"openai_base_url": ""})


# ---------------------------------------------------------------------------
# Bug 2: Indian / Odisha towns searched as USA
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "loc",
    [
        "Berhampur", "Brahmapur, Odisha", "Balasore", "Baleswar", "Baripada", "Jharsuguda", "Angul", "Bhadrak",
        "Jajpur", "Kendrapara", "Paradip", "Koraput", "Jeypore", "Bargarh", "Bolangir", "Balangir", "Dhenkanal",
        "Keonjhar", "Rayagada", "Bhubaneswar", "Karnataka", "Tamil Nadu", "Ludhiana", "Hosur", "Remote (India)",
    ],
)
def test_indian_towns_resolve_to_india(loc):
    from app.scrapers.jobspy_scraper import _country_for_location

    assert _country_for_location(loc) == "India"


def test_country_word_boundaries_and_defaults():
    from app.scrapers.jobspy_scraper import _country_for_location, default_country_for_profile

    assert _country_for_location("Bismarck, North Dakota") == "USA"  # "kota" inside Dakota must not match
    assert _country_for_location("Hyde Park, London") == "UK"
    assert _country_for_location("Salem, Oregon, United States") == "USA"
    # Remote / unknown falls back to the profile's country
    assert _country_for_location("Remote") == "USA"
    assert _country_for_location("Remote", "India") == "India"
    assert default_country_for_profile({"preferred_locations": ["Remote", "Baripada"]}) == "India"
    assert default_country_for_profile({"preferred_locations": ["Remote"]}) == "India"
    assert default_country_for_profile({"preferred_locations": ["Seattle"]}) == "USA"


def test_jobspy_remote_search_uses_india(monkeypatch):
    from app.scrapers import jobspy_scraper

    calls: list[tuple] = []

    def fake_scrape(site, query, loc, hours, n, jt=None, default_country=None):
        calls.append((site, loc, jobspy_scraper._country_for_location(loc, default_country)))
        return []

    monkeypatch.setattr(jobspy_scraper, "_scrape_single_site_sync", fake_scrape)
    asyncio.run(
        jobspy_scraper.scrape_jobspy_jobs(["Python Developer"], ["Remote", "Balasore"], sites=["indeed", "naukri"])
    )
    assert calls, "scraper was not called"
    assert all(country == "India" for _site, _loc, country in calls)
    assert any(site == "naukri" and loc == "Remote" for site, loc, _c in calls)


# ---------------------------------------------------------------------------
# Bug 3: LinkedIn jobs without descriptions
# ---------------------------------------------------------------------------

_LI_HTML = """
<html><body><section class="description">
<div class="description__text description__text--rich">
<div class="show-more-less-html__markup show-more-less-html__markup--clamp-after-5">
<p><strong>About the role</strong></p><p>We need a Python developer in Bhubaneswar. 0-2 years of experience.
Hybrid, 3 days in office. Stipend Rs 25,000 per month.</p><ul><li>FastAPI</li><li>SQL</li></ul>
</div>
<button class="show-more-less-html__button">Show more</button>
</div></section>
<figcaption class="num-applicants__caption">Over 200 applicants</figcaption>
</body></html>
"""


def _li_job(job_id: str, dedupe: str) -> dict:
    return {
        "title": "Python Developer",
        "company": "Acme",
        "location": "Bhubaneswar, Odisha, India",
        "work_mode": "Unknown",
        "experience_min": None,
        "experience_max": None,
        "seniority": "Unknown",
        "salary_display": "",
        "opportunity_type": "job",
        "apply_url": f"https://www.linkedin.com/jobs/view/python-developer-at-acme-{job_id}",
        "description_raw": "",
        "description_clean": "",
        "dedupe_hash": dedupe,
    }


def test_parse_linkedin_description():
    from app.scrapers.jobspy_scraper import parse_linkedin_description

    desc = parse_linkedin_description(_LI_HTML)
    assert "Python developer in Bhubaneswar" in desc and "FastAPI" in desc
    assert "Show more" not in desc
    assert parse_linkedin_description("<html>nothing</html>") == ""


def test_enrich_linkedin_jobs_fills_description_bounded():
    from app.scrapers.jobspy_scraper import enrich_linkedin_jobs

    requested: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requested.append(request.url.path)
        return httpx.Response(200, text=_LI_HTML)

    jobs = [_li_job(str(4000000000 + i), f"h{i}") for i in range(6)]
    known = {"h0"}  # already in DB -> no request

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            return await enrich_linkedin_jobs(jobs, skip_hashes=known, max_fetches=3, client=client)

    stats = asyncio.run(run())
    assert stats["attempted"] == 3 and stats["descriptions"] == 3
    assert len(requested) == 3 and all("/jobs-guest/jobs/api/jobPosting/" in p for p in requested)
    assert jobs[0]["description_clean"] == ""  # skipped (known)
    enriched = jobs[1]
    assert "FastAPI" in enriched["description_clean"]
    assert enriched["experience_min"] == 0.0 and enriched["experience_max"] == 2.0
    assert enriched["work_mode"] == "Hybrid"
    assert enriched["applicants_display"] == "200+"
    assert "25,000" in enriched["salary_display"]


def test_enrich_linkedin_jobs_stops_on_429():
    from app.scrapers.jobspy_scraper import enrich_linkedin_jobs

    count = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        count["n"] += 1
        return httpx.Response(429, text="slow down")

    jobs = [_li_job(str(5000000000 + i), f"r{i}") for i in range(20)]

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            return await enrich_linkedin_jobs(jobs, client=client)

    stats = asyncio.run(run())
    assert stats["descriptions"] == 0
    assert count["n"] <= 4  # at most the in-flight concurrency, then it stops


# ---------------------------------------------------------------------------
# Bug 4: PDF export turns Hindi/Odia into "?"
# ---------------------------------------------------------------------------

_UNICODE_MD = """# ଜ୍ୟୋତି ପ୍ରକାଶ
## Summary
Fresher from Bhubaneswar. हिन्दी में भी काम कर सकता हूँ। Expected ₹4.5 LPA.
## Languages
- ଓଡ଼ିଆ (Odia): native
- हिन्दी: fluent
"""


def test_pdf_export_embeds_unicode_fonts():
    pytest.importorskip("fpdf")
    from pypdf import PdfReader

    from app.agents.resume_export import build_resume_pdf_bytes
    from app.agents.resume_pdf_unicode import unicode_pdf_available

    assert unicode_pdf_available()
    pdf = build_resume_pdf_bytes(
        full_name="Jyoti", target_role="SDE", company="Acme", tailored_summary="", resume_markdown=_UNICODE_MD
    )
    assert pdf.startswith(b"%PDF")
    reader = PdfReader(io.BytesIO(pdf))
    fonts = set()
    for obj in reader.pages[0]["/Resources"]["/Font"].values():
        fonts.add(str(obj.get_object()["/BaseFont"]))
    assert any("NotoSansOriya" in f for f in fonts), fonts
    assert any("NotoSansDevanagari" in f for f in fonts), fonts
    text = reader.pages[0].extract_text()
    assert "?" not in text
    assert "Bhubaneswar" in text and "₹4.5" in text
    assert "ଓ" in text and "ह" in text  # Odia + Devanagari glyphs map back to Unicode


def test_pdf_latin_fallback_still_works(monkeypatch):
    from app.agents import resume_pdf_unicode
    from app.agents.resume_export import build_resume_pdf_bytes

    monkeypatch.setattr(resume_pdf_unicode, "unicode_pdf_available", lambda: False)
    pdf = build_resume_pdf_bytes(
        full_name="A", target_role="", company="", tailored_summary="", resume_markdown="# A\n- Python"
    )
    assert pdf.startswith(b"%PDF") and b"Helvetica" in pdf


def test_docx_export_keeps_unicode():
    from docx import Document

    from app.agents.resume_export import build_resume_docx_bytes

    data = build_resume_docx_bytes(
        full_name="Jyoti", target_role="SDE", company="Acme", tailored_summary="", resume_markdown=_UNICODE_MD
    )
    text = "\n".join(p.text for p in Document(io.BytesIO(data)).paragraphs)
    assert "ଜ୍ୟୋତି ପ୍ରକାଶ" in text and "हिन्दी" in text and "₹4.5" in text


# ---------------------------------------------------------------------------
# Bug 5: soft dedupe collapsing different cities
# ---------------------------------------------------------------------------


def test_soft_dedupe_keeps_cities_apart_but_collapses_remote():
    from app.scrapers.normalizer import soft_dedupe_key

    bbsr = soft_dedupe_key("TCS", "Java Developer", "Bhubaneswar, Odisha, India", "Onsite")
    pune = soft_dedupe_key("TCS", "Java Developer", "Pune, Maharashtra, India", "Onsite")
    assert bbsr != pune
    assert soft_dedupe_key("TCS", "Java Developer", "Pune", "Hybrid") != soft_dedupe_key(
        "TCS", "Java Developer", "Bengaluru", "Hybrid"
    )
    # Same city, different spelling / sources disagreeing on hybrid vs onsite -> same opening
    assert soft_dedupe_key("Acme Pvt Ltd", "SDE 1", "Bangalore", "Onsite") == soft_dedupe_key(
        "Acme", "SDE 1", "Bengaluru, Karnataka", "Hybrid"
    )
    assert soft_dedupe_key("Acme", "SDE 1", "BBSR", "Onsite") == soft_dedupe_key(
        "Acme", "SDE 1", "Bhubaneshwar", "Unknown"
    )
    # Remote collapses across locations
    assert soft_dedupe_key("Acme", "SDE 1", "Remote, India", "Remote") == soft_dedupe_key(
        "Acme", "SDE 1", "Pune", "Remote"
    )
