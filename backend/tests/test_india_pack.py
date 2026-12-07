"""v6 India relevance pack: pre-filter, ATS filter, watchlist seeds, scam-shield storage + API, hunt wiring."""

from __future__ import annotations

import asyncio
import json
import uuid

import pytest

import india_testenv  # noqa: F401

from app.scrapers.india_prefilter import (
    apply_marks,
    assess_fit,
    filter_ats_jobs,
    skipped_classifications,
    split_for_llm,
)
from app.scrapers.normalizer import normalize_job

FRESHER = {
    "years_experience": 0,
    "target_roles": ["Software Engineer", "Python Developer"],
    "core_skills": ["Python", "React", "SQL"],
    "preferred_locations": ["Bhubaneswar", "Remote (India)", "Bengaluru"],
    "work_modes": ["Remote", "Hybrid", "Onsite"],
    "excluded_keywords": [],
}


def _job(title: str, location: str = "Bhubaneswar, Odisha, India", desc: str = "", **extra) -> dict:
    raw = {
        "title": title,
        "company": extra.pop("company", "Acme"),
        "location": location,
        "source": "linkedin",
        "source_layer": "jobspy",
        "apply_url": f"https://example.com/jobs/{uuid.uuid4().hex[:8]}",
        "description_raw": desc,
    }
    raw.update(extra)
    job = normalize_job(raw)
    job["id"] = f"job-{uuid.uuid4().hex[:10]}"
    return job


# ---------------------------------------------------------------------------
# Pre-filter
# ---------------------------------------------------------------------------


def test_prefilter_skips_clear_mismatches_and_marks_borderline():
    senior_exp = _job("Backend Engineer", desc="Requires 5+ years of experience with Python.")
    borderline = _job("Python Developer", desc="2-4 years of experience preferred.")
    good = _job("Python Developer", desc="Freshers welcome. 0-1 years of experience.")
    abroad = _job("Software Engineer", location="Austin, TX, United States", desc="Onsite in Austin.")
    remote_us = _job("Software Engineer", location="Remote - United States", desc="fully remote role")
    telecaller = _job("Telecaller (Hindi/Odia)", desc="Voice process, fresher ok")
    senior_title = _job("Senior Software Engineer")
    intern = _job("Python Developer Intern")

    assert assess_fit(senior_exp, FRESHER)[0] == "skip"
    assert assess_fit(borderline, FRESHER)[0] == "mark"
    assert assess_fit(good, FRESHER)[0] == "keep"
    assert assess_fit(abroad, FRESHER)[0] == "skip"
    assert assess_fit(remote_us, FRESHER)[0] == "skip"  # profile wants Remote (India), not global remote
    assert assess_fit(telecaller, FRESHER)[0] == "skip"
    assert assess_fit(senior_title, FRESHER)[0] == "skip"
    assert assess_fit(intern, FRESHER)[0] == "keep"

    global_remote_profile = dict(FRESHER, preferred_locations=["Bhubaneswar", "Remote"])
    assert assess_fit(remote_us, global_remote_profile)[0] == "mark"

    experienced = dict(FRESHER, years_experience=5)
    assert assess_fit(senior_exp, experienced)[0] == "keep"
    assert assess_fit(senior_title, experienced)[0] == "keep"

    sales_profile = dict(FRESHER, target_roles=["Telecaller", "Customer Support"], core_skills=["Communication"])
    assert assess_fit(telecaller, sales_profile)[0] == "keep"


def test_split_for_llm_summary_and_classifications():
    jobs = [
        _job("Backend Engineer", desc="Minimum 5 years of experience required."),
        _job("Data Engineer", desc="6+ years experience in Spark."),
        _job("Python Developer", desc="2-4 years of experience."),
        _job("React Developer", desc="Freshers can apply."),
    ]
    to_llm, skipped, marks, notes = split_for_llm(jobs, FRESHER)
    assert len(skipped) == 2 and len(to_llm) == 2 and len(marks) == 1
    assert notes and "skipped 2 jobs" in notes[0] and "needing 5+ years" in notes[0]
    assert "borderline" in notes[1]

    cls = skipped_classifications(skipped, FRESHER)
    assert all(c["triage_bucket"] == "low" and c["match_score"] <= 30 for c in cls)
    assert all(c["red_flags"][0].startswith("Skipped by India filter") for c in cls)

    llm_like = [{"job_id": j["id"], "red_flags": ["x"]} for j in to_llm]
    apply_marks(llm_like, marks)
    marked = [c for c in llm_like if c["job_id"] in marks]
    assert marked and marked[0]["red_flags"][0].startswith("Asks for 2+ years")


# ---------------------------------------------------------------------------
# ATS watchlist filter
# ---------------------------------------------------------------------------


