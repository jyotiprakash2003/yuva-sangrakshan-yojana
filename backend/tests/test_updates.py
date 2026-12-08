"""v6.1.0 in-app updates. The network is always mocked (httpx.MockTransport)."""

from __future__ import annotations

import hashlib
import json
import os
import sys
import tempfile
import time
from pathlib import Path

os.environ.setdefault("YSY_DATA_DIR", tempfile.mkdtemp(prefix="ysy-upd-test-"))
os.environ.setdefault("YSY_SMOKE_TEST", "1")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import httpx  # noqa: E402
import pytest  # noqa: E402

from app.db.database import init_db, set_setting  # noqa: E402
from app.updates import service as svc  # noqa: E402

PAYLOAD = b"MZ fake installer bytes " * 1000
SHA = hashlib.sha256(PAYLOAD).hexdigest()
SETUP_URL = svc.DOWNLOAD_PREFIX + "v9.9.9/YuvaSangrakshanYojana-Setup-v9.9.9.exe"


def _manifest(version: str = "9.9.9", **kw) -> dict:
    m = {
        "version": version,
        "released_at": "2026-12-10",
        "notes_url": "https://github.com/x/releases/tag/v" + version,
        "highlights": ["Update YSY from inside the app"],
        "min_supported_version": "6.0.0",
        "windows": {"setup_url": SETUP_URL, "setup_sha256": SHA, "setup_size": len(PAYLOAD)},
        "mac": {
            "version": "6.1.0",
            "arm64_url": svc.DOWNLOAD_PREFIX + "v6.1.0/a.dmg",
            "x64_url": svc.DOWNLOAD_PREFIX + "v6.1.0/x.dmg",
            "download_page": "https://example.com/#download",
        },
    }
    m.update(kw)
    return m


@pytest.fixture(autouse=True)
def _fresh_settings(monkeypatch):
    init_db()
    for key in ("update_latest_json", "update_last_checked_at", "update_skipped_version", "update_pending_version",
                "update_pending_at", "update_just_installed", "update_failed_version", "update_notified_version",
                "update_check_enabled", "update_last_error"):
        set_setting(key, "")
    monkeypatch.delenv("YSY_UPDATE_MANIFEST_URL", raising=False)
    svc._download.update(state="idle", version="", downloaded=0, total=0, error="")
    yield
    svc.set_quit_handler(None)


def _transport(manifest: dict, calls: list | None = None, payload: bytes = PAYLOAD):
    def handler(request: httpx.Request) -> httpx.Response:
        if calls is not None:
            calls.append(str(request.url))
        if request.url.path.endswith("latest.json"):
            return httpx.Response(200, json=manifest)
        return httpx.Response(200, content=payload)

    return httpx.MockTransport(handler)


def test_version_compare():
    assert svc.parse_version("6.0.1") == (6, 0, 1)
    assert svc.parse_version("v6.1.1-test") == (6, 1, 1)
    assert svc.parse_version("junk") is None
    assert svc.is_newer("6.1.0", "6.0.1") and svc.is_newer("6.10.0", "6.9.9")
    assert not svc.is_newer("6.0.1", "6.0.1") and not svc.is_newer("junk", "6.0.1")


def test_build_result_windows_and_mandatory():
    r = svc.build_result(_manifest(), current="6.1.0", plat="windows", mode="in_app")
    assert r["available"] and r["latest"] == "9.9.9" and r["install_mode"] == "in_app"
    assert r["download_url"] == SETUP_URL and r["size"] == len(PAYLOAD)
    assert not r["mandatory"]
    old = svc.build_result(_manifest(), current="5.0.0", plat="windows", mode="in_app")
    assert old["mandatory"]


def test_mac_compares_against_mac_version():
    # Windows is on 9.9.9 but the DMGs are only 6.1.0: a Mac on 6.1.0 is up to date
    r = svc.build_result(_manifest(), current="6.1.0", plat="mac", machine="arm64")
    assert not r["available"] and r["install_mode"] == "link"
    r = svc.build_result(_manifest(), current="6.0.0", plat="mac", machine="arm64")
    assert r["available"] and r["download_url"].endswith("a.dmg")
    r = svc.build_result(_manifest(), current="6.0.0", plat="mac", machine="x86_64")
    assert r["download_url"].endswith("x.dmg")


def test_bad_windows_url_or_sha_falls_back_to_link():
    m = _manifest(windows={"setup_url": "https://evil.example/Setup.exe", "setup_sha256": SHA, "setup_size": 1})
    assert svc.build_result(m, current="6.1.0", plat="windows", mode="in_app")["install_mode"] == "link"
    m = _manifest(windows={"setup_url": SETUP_URL, "setup_sha256": "nothex", "setup_size": 1})
    assert svc.build_result(m, current="6.1.0", plat="windows", mode="in_app")["install_mode"] == "link"


