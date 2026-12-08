"""v6 ATS tests: pure scorer unit tests + FastAPI TestClient flow. No network, no real LLM.

Run with pytest, or directly: python backend/tests/test_ats.py
"""

from __future__ import annotations

import io
import os
import sys
import tempfile
from pathlib import Path

# Throwaway data dir BEFORE importing the app.
_TMP = tempfile.mkdtemp(prefix="ysy-ats-test-")
os.environ["YSY_DATA_DIR"] = _TMP
os.environ["YSY_SMOKE_TEST"] = "1"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.ats.extract import analyze_pdf  # noqa: E402
from app.ats.fit import quick_fit_score, quick_requirements, score_fit  # noqa: E402
from app.ats.paste import parse_job_html, parse_job_text  # noqa: E402
from app.ats.readiness import compute_readiness  # noqa: E402
from app.ats.synonyms import canonicalize, find_skills, term_present  # noqa: E402

GOOD_RESUME = """Priya Das
Bhubaneswar, Odisha | priya.das@gmail.com | +91 98765 43210 | linkedin.com/in/priyadas

Summary
Full Stack Developer (fresher) building web apps with React and Node.js.

Education
B.Tech, Computer Science and Engineering - KIIT University, Bhubaneswar, 2021 - 2025 - CGPA 8.4/10

Experience
Software Development Intern - TechNova Pvt Ltd, Bhubaneswar    Jun 2024 - Aug 2024
• Built 6 REST API endpoints in Node.js and Express for an inventory dashboard used by 40 staff.
• Reduced page load time by 35% by adding Redis caching and lazy loading in React.
• Wrote 50+ unit tests with Jest, raising coverage from 40% to 78%.

Projects
Campus Placement Portal - ReactJS, Node, MongoDB    Jan 2024 - Apr 2024
• Developed a placement portal for 1,200 students with role-based login and resume uploads.
• Deployed on AWS EC2 with Docker and GitHub Actions CI/CD.
Expense Tracker - Python, Flask, SQLite    Aug 2023 - Oct 2023
• Designed a Flask app to track monthly spending with charts in Matplotlib.
• Analysed 3 months of data and cut unnecessary spending by 20%.

Skills
Languages: Python, JS, TypeScript, SQL, Java
Frameworks: React.js, Node.js, Express, Flask
Tools: Git, Docker, AWS, MongoDB, MySQL, Redis, Postman
"""

JOB_FRESHER = {
    "id": "job-a",
    "title": "Full Stack Developer (Fresher)",
    "company": "Infosys",
    "description_clean": (
        "We are hiring freshers.\nRequirements:\n- Strong in JavaScript, React and Node.js\n"
        "- Knowledge of SQL and MongoDB\n- B.Tech/B.E. in CS or IT\nNice to have:\n- Docker, AWS\n- Kubernetes\n"
        "About us:\nWe are an AI and machine learning company."
    ),
    "experience_min": 0,
}

JOB_SENIOR = dict(JOB_FRESHER, id="job-b", title="Full Stack Developer", experience_min=None,
                  description_clean=JOB_FRESHER["description_clean"].replace("We are hiring freshers.", "Need 5+ years of experience in software development."))


def _strip_time(d: dict) -> dict:
    return {k: v for k, v in d.items() if k != "computed_at"}


# ---------------------------------------------------------------------------
# Synonyms
# ---------------------------------------------------------------------------


def test_synonyms_variants():
    s = find_skills("ReactJS, React.js, JS, ML, Node, NodeJS, k8s, Postgres, MS Excel, Tally ERP 9")
    for want in ("React", "JavaScript", "Machine Learning", "Node.js", "Kubernetes", "PostgreSQL", "Excel", "Tally"):
        assert want in s, (want, s)
    assert canonicalize("ReactJS") == "React"
    assert canonicalize("machine-learning") == "Machine Learning"
    assert term_present("Node.js", "worked with node js daily")
    # Ordinary English must not become skills
    assert "Excel" not in find_skills("I excel at teamwork")
    assert "REST APIs" not in find_skills("the rest of the team")
    assert "Java" not in find_skills("JavaScript developer")


# ---------------------------------------------------------------------------
# Readiness
# ---------------------------------------------------------------------------