def test_ats_filter_role_and_location():
    jobs = [
        _job("Software Engineer, Payments", location="Bengaluru, India"),
        _job("Account Executive, Enterprise Sales", location="Bengaluru, India"),
        _job("Software Engineer", location="San Francisco, CA, United States"),
        _job("Frontend Engineer", location="Remote"),
        _job("Data Analyst", location="Hyderabad"),
    ]
    kept, dropped = filter_ats_jobs(jobs, FRESHER)
    titles = [j["title"] for j in kept]
    assert "Software Engineer, Payments" in titles
    assert "Frontend Engineer" in titles and "Data Analyst" in titles
    assert "Account Executive, Enterprise Sales" not in titles
    assert dropped == {"role": 1, "location": 1}
    assert filter_ats_jobs(jobs, None)[0] == jobs


def test_scrape_ats_sources_applies_profile_filter(monkeypatch):
    from app.scrapers import ats_scraper

    board = [
        _job("Software Engineer", location="Bengaluru, India"),
        _job("Sales Development Representative", location="Bengaluru, India"),
        _job("Software Engineer", location="Dublin, Ireland, United Kingdom"),
    ]

    async def fake_fetch(client, company, slug, max_jobs, hours_old=24):
        assert max_jobs > 30  # whole board fetched before filtering
        return list(board)

    monkeypatch.setattr(ats_scraper, "_fetch_greenhouse", fake_fetch)
    stats: dict = {}
    jobs, counts, warnings, errors = asyncio.run(
        ats_scraper.scrape_ats_sources(
            [{"id": 1, "company_name": "PhonePe", "ats_type": "greenhouse", "board_slug_or_url": "phonepe", "enabled": 1}],
            profile=FRESHER,
            filter_stats=stats,
        )
    )
    assert [j["title"] for j in jobs] == ["Software Engineer"]
    assert stats == {"role": 1, "location": 1}


# ---------------------------------------------------------------------------
# Watchlist seeds + DB migration
# ---------------------------------------------------------------------------


def test_indian_watchlist_seeded_once_without_duplicates():
    from app.db.database import get_connection, init_db
    from app.scrapers.india_watchlist import INDIAN_WATCHLIST_SEEDS

    init_db()
    conn = get_connection()
    try:
        rows = conn.execute("SELECT company_name, ats_type, board_slug_or_url FROM watchlist_sources").fetchall()
        slugs = {(r["ats_type"], r["board_slug_or_url"]) for r in rows}
        for _c, ats, slug in INDIAN_WATCHLIST_SEEDS:
            assert (ats, slug) in slugs
        assert ("greenhouse", "stripe") in slugs  # existing seeds untouched
        conn.execute("DELETE FROM watchlist_sources WHERE board_slug_or_url = 'phonepe'")
        conn.commit()
        cols = {r["name"] for r in conn.execute("PRAGMA table_info(jobs)").fetchall()}
        assert {"scam_risk", "scam_flags_json"} <= cols
    finally:
        conn.close()

    init_db()  # second startup: no duplicates, removed company not re-added
    conn = get_connection()
    try:
        n = conn.execute("SELECT COUNT(*) FROM watchlist_sources WHERE board_slug_or_url = 'razorpay'").fetchone()[0]
        gone = conn.execute("SELECT COUNT(*) FROM watchlist_sources WHERE board_slug_or_url = 'phonepe'").fetchone()[0]
        assert n == 1 and gone == 0
    finally:
        conn.close()


def test_migration_upgrades_v5_database(tmp_path, monkeypatch):
    """A v5 jobs table without scam columns gets them, and old rows default to 'none'."""
    import sqlite3

    from app.config import SCHEMA_SQL_PATH

    db = tmp_path / "old.db"
    conn = sqlite3.connect(db)
    conn.executescript(SCHEMA_SQL_PATH.read_text(encoding="utf-8"))  # v5 schema: jobs table has no scam columns
    cols = {r[1] for r in conn.execute("PRAGMA table_info(jobs)").fetchall()}
    assert "scam_risk" not in cols
    conn.execute("INSERT INTO jobs (id, dedupe_hash, title, company, source, apply_url) VALUES ('j1','h1','Dev','Acme','x','https://a.b/c')")
    conn.commit()
    conn.close()

    from app.db import database

    monkeypatch.setattr(database, "DB_PATH", db)
    database.init_db()
    conn = sqlite3.connect(db)
    try:
        row = conn.execute("SELECT scam_risk, scam_flags_json FROM jobs WHERE id = 'j1'").fetchone()
        assert row == ("none", "[]")
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Scam shield storage, API and hunt wiring
# ---------------------------------------------------------------------------


