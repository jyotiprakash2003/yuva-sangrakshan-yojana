"""v6.1.0 Vidhayak Ji: honest score source, Ask Me holds real decisions only, approve prepares a kit,
and Claude calls use YSY's short system prompt. No network, no real LLM."""

from __future__ import annotations

import os
import sys
import tempfile
import time
import uuid
from pathlib import Path

os.environ.setdefault("YSY_DATA_DIR", tempfile.mkdtemp(prefix="ysy-vj-test-"))
os.environ.setdefault("YSY_SMOKE_TEST", "1")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.agents import vidhayak_ji as vj  # noqa: E402

LONG_DESC = "We need a product designer to own seller onboarding flows in Figma. " * 6
PROFILE = {
    "target_roles": ["Product Designer"],
    "core_skills": ["Figma", "Prototyping"],
    "preferred_locations": ["Bengaluru"],
    "work_modes": ["Onsite", "Hybrid", "Remote"],
    "years_experience": 1,
}


def _job(jid: str, desc: str = LONG_DESC, **kw):
    return {"id": jid, "title": "Product Designer", "company": "Styli", "location": "Bengaluru",
            "source": "linkedin", "description_clean": desc, **kw}


def _insert(job: dict) -> None:
    from app.db.database import get_connection, init_db

    init_db()
    conn = get_connection()
    try:
        conn.execute(
            """INSERT INTO jobs (id, dedupe_hash, title, company, source, apply_url, description_clean)
               VALUES (?, ?, ?, ?, 'linkedin', 'https://example.com', ?)""",
            (job["id"], f"hash-{job['id']}", job["title"], job["company"], job["description_clean"]),
        )
        conn.commit()
    finally:
        conn.close()


def _ask_items(jid: str) -> list:
    from app.db.database import get_connection

    conn = get_connection()
    try:
        return conn.execute("SELECT * FROM ask_me_items WHERE job_id = ?", (jid,)).fetchall()
    finally:
        conn.close()


def _cls(jid: str, bucket: str, score: int, question: str = "", source: str = "llm") -> dict:
    fb = vj._heuristic_classify(_job(jid), PROFILE)
    return {**fb, "triage_bucket": bucket, "match_score": score, "ask_user_question": question, "score_source": source}


def test_score_source_marks_llm_and_heuristic():
    fb = vj._heuristic_classify(_job("s1"), PROFILE)
    assert fb["score_source"] == "heuristic"
    llm = vj._sanitize_classification({"job_id": "s1", "match_score": 80}, fb)
    assert llm["score_source"] == "llm"


def test_heuristic_strong_match_asks_nothing():
    fb = vj._heuristic_classify(_job("s2"), PROFILE)
    if fb["triage_bucket"] == "priority":
        assert fb["ask_user_question"] == ""


def test_strong_matches_skip_ask_me():
    jid = f"vj-{uuid.uuid4().hex[:8]}"
    job = _job(jid)
    _insert(job)
    created = vj.apply_classifications_to_db([_cls(jid, "priority", 92)], {jid: job})
    assert created == 0 and _ask_items(jid) == []


def test_ask_user_with_description_and_question_escalates():
    jid = f"vj-{uuid.uuid4().hex[:8]}"
    job = _job(jid)
    _insert(job)
    q = "Needs 3+ yrs and you have 1; still apply?"
    created = vj.apply_classifications_to_db([_cls(jid, "ask_user", 72, q)], {jid: job})
    items = _ask_items(jid)
    assert created == 1 and items[0]["question"] == q


def test_jobs_without_description_never_escalate():
    jid = f"vj-{uuid.uuid4().hex[:8]}"
    job = _job(jid, desc="Apply now")
    _insert(job)
    created = vj.apply_classifications_to_db(
        [_cls(jid, "ask_user", 76, "Lacks a description; should we check whether it fits?")], {jid: job}
    )
    assert created == 0 and _ask_items(jid) == []


def test_ask_user_without_specific_question_does_not_escalate():
    jid = f"vj-{uuid.uuid4().hex[:8]}"
    job = _job(jid)
    _insert(job)
    assert vj.apply_classifications_to_db([_cls(jid, "ask_user", 70, "")], {jid: job}) == 0


def test_score_source_is_stored():
    from app.db.database import get_connection

    jid = f"vj-{uuid.uuid4().hex[:8]}"
    job = _job(jid)
    _insert(job)
    vj.apply_classifications_to_db([_cls(jid, "normal", 60, source="heuristic")], {jid: job})
    conn = get_connection()
    try:
        row = conn.execute("SELECT score_source FROM jobs WHERE id = ?", (jid,)).fetchone()
    finally:
        conn.close()
    assert row["score_source"] == "heuristic"


def test_prompt_sends_longer_description_and_flag():
    prompt = vj._build_vidhayak_prompt([_job("p1", desc="x" * 5000), _job("p2", desc="")], PROFILE)
    assert "x" * vj.PROMPT_DESCRIPTION_CHARS in prompt
    assert '"has_description": false' in prompt
    assert "Never use 'ask_user' just because the description is missing" in prompt


def test_claude_calls_use_short_system_prompt(monkeypatch):
    from app.harness import claude_adapter as ca

    seen: list[list[str]] = []

    def fake_run(cmd, **kwargs):
        seen.append(cmd)

        class P:
            returncode = 0
            stdout = ""
            stderr = ""

        return P()

    monkeypatch.setattr(ca, "run_tracked", fake_run)
    adapter = ca.ClaudeCodeAdapter()
    adapter._run_claude("claude", "hi", "sonnet", None, 10)
    assert "--system-prompt" in seen[0]
    assert seen[0][seen[0].index("--system-prompt") + 1] == ca.YSY_SYSTEM_PROMPT
    adapter._run_claude("claude", "hi", "sonnet", None, 10, False)
    assert "--system-prompt" not in seen[1]


def test_approve_queues_application_kit(monkeypatch):
    from fastapi.testclient import TestClient

    from app.agents import pa_sir
    from app.db.database import get_connection, get_or_create_service_token
    from app.main import app

    calls: list[str] = []

    async def fake_draft(job_id: str, custom_instruction: str = ""):
        calls.append(job_id)
        return {}

    monkeypatch.setattr(pa_sir, "generate_job_draft", fake_draft)

    jid = f"vj-{uuid.uuid4().hex[:8]}"
    _insert(_job(jid))
    conn = get_connection()
    try:
        conn.execute(
            "INSERT INTO ask_me_items (id, job_id, agent_id, title, question, status) "
            "VALUES (?, ?, 'vidhayak_ji', 't', 'q', 'pending')",
            (f"ask-{jid}", jid),
        )
        conn.commit()
    finally:
        conn.close()

    with TestClient(app) as c:
        c.headers["X-YSY-Service-Token"] = get_or_create_service_token()
        r = c.patch(f"/api/ask-me/ask-{jid}", json={"action": "approve"})
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["kit_queued"] is True
        assert body["job"]["status"] == "saved"
        deadline = time.time() + 3
        while not calls and time.time() < deadline:
            c.get("/api/health")
            time.sleep(0.05)
    assert calls == [jid]
