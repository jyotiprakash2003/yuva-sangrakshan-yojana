"""v6 MCP tests: real stdio MCP server <-> real uvicorn YSY backend on a random port.

Uses a throwaway data dir and temp MCP-client config files; never touches real configs,
never calls an LLM, never scrapes. Run with pytest, or directly:
    cd backend && python tests/test_mcp.py
"""

from __future__ import annotations

import asyncio
import atexit
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

_TMP = Path(tempfile.mkdtemp(prefix="ysy-mcp-test-"))
_DATA = _TMP / "data"
os.environ["YSY_DATA_DIR"] = str(_DATA)
os.environ["YSY_SMOKE_TEST"] = "1"
os.environ.pop("YSY_PORT", None)
os.environ.pop("YSY_BASE_URL", None)
# Never point at the user's real MCP client configs.
os.environ["YSY_MCP_CLAUDE_CODE_CONFIG"] = str(_TMP / "claude" / ".claude.json")
os.environ["YSY_MCP_ANTIGRAVITY_CONFIG"] = str(_TMP / "gemini" / "config" / "mcp_config.json")
os.environ["YSY_MCP_CLAUDE_DESKTOP_CONFIG"] = str(_TMP / "ClaudeDesktop" / "claude_desktop_config.json")

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import httpx  # noqa: E402
from mcp import Client, StdioServerParameters  # noqa: E402

from app import mcp_clients  # noqa: E402
from app.config import DATA_DIR  # noqa: E402
from app.db.database import get_connection, get_or_create_service_token, init_db, set_setting  # noqa: E402
from app.mcp_runtime import clear_runtime_file, read_runtime_file, write_runtime_file  # noqa: E402

assert DATA_DIR == _DATA, "YSY_DATA_DIR must be set before app.config is imported"

_STATE: dict = {}


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _seed() -> None:
    init_db()
    set_setting("auto_hunt_enabled", "false")  # the in-app scheduler must never start a real hunt
    conn = get_connection()
    try:
        conn.execute(
            """UPDATE user_profile SET full_name = 'Asha Test', target_roles_json = '["Python Developer"]',
               core_skills_json = '["python","sql","fastapi"]', preferred_locations_json = '["Bhubaneswar"]',
               resume_text = 'Asha Test - Python developer. Skills: Python, SQL, FastAPI. Built a hostel app.'
               WHERE id = 1"""
        )
        jobs = [
            ("job-1", "Python Developer", "Infosys", "Bhubaneswar, Odisha", "Onsite", 82, "new"),
            ("job-2", "Data Analyst Intern", "Mindfire Solutions", "Bhubaneswar", "Hybrid", 64, "saved"),
            ("job-3", "Java Backend Engineer", "TCS", "Pune", "Onsite", 41, "applied"),
            ("job-4", "Frontend Developer", "Remote Startup", "India", "Remote", 55, "new"),
        ]
        for jid, title, company, loc, mode, score, status in jobs:
            conn.execute(
                """INSERT OR IGNORE INTO jobs (id, dedupe_hash, title, company, location, work_mode, source, apply_url,
                   description_clean, core_skills_json, match_score, match_summary, status)
                   VALUES (?, ?, ?, ?, ?, ?, 'linkedin', ?, ?, '["python","sql"]', ?, ?, ?)""",
                (jid, f"hash-{jid}", title, company, loc, mode, f"https://example.invalid/{jid}",
                 f"We need a {title} with Python and SQL.", score, f"Good match for {title}", status),
            )
        conn.execute(
            """INSERT OR IGNORE INTO tailored_resumes (id, job_id, tailored_summary, tailored_resume_markdown)
               VALUES ('tr-1', 'job-1', 'Hand-edited summary', '# Asha\nMY HAND EDITS')"""
        )
        conn.execute(
            """INSERT OR IGNORE INTO hunt_runs (id, status, current_step, jobs_found, jobs_new, finished_at)
               VALUES ('run-1', 'completed', 'done', 12, 4, datetime('now'))"""
        )
        conn.commit()
    finally:
        conn.close()


def _start_backend() -> None:
    if _STATE.get("server"):
        return
    _seed()
    import uvicorn

    from app.main import app as fastapi_app

    port = _free_port()
    server = uvicorn.Server(uvicorn.Config(fastapi_app, host="127.0.0.1", port=port, log_config=None, access_log=False))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.time() + 30
    while time.time() < deadline:
        try:
            if httpx.get(f"http://127.0.0.1:{port}/api/health", timeout=1).status_code == 200:
                break
        except Exception:
            time.sleep(0.2)
    else:
        raise RuntimeError("YSY backend did not start")
    write_runtime_file(port)  # what the desktop launcher does after startup
    _STATE.update(server=server, thread=thread, port=port, token=get_or_create_service_token())


