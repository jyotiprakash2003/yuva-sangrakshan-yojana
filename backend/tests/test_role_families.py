"""v6.0.1 (GitHub #4, #5): related job titles, industry field, and their use in search and filtering."""

from __future__ import annotations

import asyncio
import os
import sqlite3
import tempfile
from pathlib import Path

import india_testenv  # noqa: F401

from app.agents.collector_sahab import expand_search_queries
from app.agents.role_families import industry_tokens, related_titles, search_titles
from app.agents.vidhayak_ji import _build_vidhayak_prompt, _heuristic_classify
from app.scrapers.india_prefilter import ats_job_matches_profile

VFX_PROFILE = {
    "target_roles": ["Paint Artist", "Prep Artist"],
    "industry": "VFX & Animation",
    "core_skills": ["Nuke", "Silhouette", "Photoshop"],
    "preferred_locations": ["Mumbai", "Bengaluru"],
    "work_modes": ["Onsite", "Hybrid"],
    "years_experience": 1,
}


def _job(title: str, location: str = "Mumbai, India") -> dict:
    return {"id": "j1", "title": title, "company": "Studio", "location": location, "work_mode": "Onsite",
            "description_clean": "Paint and prep work in Nuke and Silhouette."}


def test_related_titles_for_paint_prep():
    titles = related_titles(["Paint Artist", "Prep Artist"])
    for expected in ("Roto/Paint Artist", "Cleanup Artist", "2D VFX Artist", "Paint & Prep Artist"):
        assert expected in titles
    # the user's own roles are not repeated
    assert "Paint Artist" not in titles and "Prep Artist" not in titles


def test_search_titles_keeps_own_roles_first_and_caps():
    q = search_titles(["Paint Artist", "Prep Artist"], "VFX", limit=5)
    assert q[:2] == ["Paint Artist", "Prep Artist"]
    assert len(q) == 5
    assert len({x.lower() for x in q}) == 5


def test_industry_steers_generic_role_only():
    assert "Compositor" in related_titles(["Artist"], "VFX") or "Roto/Paint Artist" in related_titles(["Artist"], "VFX")
    # a specific tech role is not pulled into VFX titles by an unrelated industry word
    assert related_titles(["Backend Engineer"], "VFX") == ["Backend Developer", "API Engineer", "Python Engineer"]
    assert industry_tokens("VFX & Animation") == {"vfx", "animation"}


def test_tech_synonyms_unchanged():
    assert related_titles(["Software Engineer"]) == ["Software Developer", "SDE", "Backend Engineer"]


def test_deterministic_expansion_searches_related_titles():
    expansion, warnings = asyncio.run(expand_search_queries(VFX_PROFILE, skip_llm=True))
    assert warnings == []
    assert expansion["search_queries"][:2] == ["Paint Artist", "Prep Artist"]
    assert len(expansion["search_queries"]) == 5
    assert "Roto/Paint Artist" in expansion["role_synonyms"]


def test_empty_roles_fall_back_to_industry():
    expansion, _ = asyncio.run(expand_search_queries({"target_roles": [], "industry": "VFX"}, skip_llm=True))
    assert "Software Engineer" not in expansion["search_queries"]
    assert any("VFX" in q or "Paint" in q or "Compositor" in q for q in expansion["search_queries"])


def test_ats_filter_keeps_related_vfx_titles():
    for title in ("Roto Artist", "Compositor", "Cleanup Artist", "2D VFX Artist"):
        ok, why = ats_job_matches_profile(_job(title), VFX_PROFILE)
        assert ok, (title, why)
    ok, why = ats_job_matches_profile(_job("Payroll Accountant"), VFX_PROFILE)
    assert not ok and why == "role"


def test_heuristic_scores_related_title_as_role_match():
    plain = _heuristic_classify(_job("Office Administrator"), VFX_PROFILE)["match_score"]
    related = _heuristic_classify(_job("Roto/Paint Artist"), VFX_PROFILE)
    assert related["match_score"] >= plain + 15
    assert "related name" in related["match_summary"] or related["match_score"] > plain


def test_vidhayak_prompt_carries_industry_and_related_titles():
    prompt = _build_vidhayak_prompt([_job("Compositor")], VFX_PROFILE)
    assert '"industry": "VFX & Animation"' in prompt
    assert "Roto/Paint Artist" in prompt


def test_profile_api_round_trips_industry():
    client, headers = india_testenv.client_and_token()
    r = client.put("/api/profile", json={"industry": "  VFX & Animation ", "target_roles": ["Paint Artist"]}, headers=headers)
    assert r.status_code == 200, r.text
    got = client.get("/api/profile", headers=headers).json()
    assert got["industry"] == "VFX & Animation"
    assert got["target_roles"] == ["Paint Artist"]
    # leaving industry out keeps it
    client.put("/api/profile", json={"years_experience": 2}, headers=headers)
    assert client.get("/api/profile", headers=headers).json()["industry"] == "VFX & Animation"


def test_migration_adds_industry_to_old_database(monkeypatch):
    from app.db import database

    tmp = tempfile.mkdtemp(prefix="ysy-industry-mig-")
    db_path = os.path.join(tmp, "old.db")
    conn = sqlite3.connect(db_path)
    conn.execute(
        "CREATE TABLE user_profile (id INTEGER PRIMARY KEY CHECK (id = 1), full_name TEXT NOT NULL DEFAULT '',"
        " email TEXT NOT NULL DEFAULT '', years_experience REAL NOT NULL DEFAULT 0,"
        " target_roles_json TEXT NOT NULL DEFAULT '[]', core_skills_json TEXT NOT NULL DEFAULT '[]',"
        " preferred_locations_json TEXT NOT NULL DEFAULT '[]', work_modes_json TEXT NOT NULL DEFAULT '[]',"
        " salary_expectation TEXT NOT NULL DEFAULT '', excluded_keywords_json TEXT NOT NULL DEFAULT '[]',"
        " resume_filename TEXT NOT NULL DEFAULT '', resume_text TEXT NOT NULL DEFAULT '',"
        " memory_notes TEXT NOT NULL DEFAULT '', updated_at TEXT NOT NULL DEFAULT (datetime('now')))"
    )
    conn.execute("INSERT INTO user_profile (id, target_roles_json) VALUES (1, '[\"Paint Artist\"]')")
    conn.commit()
    conn.close()

    monkeypatch.setattr(database, "DB_PATH", Path(db_path))
    database.init_db()
    prof = database.get_profile_dict()
    assert prof["industry"] == ""
    assert prof["target_roles"] == ["Paint Artist"]  # existing data untouched