def test_readiness_deterministic_and_good_resume_scores_high():
    a = compute_readiness(GOOD_RESUME)
    b = compute_readiness(GOOD_RESUME)
    assert _strip_time(a) == _strip_time(b)
    assert a["score"] >= 85, a["score"]
    assert [c["key"] for c in a["breakdown"]] == ["parseability", "structure", "content", "completeness"]
    assert sum(c["max"] for c in a["breakdown"]) == 100
    # Text-only resumes report layout checks as not checked, never as failed.
    pc = {c["id"]: c for c in a["breakdown"][0]["checks"]}
    assert pc["single_column"]["status"] == "not_checked"
    assert a["ats_view_text"].startswith("Priya Das")


def test_missing_contact_detected():
    no_contact = "\n".join(l for l in GOOD_RESUME.splitlines() if "@" not in l)
    r = compute_readiness(no_contact)
    checks = {c["id"]: c for cat in r["breakdown"] for c in cat["checks"]}
    assert checks["email"]["passed"] is False
    assert checks["phone"]["passed"] is False
    assert checks["linkedin"]["passed"] is False
    assert checks["contact_in_text"]["passed"] is False
    assert r["score"] < compute_readiness(GOOD_RESUME)["score"]
    assert any("email" in t.lower() for t in r["tips"])


def test_keyword_stuffing_flagged():
    stuffed = GOOD_RESUME + "\nKeywords: " + ", ".join(["Python"] * 15) + "\n"
    r = compute_readiness(stuffed)
    checks = {c["id"]: c for cat in r["breakdown"] for c in cat["checks"]}
    assert r["keyword_stuffing"] is True
    assert checks["keyword_stuffing"]["passed"] is False
    clean = compute_readiness(GOOD_RESUME)
    assert clean["keyword_stuffing"] is False


def test_pronouns_and_buzzwords():
    weak = GOOD_RESUME.replace("• Built", "• I built").replace("Summary\n", "Summary\nI am a hardworking, passionate team player and quick learner. My goal is to grow.\n")
    r = compute_readiness(weak)
    checks = {c["id"]: c for cat in r["breakdown"] for c in cat["checks"]}
    assert checks["no_pronouns"]["passed"] is False
    assert checks["buzzwords"]["passed"] is False


# ---------------------------------------------------------------------------
# Layout fixtures (hand-built PDF, python-docx)
# ---------------------------------------------------------------------------


def _make_pdf(fragments: list[tuple[float, float, str]]) -> bytes:
    """Minimal one-page PDF with Helvetica text at absolute positions (no reportlab)."""
    def esc(t: str) -> str:
        return t.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    ops = ["BT /F1 10 Tf"]
    for x, y, t in fragments:
        ops.append(f"1 0 0 1 {x:.1f} {y:.1f} Tm ({esc(t)}) Tj")
    ops.append("ET")
    stream = "\n".join(ops).encode("latin-1")
    objs = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>",
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out = io.BytesIO()
    out.write(b"%PDF-1.4\n")
    offsets = []
    for i, body in enumerate(objs, start=1):
        offsets.append(out.tell())
        out.write(f"{i} 0 obj\n".encode() + body + b"\nendobj\n")
    xref = out.tell()
    out.write(f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode())
    for off in offsets:
        out.write(f"{off:010d} 00000 n \n".encode())
    out.write(f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode())
    return out.getvalue()


_LEFT = [
    "Priya Das", "priya.das@gmail.com", "+91 98765 43210", "Bhubaneswar, Odisha", "SKILLS",
    "Python, JavaScript, SQL", "React, Node.js, Express", "Git, Docker, AWS", "EDUCATION",
    "B.Tech CSE, KIIT University", "2021 - 2025, CGPA 8.4", "LANGUAGES", "English, Hindi, Odia",
]
_RIGHT = [
    "Full Stack Developer (fresher)", "EXPERIENCE", "Software Intern at TechNova Pvt Ltd",
    "Built 6 REST API endpoints in Node.js", "Reduced page load time by 35 percent",
    "Wrote 50 unit tests with Jest for the app", "PROJECTS", "Campus Placement Portal in React",
    "Developed portal used by 1200 students", "Deployed on AWS EC2 with Docker and CI",
    "Expense Tracker built with Python Flask", "Analysed spending data with Pandas", "Cut spending by 20 percent overall",
]