def test_install_mode_rules(tmp_path):
    installed = tmp_path / "installed"
    installed.mkdir()
    (installed / "unins000.exe").write_bytes(b"x")
    portable = tmp_path / "portable"
    portable.mkdir()
    assert svc.install_mode(str(installed / "YSY.exe"), frozen=True, plat="win32") == "in_app"
    assert svc.install_mode(str(portable / "YSY.exe"), frozen=True, plat="win32") == "link"
    assert svc.install_mode(str(installed / "YSY.exe"), frozen=False, plat="win32") == "link"
    assert svc.install_mode(str(installed / "YSY.exe"), frozen=True, plat="darwin") == "link"


def test_check_throttles_to_12h():
    calls: list[str] = []
    t = _transport(_manifest(), calls)
    now = time.time()
    r = svc.check_for_update(transport=t, now=now)
    assert r["latest"] == "9.9.9" and r["available"] and len(calls) == 1
    svc.check_for_update(transport=t, now=now + 3600)
    assert len(calls) == 1
    svc.check_for_update(transport=t, now=now + svc.CHECK_INTERVAL_S + 1)
    assert len(calls) == 2
    svc.check_for_update(force=True, transport=t, now=now + svc.CHECK_INTERVAL_S + 2)
    assert len(calls) == 3


def test_check_sends_no_user_data():
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=_manifest())

    svc.check_for_update(force=True, transport=httpx.MockTransport(handler))
    req = seen[0]
    assert req.method == "GET" and not req.url.query and req.content == b""
    assert req.headers["user-agent"].startswith("YSY-Desktop/")
    assert "cookie" not in req.headers and "authorization" not in req.headers


def test_check_network_error_never_raises():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("offline")

    r = svc.check_for_update(force=True, transport=httpx.MockTransport(handler))
    assert r["available"] is False and r["error"]


def test_falls_back_to_github_when_website_fails():
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(str(request.url))
        if "vercel.app" in str(request.url):
            return httpx.Response(500)
        return httpx.Response(200, json=_manifest())

    r = svc.check_for_update(force=True, transport=httpx.MockTransport(handler))
    assert r["latest"] == "9.9.9" and len(calls) == 2 and "github.com" in calls[1]


def test_skip_and_mandatory():
    set_setting("update_latest_json", json.dumps(_manifest()))
    assert svc.skip_version("9.9.9")["ok"]
    assert svc.get_status()["skipped"] is True
    set_setting("update_latest_json", json.dumps(_manifest(min_supported_version="9.0.0")))
    assert svc.skip_version("9.9.9") == {"ok": False, "reason": "mandatory"}
    assert svc.get_status()["skipped"] is False


def test_notify_once_per_version(monkeypatch):
    sent: list[str] = []
    import app.platform.notify as notify_mod

    monkeypatch.setattr(notify_mod, "notify", lambda title, body: sent.append(body) or True)
    r = svc.build_result(_manifest(), current="6.1.0", plat="windows", mode="link")
    assert svc.maybe_notify(r) and not svc.maybe_notify(r)
    assert len(sent) == 1 and "9.9.9" in sent[0]


def test_download_rejects_foreign_url(tmp_path):
    with pytest.raises(ValueError):
        svc.download_file("https://evil.example/Setup.exe", tmp_path / "s.exe", SHA, len(PAYLOAD),
                          transport=_transport(_manifest()))


def test_download_verifies_and_renames(tmp_path):
    dest = tmp_path / "s.exe"
    seen: list[int] = []
    svc.download_file(SETUP_URL, dest, SHA, len(PAYLOAD), progress=lambda d, t: seen.append(d),
                      transport=_transport(_manifest()))
    assert dest.read_bytes() == PAYLOAD and seen[-1] == len(PAYLOAD)
    assert not dest.with_name("s.exe.part").exists()


def test_sha_mismatch_deletes_file(tmp_path):
    dest = tmp_path / "s.exe"
    with pytest.raises(ValueError, match="SHA-256"):
        svc.download_file(SETUP_URL, dest, SHA, len(PAYLOAD), transport=_transport(_manifest(), payload=b"X" * len(PAYLOAD)))
    assert not dest.exists() and not dest.with_name("s.exe.part").exists()


def test_size_mismatch_deletes_file(tmp_path):
    dest = tmp_path / "s.exe"
    with pytest.raises(ValueError, match="Size"):
        svc.download_file(SETUP_URL, dest, SHA, len(PAYLOAD), transport=_transport(_manifest(), payload=PAYLOAD[:-5]))
    assert not dest.exists() and not dest.with_name("s.exe.part").exists()