def _stop_backend() -> None:
    server = _STATE.pop("server", None)
    if server is not None:
        server.should_exit = True
        _STATE["thread"].join(timeout=10)
    clear_runtime_file()


def _cleanup() -> None:
    _stop_backend()
    shutil.rmtree(_TMP, ignore_errors=True)


atexit.register(_cleanup)


def _api(method: str, path: str, **kw):
    return httpx.request(
        method, f"http://127.0.0.1:{_STATE['port']}{path}",
        headers={"X-YSY-Service-Token": _STATE["token"]}, timeout=30, **kw,
    )


def _mcp_params() -> StdioServerParameters:
    return StdioServerParameters(
        command=sys.executable,
        args=["-m", "app.mcp_server"],
        env={"PYTHONPATH": str(BACKEND_DIR), "YSY_DATA_DIR": str(_DATA), "PYTHONUTF8": "1"},
        cwd=str(_TMP),
    )


async def _with_client(fn):
    async with Client(_mcp_params(), read_timeout_seconds=60) as client:
        return await fn(client)


def _call(client_fn):
    return asyncio.run(_with_client(client_fn))


def _text(result) -> str:
    return result.content[0].text


# ---------------------------------------------------------------------------
# Live tests (stdio MCP server -> running backend)
# ---------------------------------------------------------------------------


def test_runtime_file_points_at_backend() -> None:
    _start_backend()
    rt = read_runtime_file()
    assert rt and rt["port"] == _STATE["port"] and rt["pid"] == os.getpid()


def test_stdio_lists_tools_resources_prompts() -> None:
    _start_backend()

    async def go(c):
        tools = {t.name: t for t in (await c.list_tools()).tools}
        resources = sorted(str(r.uri) for r in (await c.list_resources()).resources)
        prompts = sorted(p.name for p in (await c.list_prompts()).prompts)
        return tools, resources, prompts

    tools, resources, prompts = _call(go)
    expected_read = {"search_jobs", "get_job", "list_applications", "get_profile", "get_hunt_status",
                     "get_ats_readiness", "get_job_fit"}
    expected_write = {"update_application_status", "tailor_resume", "deep_job_fit", "paste_job", "start_hunt", "stop_hunt",
                      "record_outcome"}
    assert expected_read | expected_write <= set(tools)
    for name in expected_read:
        assert tools[name].annotations.read_only_hint is True, name
    for name in expected_write:
        assert tools[name].annotations.read_only_hint is False, name
    assert resources == ["ysy://jobs/top", "ysy://profile", "ysy://resume"]
    assert prompts == ["interview_prep", "weekly_summary"]


def test_read_tools_live() -> None:
    _start_backend()

    async def go(c):
        out = {}
        out["search"] = json.loads(_text(await c.call_tool("search_jobs", {"query": "python"})))
        out["loc"] = json.loads(_text(await c.call_tool("search_jobs", {"location": "bhubaneswar", "min_fit": 60})))
        out["job"] = json.loads(_text(await c.call_tool("get_job", {"job_id": "job-1"})))
        out["missing"] = await c.call_tool("get_job", {"job_id": "nope"})
        out["apps"] = json.loads(_text(await c.call_tool("list_applications", {})))
        out["profile"] = json.loads(_text(await c.call_tool("get_profile", {})))
        out["hunt"] = json.loads(_text(await c.call_tool("get_hunt_status", {})))
        out["ats"] = await c.call_tool("get_ats_readiness", {})
        out["fit"] = await c.call_tool("get_job_fit", {"job_id": "job-1"})
        out["resume"] = await c.read_resource("ysy://resume")
        out["top"] = await c.read_resource("ysy://jobs/top")
        out["prompt"] = await c.get_prompt("interview_prep", {"company": "Infosys"})
        out["weekly"] = await c.get_prompt("weekly_summary", {})
        return out

    o = _call(go)
    assert o["search"]["source"] == "live"
    assert [j["id"] for j in o["search"]["jobs"]][0] == "job-1"
    assert {j["id"] for j in o["loc"]["jobs"]} == {"job-1", "job-2"}
    assert o["job"]["company"] == "Infosys" and "Python and SQL" in o["job"]["description"]
    assert o["job"]["tailored_resume"]["tailored_summary"] == "Hand-edited summary"
    assert o["missing"].is_error and "not found" in _text(o["missing"]).lower()
    assert o["apps"]["applied"]["count"] == 1 and o["apps"]["saved"]["count"] == 1
    assert o["profile"]["full_name"] == "Asha Test" and "FastAPI" in o["profile"]["resume_text"]
    assert o["hunt"]["running"] is False and o["hunt"]["recent_runs"][0]["jobs_found"] == 12
    assert o["hunt"]["app_running"] is True
    # ATS endpoints are built by another worker: either real data, or the friendly 404 message.
    for res in (o["ats"], o["fit"]):
        if res.is_error:
            assert "doesn't support ATS yet" in _text(res), _text(res)
        else:
            assert "score" in json.loads(_text(res))
    assert "FastAPI" in o["resume"].contents[0].text
    assert json.loads(o["top"].contents[0].text)[0]["id"] == "job-1"
    assert "Infosys" in o["prompt"].messages[0].content.text
    assert "weekly" in o["weekly"].messages[0].content.text.lower()