def test_two_column_pdf_detected():
    frags = []
    for i, (l, r) in enumerate(zip(_LEFT, _RIGHT)):
        y = 740 - i * 18
        frags.append((40, y, l))
        frags.append((300, y, r))
    text, layout = analyze_pdf(_make_pdf(frags))
    assert "Priya Das" in text
    assert layout.multi_column is True, layout.as_dict()
    r = compute_readiness("", file_bytes=_make_pdf(frags), filename="resume.pdf")
    checks = {c["id"]: c for c in r["breakdown"][0]["checks"]}
    assert checks["single_column"]["passed"] is False
    assert checks["single_column"]["tip"]


def test_single_column_pdf_not_flagged():
    lines = _LEFT + _RIGHT
    frags = [(50, 760 - i * 14, t) for i, t in enumerate(lines)]
    # A right-aligned date on the same row as a role is normal single-column layout.
    frags.append((470, 760 - 2 * 14, "Jun 2024 - Aug 2024"))
    _text, layout = analyze_pdf(_make_pdf(frags))
    assert layout.multi_column is False, layout.as_dict()


def test_docx_header_only_contact_and_tables():
    import docx

    d = docx.Document()
    d.sections[0].header.paragraphs[0].text = "Priya Das | priya.das@gmail.com | +91 98765 43210"
    for line in GOOD_RESUME.splitlines()[3:]:
        d.add_paragraph(line)
    t = d.add_table(rows=2, cols=2)
    t.cell(0, 0).text = "B.Tech CSE"
    t.cell(0, 1).text = "KIIT University, 2025, CGPA 8.4 out of 10"
    buf = io.BytesIO()
    d.save(buf)
    r = compute_readiness("", file_bytes=buf.getvalue(), filename="resume.docx")
    checks = {c["id"]: c for c in r["breakdown"][0]["checks"]}
    assert checks["no_header_footer"]["passed"] is False
    assert checks["no_tables"]["passed"] is False
    assert "priya.das@gmail.com" not in r["ats_view_text"]


# ---------------------------------------------------------------------------
# Job Fit
# ---------------------------------------------------------------------------


def test_quick_requirements_must_vs_nice():
    req = quick_requirements(JOB_FRESHER)
    assert {"JavaScript", "React", "Node.js", "SQL", "MongoDB"} <= set(req["must_have"]), req
    assert {"Docker", "AWS", "Kubernetes"} <= set(req["nice_to_have"]), req
    # "About us" blurbs are ignored
    assert "Machine Learning" not in req["must_have"] + req["nice_to_have"]
    assert req["education"] == "bachelor"


def test_fit_deterministic_and_synonym_matching():
    a = score_fit(GOOD_RESUME, quick_requirements(JOB_FRESHER), JOB_FRESHER, profile={"years_experience": 0})
    b = score_fit(GOOD_RESUME, quick_requirements(JOB_FRESHER), JOB_FRESHER, profile={"years_experience": 0})
    assert _strip_time(a) == _strip_time(b)
    # Resume says ReactJS/JS/Node: synonyms must match React/JavaScript/Node.js
    assert {"React", "JavaScript", "Node.js"} <= set(a["matched_keywords"])
    missing = {m["keyword"]: m for m in a["missing_keywords"]}
    assert "Kubernetes" in missing and missing["Kubernetes"]["importance"] == "nice"
    assert "if you have" in missing["Kubernetes"]["tip"].lower() or "if you" in missing["Kubernetes"]["tip"].lower()
    assert sum(x["max"] for x in a["breakdown"]) == 100
    assert a["score"] >= 75, a


def test_fresher_vs_experienced_role():
    fresher = score_fit(GOOD_RESUME, quick_requirements(JOB_FRESHER), JOB_FRESHER, profile={"years_experience": 0})
    senior = score_fit(GOOD_RESUME, quick_requirements(JOB_SENIOR), JOB_SENIOR, profile={"years_experience": 0})
    exp_f = next(b for b in fresher["breakdown"] if b["key"] == "experience")
    exp_s = next(b for b in senior["breakdown"] if b["key"] == "experience")
    assert exp_f["score"] == 15
    assert exp_s["score"] <= 2
    assert senior["score"] < fresher["score"]
    assert any("fresher" in t.lower() for t in senior["tips"])


def test_fit_stuffing_penalty():
    stuffed = GOOD_RESUME + "\nKeywords: " + ", ".join(["React"] * 15)
    plain = score_fit(GOOD_RESUME, quick_requirements(JOB_FRESHER), JOB_FRESHER, profile={})
    bad = score_fit(stuffed, quick_requirements(JOB_FRESHER), JOB_FRESHER, profile={})
    assert any(b["key"] == "stuffing" and b["score"] < 0 for b in bad["breakdown"])
    assert bad["score"] < plain["score"]


