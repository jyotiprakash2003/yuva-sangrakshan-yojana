"""v7 Applications register (File Movement): stages, check-ins, auto-ghost, stats, migration, API."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

import pytest

import india_testenv  # noqa: F401  (isolated YSY_DATA_DIR, must come before app imports)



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

service = _Lazy("app.applications.service")
get_connection = _Lazy("app.db.database", "get_connection")
init_db = _Lazy("app.db.database", "init_db")

FMT = "%Y-%m-%d %H:%M:%S"


def _err():
    return service.ApplicationError


def _notfound():
    return service.NotFound


def _ts(days_ago: float) -> str:
    return (datetime.now(timezone.utc) - timedelta(days=days_ago)).strftime(FMT)


def _job(title: str = "Junior Data Analyst", company: str = "Konark Analytics", status: str = "saved", **extra) -> str:
    init_db()
    jid = f"job-{uuid.uuid4().hex[:10]}"
    conn = get_connection()
    try:
        conn.execute(
            "INSERT INTO jobs (id, dedupe_hash, title, company, location, source, apply_url, status, fit_score, scraped_at) "
            "VALUES (?, ?, ?, ?, 'Bhubaneswar', 'linkedin', 'https://example.com/x', ?, ?, ?)",
            (jid, f"h-{jid}", title, company, status, extra.get("fit_score", 70), extra.get("scraped_at", _ts(0))),
        )
        conn.commit()
    finally:
        conn.close()
    return jid


def _set_event_time(job_id: str, stage: str, days_ago: float) -> None:
    conn = get_connection()
    try:
        conn.execute(
            "UPDATE application_events SET occurred_at = ? WHERE job_id = ? AND stage = ?", (_ts(days_ago), job_id, stage)
        )
        from app.applications.service import _reschedule

        _reschedule(conn, job_id)
        conn.commit()
    finally:
        conn.close()


def test_record_applied_opens_file_and_freezes_fit() -> None:
    jid = _job(fit_score=81)
    app = service.record_stage(jid, "applied")
    assert app["stage"] == "applied" and app["desk"] == "applied"
    assert app["fit_score_at_apply"] == 81
    assert app["checkin_due"] is False
    assert app["next_checkin_at"] is not None
    conn = get_connection()
    try:
        assert conn.execute("SELECT status FROM jobs WHERE id = ?", (jid,)).fetchone()["status"] == "applied"
    finally:
        conn.close()


def test_later_stage_without_applied_adds_implicit_applied() -> None:
    jid = _job()
    app = service.record_stage(jid, "interview")
    stages = [e["stage"] for e in app["events"]]
    assert stages == ["applied", "interview"]
    assert app["events"][0]["source"] == "auto"
    assert app["desk"] == "interview"


def test_reapplying_only_moves_the_date() -> None:
    jid = _job()
    service.record_stage(jid, "applied")
    app = service.record_stage(jid, "applied", occurred_at=(datetime.now() - timedelta(days=3)).strftime("%Y-%m-%d"))
    assert [e["stage"] for e in app["events"]] == ["applied"]
    assert app["days_since_applied"] in (2, 3)


def test_future_date_and_unknown_stage_rejected() -> None:
    jid = _job()
    with pytest.raises(_err()):
        service.record_stage(jid, "applied", occurred_at=(datetime.now() + timedelta(days=4)).strftime("%Y-%m-%d"))
    with pytest.raises(_err()):
        service.record_stage(jid, "hired")
    with pytest.raises(_notfound()):
        service.record_stage("job-missing", "applied")


def test_checkin_schedule_7_14_30_then_ghosted() -> None:
    jid = _job()
    service.record_stage(jid, "applied")
    _set_event_time(jid, "applied", 8)
    due = {c["job_id"]: c for c in service.due_checkins()}
    assert jid in due and "reply" in due[jid]["question"]

    app = service.answer_checkin(jid, "not_yet")  # step 1 -> day 14 (6 days from now)
    assert app["checkin_due"] is False
    _set_event_time(jid, "applied", 15)
    assert jid in {c["job_id"] for c in service.due_checkins()}
    service.answer_checkin(jid, "not_yet")  # step 2 -> day 30
    _set_event_time(jid, "applied", 31)
    assert jid in {c["job_id"] for c in service.due_checkins()}
    app = service.answer_checkin(jid, "not_yet")  # third "not yet": filed as ghosted
    assert app["stage"] == "ghosted" and app["desk"] == "closed"
    assert jid not in {c["job_id"] for c in service.due_checkins()}


def test_checkin_answer_records_stage_and_reschedules() -> None:
    jid = _job()
    service.record_stage(jid, "applied")
    _set_event_time(jid, "applied", 8)
    app = service.answer_checkin(jid, "replied")
    assert app["stage"] == "replied"
    assert app["checkin_due"] is False and app["next_checkin_at"]  # asks again ~10 days later
    app = service.answer_checkin(jid, "offer")
    assert app["stage"] == "offer" and app["next_checkin_at"] is None


def test_auto_ghost_only_after_ignored_30_day_checkin() -> None:
    jid = _job()
    service.record_stage(jid, "applied")
    _set_event_time(jid, "applied", 20)
    assert service.auto_ghost() == 0 or service.get_application(jid)["stage"] == "applied"
    assert service.get_application(jid)["stage"] == "applied"
    _set_event_time(jid, "applied", 40)  # day-7 check-in due 33 days ago, never answered
    service.auto_ghost()
    app = service.get_application(jid)
    assert app["stage"] == "ghosted" and app["events"][-1]["source"] == "auto"


def test_undo_event() -> None:
    jid = _job()
    service.record_stage(jid, "applied")
    app = service.record_stage(jid, "rejected")
    assert app["stage"] == "rejected"
    app = service.delete_event(app["events"][-1]["id"])
    assert app["stage"] == "applied" and app["next_checkin_at"]
    assert service.delete_event(app["events"][-1]["id"]) is None  # file closed
    assert service.get_application(jid) is None


def test_status_hook_opens_and_misclick_closes() -> None:
    jid = _job()
    conn = get_connection()
    try:
        conn.execute("UPDATE jobs SET status = 'applied' WHERE id = ?", (jid,))
        service.on_job_status_change(conn, jid, "saved", "applied")
        assert service.current_stage(conn, jid) == "applied"
        conn.execute("UPDATE jobs SET status = 'saved' WHERE id = ?", (jid,))
        service.on_job_status_change(conn, jid, "applied", "saved")
        assert service.current_stage(conn, jid) is None
        # Once something happened, un-applying keeps the history.
        conn.execute("UPDATE jobs SET status = 'applied' WHERE id = ?", (jid,))
        service.on_job_status_change(conn, jid, "saved", "applied")
        service.record_stage_conn(conn, jid, "replied")
        conn.commit()
        service.on_job_status_change(conn, jid, "applied", "saved")
        assert service.current_stage(conn, jid) == "replied"
    finally:
        conn.close()


def test_stats_and_channels() -> None:
    conn = get_connection()
    try:
        conn.execute("DELETE FROM application_events")
        conn.execute("DELETE FROM application_meta")
        conn.commit()
    finally:
        conn.close()
    ids = [_job(title=f"Role {i}") for i in range(6)]
    for i, jid in enumerate(ids):
        service.record_stage(jid, "applied")
        _set_event_time(jid, "applied", 12)
        service.update_meta(jid, applied_via="company_site" if i < 3 else "linkedin_easy")
    service.record_stage(ids[0], "replied")
    service.record_stage(ids[1], "interview")
    service.record_stage(ids[3], "rejected")
    s = service.stats()
    assert s["applied_total"] == 6
    assert s["replied"] == 3 and s["interviews"] == 1
    assert s["reply_rate"] == 0.5
    assert s["median_days_to_reply"] == 12
    assert s["by_channel"]["company_site"] == {"applied": 3, "replied": 2}
    assert s["best_channel"] == "company_site"
    assert s["by_desk"]["closed"] == 1


def test_update_meta_validates() -> None:
    jid = _job()
    with pytest.raises(_notfound()):
        service.update_meta(jid, applied_via="naukri")
    service.record_stage(jid, "applied")
    with pytest.raises(_err()):
        service.update_meta(jid, applied_via="pigeon")
    with pytest.raises(_err()):
        service.update_meta(jid, resume_version_id="tr-not-mine")
    assert service.update_meta(jid, applied_via="naukri")["applied_via"] == "naukri"


def test_migration_opens_files_for_old_applied_jobs_once() -> None:
    jid = _job(status="applied")
    conn = get_connection()
    try:
        conn.execute("DELETE FROM app_settings WHERE key = 'applications_migrated_v1'")
        conn.execute("DELETE FROM application_events WHERE job_id = ?", (jid,))
        n = service.migrate_existing_applied(conn)
        assert n >= 1
        assert service.migrate_existing_applied(conn) == 0
        conn.commit()
    finally:
        conn.close()
    app = service.get_application(jid)
    assert app["stage"] == "applied" and app["checkin_due"] is True  # asked once, not ghosted unasked


def test_follow_up_falls_back_to_template(monkeypatch) -> None:
    import asyncio

    from app.harness import manager as mgr

    async def boom(*_a, **_k):
        raise RuntimeError("no AI configured")

    monkeypatch.setattr(mgr.harness_manager, "invoke_agent", boom)
    jid = _job(company="Odisha Tech")
    service.record_stage(jid, "applied")
    draft = asyncio.run(service.generate_follow_up(jid))
    assert draft["used_ai"] is False and "Odisha Tech" in draft["body"]
    assert service.get_application(jid)["follow_up"]["subject"]


def test_api_flow_and_dashboard() -> None:
    client, headers = india_testenv.client_and_token()
    jid = _job()
    r = client.patch(f"/api/jobs/{jid}", json={"status": "applied"}, headers=headers)
    assert r.status_code == 200
    r = client.get(f"/api/applications/{jid}", headers=headers)
    assert r.json()["application"]["stage"] == "applied"
    r = client.post(f"/api/applications/{jid}/events", json={"stage": "interview"}, headers=headers)
    assert r.status_code == 200 and r.json()["application"]["desk"] == "interview"
    r = client.post(f"/api/applications/{jid}/events", json={"stage": "hired"}, headers=headers)
    assert r.status_code == 422
    r = client.post("/api/applications/job-nope/events", json={"stage": "applied"}, headers=headers)
    assert r.status_code == 404
    r = client.get("/api/applications?desk=interview", headers=headers)
    assert jid in {a["job_id"] for a in r.json()["items"]}
    assert client.get("/api/applications/stats", headers=headers).status_code == 200
    assert client.get("/api/applications/checkins", headers=headers).status_code == 200
    summary = client.get("/api/dashboard/summary", headers=headers).json()
    assert "gazette" in summary and "checkins_due" in summary["counts"]
    assert client.get("/api/applications", headers={}).status_code == 401