def test_write_tools_gated_by_setting() -> None:
    _start_backend()
    assert _api("PUT", "/api/mcp/settings", json={"write_enabled": False}).status_code == 200

    async def blocked(c):
        return await c.call_tool("update_application_status", {"job_id": "job-4", "status": "saved"})

    res = _call(blocked)
    assert res.is_error and "Allow changes" in _text(res)

    assert _api("PUT", "/api/mcp/settings", json={"write_enabled": True}).json() == {"write_enabled": True}
    try:
        async def allowed(c):
            upd = await c.call_tool("update_application_status", {"job_id": "job-4", "status": "saved"})
            tailor = await c.call_tool("tailor_resume", {"job_id": "job-1"})
            empty_paste = await c.call_tool("paste_job", {})
            return upd, tailor, empty_paste

        upd, tailor, empty_paste = _call(allowed)
        assert not upd.is_error, _text(upd)
        assert json.loads(_text(upd))["job"]["status"] == "saved"
        assert _api("GET", "/api/jobs/job-4").json()["status"] == "saved"
        # An existing (possibly hand-edited) tailored resume is never silently replaced.
        t = json.loads(_text(tailor))
        assert t["status"] == "kept_existing" and "MY HAND EDITS" in t["tailored_resume"]["tailored_resume_markdown"]
        assert _api("GET", "/api/jobs/job-1/tailor-resume").json()["tailored_resume_markdown"].endswith("MY HAND EDITS")
        assert empty_paste.is_error
    finally:
        _api("PUT", "/api/mcp/settings", json={"write_enabled": False})


def test_mcp_status_and_connect_endpoints() -> None:
    _start_backend()
    st = _api("GET", "/api/mcp/status").json()
    assert st["write_enabled"] is False and st["server_name"] == "ysy"
    assert st["launch"]["args"] == ["-m", "app.mcp_server"]
    assert '"mcpServers"' in st["desktop_snippet"]
    assert st["clients"]["antigravity"]["connected"] is False

    cfg = Path(os.environ["YSY_MCP_ANTIGRAVITY_CONFIG"])
    cfg.parent.mkdir(parents=True, exist_ok=True)
    cfg.write_text(json.dumps({"mcpServers": {"other": {"command": "x"}}, "keep": 1}), encoding="utf-8")
    r = _api("POST", "/api/mcp/connect/antigravity")
    assert r.status_code == 200, r.text
    assert r.json()["status"]["clients"]["antigravity"]["connected"] is True
    data = json.loads(cfg.read_text(encoding="utf-8"))
    assert data["keep"] == 1 and data["mcpServers"]["other"] == {"command": "x"} and "ysy" in data["mcpServers"]
    r = _api("POST", "/api/mcp/disconnect/antigravity")
    assert r.status_code == 200 and r.json()["status"]["clients"]["antigravity"]["connected"] is False
    assert json.loads(cfg.read_text(encoding="utf-8"))["mcpServers"] == {"other": {"command": "x"}}
    assert _api("POST", "/api/mcp/connect/notaclient").status_code == 422
    assert httpx.get(f"http://127.0.0.1:{_STATE['port']}/api/mcp/status").status_code == 401