def test_quick_fit_contract():
    assert quick_fit_score("", JOB_FRESHER) == 0
    s = quick_fit_score(GOOD_RESUME, JOB_FRESHER)
    assert isinstance(s, int) and 0 <= s <= 100
    assert s == quick_fit_score(GOOD_RESUME, JOB_FRESHER)


# ---------------------------------------------------------------------------
# Paste parsing
# ---------------------------------------------------------------------------

WHATSAPP = """[12/05/24, 10:31 AM] Ravi Placement Cell: *Urgent Hiring*
Company: Mindfire Solutions
Role: Junior Python Developer
Location: Bhubaneswar
Experience: 0-1 years
Skills: Python, Django, SQL, REST API
Apply: https://careers.example.com/jobs/123?utm_source=whatsapp
"""


def test_parse_whatsapp_text():
    f = parse_job_text(WHATSAPP)
    assert f["title"] == "Junior Python Developer"
    assert f["company"] == "Mindfire Solutions"
    assert f["location"] == "Bhubaneswar"
    assert f["apply_url"].startswith("https://careers.example.com/jobs/123")
    assert "[12/05/24" not in f["description_raw"]


def test_parse_jsonld_html():
    html = """<html><head><title>x</title><script type="application/ld+json">
    {"@context":"https://schema.org","@type":"JobPosting","title":"Data Analyst","description":"<p>We need SQL, Excel and Power BI skills. Freshers welcome. Graduates in any stream can apply.</p>",
     "hiringOrganization":{"@type":"Organization","name":"TCS"},
     "jobLocation":{"@type":"Place","address":{"addressLocality":"Bhubaneswar","addressRegion":"Odisha","addressCountry":{"@type":"Country","name":"India"}}}}
    </script></head><body>hi</body></html>"""
    f = parse_job_html(html, "https://example.com/job/1")
    assert f["title"] == "Data Analyst"
    assert f["company"] == "TCS"
    assert f["location"] == "Bhubaneswar, Odisha, India"


# ---------------------------------------------------------------------------
# API (TestClient)
# ---------------------------------------------------------------------------


def _client():
    from fastapi.testclient import TestClient

    from app.db.database import get_or_create_service_token
    from app.main import app

    c = TestClient(app)
    c.__enter__()  # run lifespan (init_db)
    c.headers["X-YSY-Service-Token"] = get_or_create_service_token()
    return c


def _insert_job(job_id: str, title: str, company: str, desc: str, exp_min=None) -> None:
    from app.db.database import get_connection

    conn = get_connection()
    try:
        conn.execute(
            """INSERT INTO jobs (id, dedupe_hash, title, company, source, apply_url, description_clean, experience_min)
               VALUES (?, ?, ?, ?, 'linkedin', 'https://example.com', ?, ?)""",
            (job_id, f"hash-{job_id}", title, company, desc, exp_min),
        )
        conn.commit()
    finally:
        conn.close()