def test_start_download_end_to_end(monkeypatch):
    monkeypatch.setattr(svc, "install_mode", lambda *a, **k: "in_app")
    set_setting("update_latest_json", json.dumps(_manifest()))
    assert svc.start_download(transport=_transport(_manifest()))["ok"]
    svc._download_thread.join(timeout=10)
    status = svc.get_status()
    assert status["state"] == "ready", status
    assert svc._installer_path("9.9.9").read_bytes() == PAYLOAD


def _ready_installer(monkeypatch) -> None:
    monkeypatch.setattr(svc, "install_mode", lambda *a, **k: "in_app")
    set_setting("update_latest_json", json.dumps(_manifest()))
    path = svc._installer_path("9.9.9")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(PAYLOAD)


def test_install_refuses_while_hunt_running(monkeypatch):
    _ready_installer(monkeypatch)
    svc.set_quit_handler(lambda: None)
    monkeypatch.setattr(svc, "hunt_running", lambda: True)
    launched: list = []
    r = svc.install_update(popen=lambda *a, **k: launched.append(a))
    assert r == {"ok": False, "reason": "hunt_running"} and launched == []


def test_install_launches_silent_setup_and_quits(monkeypatch):
    _ready_installer(monkeypatch)
    monkeypatch.setattr(svc, "hunt_running", lambda: False)
    quit_calls: list[int] = []
    svc.set_quit_handler(lambda: quit_calls.append(1))
    launched: list = []
    r = svc.install_update(popen=lambda cmd, **k: launched.append(cmd), quit_delay=0.01)
    assert r["ok"] and r["version"] == "9.9.9"
    cmd = launched[0]
    assert cmd[0].endswith("Setup-v9.9.9.exe")
    for flag in ("/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/RESTARTAFTERUPDATE=1"):
        assert flag in cmd
    deadline = time.time() + 2
    while not quit_calls and time.time() < deadline:
        time.sleep(0.01)
    assert quit_calls == [1]
    from app.db.database import get_setting

    assert get_setting("update_pending_version") == "9.9.9"


def test_install_refuses_tampered_installer(monkeypatch):
    _ready_installer(monkeypatch)
    svc._installer_path("9.9.9").write_bytes(b"tampered")
    monkeypatch.setattr(svc, "hunt_running", lambda: False)
    svc.set_quit_handler(lambda: None)
    launched: list = []
    assert svc.install_update(popen=lambda *a, **k: launched.append(a))["reason"] == "not_downloaded"
    assert launched == []


def test_cleanup_success(monkeypatch):
    path = svc._installer_path(svc.APP_VERSION)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"x")
    set_setting("update_pending_version", svc.APP_VERSION)
    set_setting("update_pending_at", str(time.time()))
    assert svc.cleanup_after_update()["result"] == "installed"
    assert not path.exists()
    from app.db.database import get_setting

    assert get_setting("update_just_installed") == svc.APP_VERSION
    assert get_setting("update_pending_version") == ""


def test_cleanup_failure_after_timeout():
    set_setting("update_pending_version", "99.0.0")
    set_setting("update_pending_at", str(time.time()))
    assert svc.cleanup_after_update()["result"] == "in_progress"
    assert svc.pending_update_recent()
    later = time.time() + svc.PENDING_TIMEOUT_S + 5
    assert svc.cleanup_after_update(now=later)["result"] == "failed"
    from app.db.database import get_setting

    assert get_setting("update_failed_version") == "99.0.0"
    assert not svc.pending_update_recent()


def test_update_api_routes(monkeypatch):
    from fastapi.testclient import TestClient

    from app.db.database import get_or_create_service_token
    from app.main import app

    set_setting("update_latest_json", json.dumps(_manifest()))
    set_setting("update_last_checked_at", str(time.time()))
    with TestClient(app) as c:
        assert c.get("/api/update/status").status_code == 401
        c.headers["X-YSY-Service-Token"] = get_or_create_service_token()
        body = c.get("/api/update/status").json()
        assert body["available"] and body["latest"] == "9.9.9" and body["state"] == "available"
        # dev run: link mode, so download/install are refused
        assert c.post("/api/update/download").status_code == 409
        assert c.post("/api/update/install").status_code == 409
        assert c.put("/api/update/settings", json={"check_enabled": False}).json()["check_enabled"] is False
        assert c.post("/api/update/skip", json={"version": "9.9.9"}).json() == {"ok": True}
        assert c.post("/api/update/whats-new/seen").json() == {"ok": True}