# ---------------------------------------------------------------------------
# Offline fallback (app closed)
# ---------------------------------------------------------------------------


def test_offline_fallback_when_app_closed() -> None:
    _start_backend()
    _api("PUT", "/api/mcp/settings", json={"write_enabled": True})
    _stop_backend()
    try:
        async def go(c):
            search = json.loads(_text(await c.call_tool("search_jobs", {"query": "developer"})))
            job = json.loads(_text(await c.call_tool("get_job", {"job_id": "job-2"})))
            profile = json.loads(_text(await c.call_tool("get_profile", {})))
            hunt = json.loads(_text(await c.call_tool("get_hunt_status", {})))
            ats = await c.call_tool("get_ats_readiness", {})
            write = await c.call_tool("start_hunt", {})
            return search, job, profile, hunt, ats, write

        search, job, profile, hunt, ats, write = _call(go)
        assert search["source"].startswith("offline") and search["total_matching"] >= 2
        assert job["company"] == "Mindfire Solutions"
        assert profile["full_name"] == "Asha Test"
        assert hunt["app_running"] is False and hunt["recent_runs"]
        assert ats.is_error and "Open Yuva Sangrakshan Yojana" in _text(ats)
        assert write.is_error and "Open Yuva Sangrakshan Yojana" in _text(write)
    finally:
        set_setting("mcp_write_enabled", "false")


def test_stdout_is_protocol_only() -> None:
    """The server must not print anything to stdout before/around the protocol."""
    init_db()
    env = {**os.environ, "PYTHONPATH": str(BACKEND_DIR), "YSY_DATA_DIR": str(_DATA)}
    proc = subprocess.run(
        [sys.executable, "-m", "app.mcp_server"],
        input="", capture_output=True, text=True, timeout=60, env=env, cwd=str(_TMP),
    )
    assert proc.stdout.strip() == "", proc.stdout[:500]


# ---------------------------------------------------------------------------
# Config merge logic (temp files only)
# ---------------------------------------------------------------------------


def _spec() -> dict:
    return {"command": "C:/Apps/YSY/YuvaSangrakshanYojana.exe", "args": ["--mcp"], "env": {}}


def test_merge_preserves_other_servers_and_backs_up() -> None:
    p = _TMP / "merge" / "a.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    original = {"mcpServers": {"github": {"command": "npx", "args": ["gh"]}}, "theme": "dark"}
    p.write_text(json.dumps(original), encoding="utf-8")
    assert mcp_clients.merge_server_entry(p, _spec()) == "added"
    data = json.loads(p.read_text(encoding="utf-8"))
    assert data["theme"] == "dark" and data["mcpServers"]["github"] == original["mcpServers"]["github"]
    assert data["mcpServers"]["ysy"] == {"command": _spec()["command"], "args": ["--mcp"]}
    assert json.loads(Path(str(p) + ".ysy-backup").read_text(encoding="utf-8")) == original
    assert mcp_clients.merge_server_entry(p, _spec()) == "unchanged"
    moved = {**_spec(), "command": "D:/New Place/YuvaSangrakshanYojana.exe"}
    assert mcp_clients.merge_server_entry(p, moved) == "updated"
    assert mcp_clients.remove_server_entry(p) == "removed"
    assert json.loads(p.read_text(encoding="utf-8")) == original
    assert mcp_clients.remove_server_entry(p) == "absent"


def test_merge_missing_and_empty_files() -> None:
    p = _TMP / "merge" / "new" / "mcp_config.json"
    assert mcp_clients.merge_server_entry(p, _spec()) == "added"
    assert "ysy" in json.loads(p.read_text(encoding="utf-8"))["mcpServers"]
    e = _TMP / "merge" / "empty.json"
    e.write_text("", encoding="utf-8")
    assert mcp_clients.merge_server_entry(e, _spec()) == "added"


def test_merge_refuses_foreign_entry_and_invalid_json() -> None:
    p = _TMP / "merge" / "foreign.json"
    foreign = {"mcpServers": {"ysy": {"command": "node", "args": ["something-else.js"]}}}
    p.write_text(json.dumps(foreign), encoding="utf-8")
    for fn in (lambda: mcp_clients.merge_server_entry(p, _spec()), lambda: mcp_clients.remove_server_entry(p)):
        try:
            fn()
            raise AssertionError("expected McpConfigError")
        except mcp_clients.McpConfigError:
            pass
    assert json.loads(p.read_text(encoding="utf-8")) == foreign
    assert mcp_clients.entry_state(p)["conflict"] is True

    bad = _TMP / "merge" / "bad.json"
    bad.write_text("{ not json", encoding="utf-8")
    try:
        mcp_clients.merge_server_entry(bad, _spec())
        raise AssertionError("expected McpConfigError")
    except mcp_clients.McpConfigError:
        pass
    assert bad.read_text(encoding="utf-8") == "{ not json"
    assert not Path(str(bad) + ".ysy-backup").exists()