def _insert_job(conn, job: dict) -> None:
    conn.execute(
        """
        INSERT INTO jobs (id, dedupe_hash, title, company, location, source, apply_url, description_raw, description_clean)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            job["id"], job["dedupe_hash"], job["title"], job["company"], job.get("location", ""), job["source"],
            job["apply_url"], job.get("description_raw", ""), job.get("description_clean", ""),
        ),
    )


def test_backfill_api_filter_and_scam_check():
    from app.db.database import get_connection
    from app.scrapers.india_prefilter import backfill_scam_risk

    client, headers = india_testenv.client_and_token()
    scam = _job("Work From Home Typing Job", company="Easy Earn", desc="Pay registration fee of Rs 999. Earn ₹3,000 daily from home.")
    legit = _job("Python Developer", company="Odisha Tech", desc="Bhubaneswar. Salary ₹4-6 LPA. Apply on our careers page.")
    conn = get_connection()
    try:
        _insert_job(conn, scam)
        _insert_job(conn, legit)
        conn.commit()
    finally:
        conn.close()

    assert backfill_scam_risk() >= 2
    assert backfill_scam_risk() == 0  # watermark: second run is a no-op

    r = client.get(f"/api/jobs/{scam['id']}", headers=headers)
    assert r.status_code == 200
    body = r.json()
    assert body["scam_risk"] == "high" and body["scam_flags"]

    all_ids = {j["id"] for j in client.get("/api/jobs?limit=500", headers=headers).json()["items"]}
    hidden_ids = {j["id"] for j in client.get("/api/jobs?limit=500&scam=hide_high", headers=headers).json()["items"]}
    assert scam["id"] in all_ids and scam["id"] not in hidden_ids and legit["id"] in hidden_ids
    risky = client.get("/api/jobs?limit=500&scam=risky", headers=headers).json()["items"]
    assert any(j["id"] == scam["id"] for j in risky) and all(j["scam_risk"] != "none" for j in risky)

    r = client.post(f"/api/jobs/{legit['id']}/scam-check", headers=headers)
    assert r.status_code == 200 and r.json()["scam_risk"] == "none" and "Never pay" in r.json()["note"]
    assert client.post("/api/jobs/nope/scam-check", headers=headers).status_code == 404
    presets = client.get("/api/india/location-presets", headers=headers).json()["items"]
    assert [p["label"] for p in presets] == [
        "Bhubaneswar", "All Odisha", "Remote (India)", "Bengaluru + Hyderabad + Pune (tech hubs)",
    ]


def test_morning_hunt_prefilter_and_scam_wiring(monkeypatch):
    """End-to-end hunt with mocked scrapers (no network, skip_llm)."""
    from app.db.database import get_connection
    from app.pipeline import morning_hunt

    profile = dict(FRESHER)
    monkeypatch.setattr(morning_hunt, "get_profile_dict", lambda: profile)

    async def fake_expand(p, skip_llm=False):
        return {"search_queries": ["Python Developer"], "location_queries": ["Bhubaneswar"]}, []

    tag = uuid.uuid4().hex[:6]
    feed = [
        _job(f"Python Developer {tag}", company="Odisha Tech", desc="Freshers. Salary ₹4 LPA. Bhubaneswar office."),
        _job(f"Staff Backend Engineer {tag}", desc="Requires 8+ years of experience."),
        _job(f"Data Entry Work {tag}", company="Easy Earn", desc="Pay registration fee Rs 500. Earn ₹2,000 daily from home."),
    ]

    async def fake_ats(*args, **kwargs):
        assert kwargs.get("profile") is profile
        return [], {}, [], {}

    async def fake_feeds(*args, **kwargs):
        return list(feed), {"rss": len(feed)}, [], {}

    monkeypatch.setattr(morning_hunt, "expand_search_queries", fake_expand)
    monkeypatch.setattr(morning_hunt, "scrape_ats_sources", fake_ats)
    monkeypatch.setattr(morning_hunt, "scrape_feed_sources", fake_feeds)

    run_id = f"hunt-test-{tag}"
    out = asyncio.run(
        morning_hunt._run_morning_hunt_impl(run_id, trigger_type="smoke_test", skip_jobspy=True, skip_llm=True)
    )
    assert out["status"] == "completed", out  # informational notes must not make the run 'partial'
    assert out["jobs_new"] == 3
    assert any("India filter: skipped 1 job" in w for w in out["warnings"]), out["warnings"]
    assert any("Scam shield: 1 new job" in w for w in out["warnings"]), out["warnings"]

    conn = get_connection()
    try:
        rows = {r["title"]: dict(r) for r in conn.execute("SELECT * FROM jobs WHERE hunt_run_id = ?", (run_id,))}
    finally:
        conn.close()
    staff = rows[f"Staff Backend Engineer {tag}"]
    assert staff["triage_bucket"] == "low" and "Skipped by India filter" in staff["red_flags_json"]
    assert rows[f"Data Entry Work {tag}"]["scam_risk"] == "high"
    assert json.loads(rows[f"Data Entry Work {tag}"]["scam_flags_json"])
    assert rows[f"Python Developer {tag}"]["scam_risk"] == "none"