def test_api_flow():
    import docx

    from app.harness.base import CLIInvocationResult
    from app.harness.manager import harness_manager

    c = _client()
    try:
        # No resume yet
        assert c.get("/api/ats/readiness").status_code == 409

        _insert_job("job-infy", "Full Stack Developer (Fresher)", "Infosys", JOB_FRESHER["description_clean"], 0)
        _insert_job("job-sr", "Senior Backend Engineer", "Acme", "Need 6+ years of experience with Go, Kafka, Kubernetes.", 6)

        # Upload a DOCX resume (original file kept for layout checks)
        d = docx.Document()
        for line in GOOD_RESUME.splitlines():
            d.add_paragraph(line)
        buf = io.BytesIO()
        d.save(buf)
        up = c.post("/api/profile/resume", files={"file": ("resume.docx", buf.getvalue(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")})
        assert up.status_code == 200, up.text
        assert (Path(_TMP) / "ats" / "resume_original.docx").is_file()

        r = c.get("/api/ats/readiness")
        assert r.status_code == 200, r.text
        body = r.json()
        assert set(["score", "breakdown", "tips", "ats_view_text", "resume_hash", "computed_at"]) <= set(body)
        pchecks = {x["id"]: x for x in body["breakdown"][0]["checks"]}
        assert pchecks["single_column"]["status"] == "pass"  # checked on the real DOCX
        r2 = c.post("/api/ats/readiness")
        assert r2.status_code == 200 and r2.json()["score"] == body["score"]

        # Ledger gets fit_score lazily, and can sort by it
        jobs = c.get("/api/jobs", params={"sort_by": "fit"}).json()["items"]
        by_id = {j["id"]: j for j in jobs}
        assert isinstance(by_id["job-infy"]["fit_score"], int)
        assert by_id["job-infy"]["fit_score"] > by_id["job-sr"]["fit_score"]
        assert jobs[0]["id"] == "job-infy"
        assert c.get("/api/jobs/job-infy").json()["fit_score"] == by_id["job-infy"]["fit_score"]

        fit = c.get("/api/jobs/job-infy/fit").json()
        assert fit["job_id"] == "job-infy" and fit["deep"] is False
        assert fit["score"] == by_id["job-infy"]["fit_score"]
        for k in ("breakdown", "matched_keywords", "missing_keywords", "tips", "computed_at"):
            assert k in fit
        assert c.get("/api/jobs/nope/fit").status_code == 404

        # Deep fit: LLM only extracts requirements (mocked), cached per JD
        calls = {"n": 0}
        orig = harness_manager.invoke_agent

        async def fake_invoke(agent_id, prompt, task_label, json_schema_path=None, timeout_sec=None):
            calls["n"] += 1
            assert agent_id == "vidhayak_ji"
            assert "untrusted_job_data" in prompt
            return CLIInvocationResult(ok=True, text='{"must_have": ["ReactJS", "Node", "Redux"], "nice_to_have": ["AWS"], "min_years": 0, "education": "B.Tech", "certifications": [], "title": "Full Stack Developer"}')

        harness_manager.invoke_agent = fake_invoke  # type: ignore[assignment]
        try:
            deep1 = c.post("/api/jobs/job-infy/fit").json()
            deep2 = c.post("/api/jobs/job-infy/fit").json()
        finally:
            harness_manager.invoke_agent = orig  # type: ignore[assignment]
        assert calls["n"] == 1, calls
        assert deep1["deep"] is True and deep1["score"] == deep2["score"]
        assert "React" in deep1["matched_keywords"]
        assert any(m["keyword"] == "Redux" and m["importance"] == "must" for m in deep1["missing_keywords"])
        assert c.get("/api/jobs/job-infy/fit").json()["deep"] is True

        # Deep fit with a failing LLM still answers (quick fit + warning)
        async def failing(*a, **k):
            return CLIInvocationResult(ok=False, text="", error="quota exhausted")

        harness_manager.invoke_agent = failing  # type: ignore[assignment]
        try:
            w = c.post("/api/jobs/job-sr/fit")
        finally:
            harness_manager.invoke_agent = orig  # type: ignore[assignment]
        assert w.status_code == 200 and w.json()["deep"] is False and "warning" in w.json()

        # Paste any job: WhatsApp text
        p = c.post("/api/jobs/paste", json={"text": WHATSAPP})
        assert p.status_code == 200, p.text
        pj = p.json()
        assert pj["source"] == "pasted" and pj["title"] == "Junior Python Developer"
        assert isinstance(pj["fit_score"], int) and pj["duplicate"] is False
        again = c.post("/api/jobs/paste", json={"text": WHATSAPP}).json()
        assert again["id"] == pj["id"] and again["duplicate"] is True

        # Paste: URL (fetch mocked, no network) and failing URL -> 422
        import app.api.ats_routes as ar

        async def fake_fetch(url):
            return url, """<script type="application/ld+json">{"@type":"JobPosting","title":"React Developer","description":"<p>Build fast, accessible UIs with React, Redux and TypeScript for our payments app. 0-2 years experience. Graduates in any stream are welcome to apply for this role in Bengaluru.</p>","hiringOrganization":{"name":"Zeta"}}</script>"""

        async def bad_fetch(url):
            from app.ats.paste import PasteFetchError

            raise PasteFetchError("The site returned HTTP 403. Paste the job text instead.")

        orig_fetch = ar.fetch_url
        ar.fetch_url = fake_fetch
        try:
            u = c.post("/api/jobs/paste", json={"url": "https://jobs.example.com/1"})
        finally:
            ar.fetch_url = orig_fetch
        assert u.status_code == 200, u.text
        assert u.json()["company"] == "Zeta"
        ar.fetch_url = bad_fetch
        try:
            bad = c.post("/api/jobs/paste", json={"url": "https://jobs.example.com/2"})
        finally:
            ar.fetch_url = orig_fetch
        assert bad.status_code == 422 and "paste" in bad.json()["detail"].lower()
        assert c.post("/api/jobs/paste", json={}).status_code == 422
        assert c.post("/api/jobs/paste", json={"text": "hi"}).status_code == 422

        # Resume change -> fit scores recompute
        before = c.get("/api/jobs/job-infy").json()["fit_score"]
        c.put("/api/profile", json={"resume_text": "Accountant. Skills: Tally, GST, Excel."})
        c.get("/api/jobs")
        # resume_text changed but the original DOCX still drives readiness; fit uses resume_text
        after = c.get("/api/jobs/job-infy").json()["fit_score"]
        assert after < before, (before, after)

        # PA Sir answers ATS questions deterministically (no LLM call)
        harness_manager.invoke_agent = failing  # type: ignore[assignment]
        try:
            m1 = c.post("/api/chat/send", json={"message": "What's my ATS score?"}).json()
            m2 = c.post("/api/chat/send", json={"message": "How well does my resume fit the Infosys job?"}).json()
        finally:
            harness_manager.invoke_agent = orig  # type: ignore[assignment]
        assert "ATS Readiness" in m1["agent_message"]["content"], m1
        assert "Job Fit" in m2["agent_message"]["content"] and "Infosys" in m2["agent_message"]["content"], m2
        assert any(j["id"] == "job-infy" for j in m2["cited_jobs"])
    finally:
        c.__exit__(None, None, None)


def test_tips_quote_the_resume():
    """v6.1.0: tips name the user's own bullets/skills/words instead of fixed example text."""
    resume = (
        "Asha Rao\nasha@example.com | +91 98765 43210 | Pune, Maharashtra\n"
        "Summary\nA passionate, hardworking team player.\n"
        "Experience\nDesign Intern, Foo Labs  Jun 2024 - Aug 2024\n"
        "- Designed the seller onboarding flow in Figma for the marketplace app\n"
        "- Ran usability tests with sellers and iterated on the wireframes\n"
        "Skills\nFigma, Framer\nFigma Figma Figma Figma Figma Figma Figma Figma Figma Figma\n"
        "Education\nB.Des, Communication Design - NIFT Delhi, 2024\n"
    )
    r = compute_readiness(resume, years_experience=0)
    tips = " ".join(c["tip"] for cat in r["breakdown"] for c in cat["checks"])
    assert "Designed the seller onboarding flow" in tips or "Ran usability tests" in tips
    assert "'Figma' appears" in tips
    assert "'hardworking'" in tips and "'team player'" in tips
    assert "200+ students" not in tips  # the old fixed example is gone
    edu = next(c for cat in r["breakdown"] for c in cat["checks"] if c["id"] == "education_details")
    assert edu["status"] == "pass", edu  # B.Des is recognised as a degree


def test_dashboard_summary_counts():
    c = _client()
    from app.db.database import get_connection

    conn = get_connection()
    try:
        for jid, score, status in (("dash-a", 88, "new"), ("dash-b", 60, "applied"), ("dash-c", 95, "dismissed")):
            conn.execute(
                """INSERT INTO jobs (id, dedupe_hash, title, company, source, apply_url, match_score, status)
                   VALUES (?, ?, ?, 'Acme', 'linkedin', 'https://example.com', ?, ?)""",
                (jid, f"hash-{jid}", f"Role {jid}", score, status),
            )
        conn.commit()
    finally:
        conn.close()
    r = c.get("/api/dashboard/summary")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["counts"]["strong_today"] >= 1
    assert body["counts"]["jobs_applied"] >= 1
    ids = [j["id"] for j in body["top_today"]]
    assert "dash-a" in ids and "dash-c" not in ids  # dismissed jobs never show as top matches
    assert len(ids) <= 3


if __name__ == "__main__":
    failures = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print(f"PASS {name}")
            except Exception:
                failures += 1
                import traceback

                print(f"FAIL {name}")
                traceback.print_exc()
    print(f"\n{'ALL PASSED' if not failures else f'{failures} FAILED'}")
    sys.exit(1 if failures else 0)
