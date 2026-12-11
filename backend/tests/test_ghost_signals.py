"""v7 Ghost-job signals: deterministic repost / stale / fake-fresher / evergreen checks."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

import india_testenv  # noqa: F401



class _Lazy:
    """Import app modules on first use, not at collection (test_mcp must import app.config first)."""

    def __init__(self, module: str, attr: str | None = None) -> None:
        self._module, self._attr = module, attr

    def _target(self):
        import importlib

        mod = importlib.import_module(self._module)
        return getattr(mod, self._attr) if self._attr else mod

    def __getattr__(self, name: str):
        if name.startswith("_") or name == "pytestmark":  # pytest probes such names while collecting
            raise AttributeError(name)
        return getattr(self._target(), name)

    def __call__(self, *a, **k):
        return self._target()(*a, **k)

gs = _Lazy("app.scrapers.ghost_signals")
get_connection = _Lazy("app.db.database", "get_connection")
init_db = _Lazy("app.db.database", "init_db")

FMT = "%Y-%m-%d %H:%M:%S"


def _ts(days_ago: float) -> str:
    return (datetime.now(timezone.utc) - timedelta(days=days_ago)).strftime(FMT)


def test_posting_key_ignores_url_suffix_and_city_alias() -> None:
    a = gs.posting_key("Konark Analytics Pvt. Ltd.", "Junior Data Analyst", "Bangalore, Karnataka, India")
    b = gs.posting_key("konark analytics private limited", "Junior  Data Analyst", "Bengaluru")
    c = gs.posting_key("Konark Analytics", "Junior Data Analyst", "Pune")
    assert a == b
    assert a != c
    assert gs.normalize_city("Remote, India") == "remote"
    assert gs.normalize_city("BBSR") == "bhubaneswar"


def test_clean_job_is_none() -> None:
    risk, reasons = gs.assess({"title": "Python Intern", "posted_at": _ts(2), "scraped_at": _ts(0)})
    assert risk == "none" and reasons == []


def test_repost_strong_signal() -> None:
    hist = {"rows": 4, "first_seen": _ts(50), "last_seen": _ts(0)}
    risk, reasons = gs.assess({"title": "Analyst"}, hist)
    assert risk == "likely" and "Reposted 4 times" in reasons[0]


def test_single_medium_is_maybe_two_are_likely() -> None:
    old = {"title": "Analyst", "posted_at": _ts(45), "scraped_at": _ts(0)}
    assert gs.assess(old)[0] == "maybe"
    both = dict(old, description_clean="We are always hiring talented people for our talent pool.")
    risk, reasons = gs.assess(both)
    assert risk == "likely" and len(reasons) == 2


def test_fake_fresher() -> None:
    job = {"title": "Fresher Software Engineer", "experience_min": 3}
    risk, reasons = gs.assess(job)
    assert risk == "maybe" and "fresher" in reasons[0].lower()
    assert gs.assess({"title": "Software Engineer", "experience_min": 3})[0] == "none"


def test_flooded_alone_is_not_flagged() -> None:
    assert gs.assess({"title": "Analyst", "applicants_count": 900})[0] == "none"


def test_refresh_marks_reposts_in_db() -> None:
    init_db()
    company = f"Ghostly {uuid.uuid4().hex[:6]}"
    conn = get_connection()
    try:
        for i, days in enumerate((60, 30, 1)):
            conn.execute(
                "INSERT INTO jobs (id, dedupe_hash, title, company, location, source, apply_url, scraped_at) "
                "VALUES (?, ?, 'Data Analyst', ?, 'Bhubaneswar', 'naukri', ?, ?)",
                (f"g-{company}-{i}", f"gh-{company}-{i}", company, f"https://n.example/{i}", _ts(days)),
            )
        conn.commit()
        gs.refresh_for_jobs(conn, [f"g-{company}-2"])
        rows = conn.execute("SELECT ghost_risk FROM jobs WHERE company = ?", (company,)).fetchall()
        assert {r["ghost_risk"] for r in rows} == {"likely"}
        # Idempotent
        gs.refresh_for_jobs(conn, [f"g-{company}-2"])
    finally:
        conn.close()


def test_jobs_api_ghost_filter() -> None:
    client, headers = india_testenv.client_and_token()
    r = client.get("/api/jobs?ghost=hide_likely&limit=500", headers=headers)
    assert r.status_code == 200
    assert all(j["ghost_risk"] != "likely" for j in r.json()["items"])
    r = client.get("/api/jobs?ghost=flagged&limit=500", headers=headers)
    assert all(j["ghost_risk"] in ("maybe", "likely") for j in r.json()["items"])