def test_is_ysy_entry_signatures() -> None:
    assert mcp_clients.is_ysy_entry({"command": r"C:\X\YuvaSangrakshanYojana.exe", "args": ["--mcp"]})
    assert mcp_clients.is_ysy_entry({"command": "/Applications/YSY.app/Contents/MacOS/YuvaSangrakshanYojana", "args": ["--mcp"]})
    assert mcp_clients.is_ysy_entry({"command": "python", "args": ["-m", "app.mcp_server"]})
    assert not mcp_clients.is_ysy_entry({"command": r"C:\X\YuvaSangrakshanYojana.exe", "args": []})
    assert not mcp_clients.is_ysy_entry({"command": "npx", "args": ["-y", "ysy"]})


def test_claude_code_connect_uses_cli_with_stdin_json() -> None:
    calls: list[tuple[list[str], str | None]] = []
    cfg = Path(os.environ["YSY_MCP_CLAUDE_CODE_CONFIG"])
    cfg.parent.mkdir(parents=True, exist_ok=True)
    cfg.write_text(json.dumps({"mcpServers": {"keep-me": {"command": "x"}}}), encoding="utf-8")

    class _Proc:
        returncode = 0
        stdout = "ok"
        stderr = ""

    def fake_runner(argv, input_text=None):
        calls.append((argv, input_text))
        # emulate what `claude mcp add-json` does to ~/.claude.json
        if argv[2] == "add-json":
            data = json.loads(cfg.read_text(encoding="utf-8"))
            data["mcpServers"]["ysy"] = json.loads(input_text)
            cfg.write_text(json.dumps(data), encoding="utf-8")
        elif argv[2] == "remove":
            data = json.loads(cfg.read_text(encoding="utf-8"))
            data["mcpServers"].pop("ysy", None)
            cfg.write_text(json.dumps(data), encoding="utf-8")
        return _Proc()

    orig = mcp_clients.resolve_claude_binary
    mcp_clients.resolve_claude_binary = lambda: "claude"
    try:
        res = mcp_clients.connect_claude_code(runner=fake_runner)
        assert res["connected"] is True
        argv, payload = calls[-1]
        assert argv == ["claude", "mcp", "add-json", "--scope", "user", "ysy", "-"]
        entry = json.loads(payload)
        assert entry["type"] == "stdio" and entry["args"] == ["-m", "app.mcp_server"]
        assert entry["env"]["YSY_DATA_DIR"] == str(DATA_DIR)
        n = len(calls)
        assert mcp_clients.connect_claude_code(runner=fake_runner)["result"] == "unchanged" and len(calls) == n
        res = mcp_clients.disconnect_claude_code(runner=fake_runner)
        assert res["connected"] is False and calls[-1][0][2] == "remove"
        assert json.loads(cfg.read_text(encoding="utf-8"))["mcpServers"] == {"keep-me": {"command": "x"}}
        # A foreign 'ysy' entry blocks both connect and disconnect without running the CLI.
        cfg.write_text(json.dumps({"mcpServers": {"ysy": {"command": "node", "args": ["x.js"]}}}), encoding="utf-8")
        n = len(calls)
        for fn in (mcp_clients.connect_claude_code, mcp_clients.disconnect_claude_code):
            try:
                fn(runner=fake_runner)
                raise AssertionError("expected McpConfigError")
            except mcp_clients.McpConfigError:
                pass
        assert len(calls) == n
    finally:
        mcp_clients.resolve_claude_binary = orig
    assert "claude mcp add --scope user" in mcp_clients.claude_code_manual_command()


if __name__ == "__main__":
    failures = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print(f"PASS {name}")
            except Exception as exc:  # noqa: BLE001
                failures += 1
                import traceback

                traceback.print_exc()
                print(f"FAIL {name}: {exc}")
    print("ALL PASSED" if failures == 0 else f"{failures} FAILED")
    sys.exit(1 if failures else 0)
