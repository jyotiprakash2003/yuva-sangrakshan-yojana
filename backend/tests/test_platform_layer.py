"""v6 platform layer tests (Windows + macOS paths). No network, no real LLM, no real scheduler entries.

Run from backend/:  python -m pytest -q tests/test_platform_layer.py
            or:     python -m unittest tests.test_platform_layer -v
POSIX-only cases (flock, process groups) run for real on the macOS CI runners and are skipped on Windows.
"""

from __future__ import annotations

import os
import plistlib
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

_TMP = tempfile.mkdtemp(prefix="ysy-platform-test-")
os.environ.setdefault("YSY_DATA_DIR", _TMP)
os.environ["YSY_SMOKE_TEST"] = "1"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import DATA_DIR  # noqa: E402
from app.db.database import get_connection, init_db, set_setting  # noqa: E402

init_db()

IS_WIN = sys.platform == "win32"


class DataDirTests(unittest.TestCase):
    def test_macos_data_dir(self) -> None:
        from app.platform import paths

        with mock.patch("sys.platform", "darwin"), mock.patch.object(Path, "home", return_value=Path("/Users/t")):
            self.assertEqual(
                paths.default_data_dir().as_posix(),
                "/Users/t/Library/Application Support/YuvaSangrakshanYojana/data",
            )

    def test_windows_data_dir_unchanged(self) -> None:
        from app.platform import paths

        with mock.patch("sys.platform", "win32"), mock.patch.dict(os.environ, {"LOCALAPPDATA": r"C:\Users\t\AppData\Local"}):
            self.assertEqual(
                str(paths.default_data_dir()).replace("/", "\\"),
                r"C:\Users\t\AppData\Local\YuvaSangrakshanYojana\data",
            )


class NotifyTests(unittest.TestCase):
    def test_applescript_quote_escapes(self) -> None:
        from app.platform.notify import applescript_quote

        self.assertEqual(applescript_quote('a "b" \\ c'), '"a \\"b\\" \\\\ c"')

    def test_macos_uses_osascript(self) -> None:
        from app.platform import notify as n

        with mock.patch("sys.platform", "darwin"), mock.patch.object(n.subprocess, "Popen") as popen:
            self.assertTrue(n.notify('3 new "matches"', "Dev · Acme (91)"))
        argv = popen.call_args[0][0]
        self.assertEqual(argv[0], "/usr/bin/osascript")
        self.assertEqual(argv[1], "-e")
        self.assertIn('with title "3 new \\"matches\\""', argv[2])
        self.assertTrue(argv[2].startswith('display notification "Dev · Acme (91)"'))

    def test_never_raises(self) -> None:
        from app.platform import notify as n

        with mock.patch("sys.platform", "darwin"), mock.patch.object(n.subprocess, "Popen", side_effect=OSError("boom")):
            self.assertFalse(n.notify("t", "b"))

    def test_windows_prefers_desktop_notifier(self) -> None:
        from app.platform import notify as n

        seen: list[tuple[str, str]] = []
        n.set_desktop_notifier(lambda t, b: seen.append((t, b)))
        try:
            with mock.patch("sys.platform", "win32"), mock.patch.object(n.subprocess, "Popen") as popen:
                self.assertTrue(n.notify("Title", "Body"))
            popen.assert_not_called()
            self.assertEqual(seen, [("Title", "Body")])
        finally:
            n.set_desktop_notifier(None)

    @unittest.skipUnless(IS_WIN, "Windows toast path")
    def test_windows_headless_toast_is_hidden(self) -> None:
        from app.platform import notify as n

        with mock.patch.object(n.subprocess, "Popen") as popen, mock.patch.object(n, "ensure_windows_aumid", return_value=True):
            self.assertTrue(n.notify("Title", "Body"))
        kwargs = popen.call_args.kwargs
        self.assertEqual(kwargs["creationflags"] & 0x08000000, 0x08000000)  # CREATE_NO_WINDOW
        self.assertEqual(kwargs["env"]["YSY_TOAST_TITLE"], "Title")
        self.assertIn("-EncodedCommand", popen.call_args[0][0])


class DigestTests(unittest.TestCase):
    def _make_run(self, run_id: str, status: str = "completed", step: str = "ready", jobs: int = 3) -> None:
        conn = get_connection()
        try:
            conn.execute(
                "INSERT INTO hunt_runs (id, trigger_type, status, current_step, jobs_found, jobs_new) VALUES (?, 'manual', ?, ?, ?, ?)",
                (run_id, status, step, jobs, jobs),
            )
            for i in range(jobs):
                conn.execute(
                    """INSERT INTO jobs (id, dedupe_hash, title, normalized_role, company, location, source,
                       apply_url, hunt_run_id, match_score) VALUES (?, ?, ?, ?, ?, '', 'test', ?, ?, ?)""",
                    (f"{run_id}-j{i}", f"{run_id}-h{i}", f"Role {i}", f"Role {i}", f"Co {i}",
                     f"https://example.com/{run_id}/{i}", run_id, 50 + i * 10),
                )
            conn.commit()
        finally:
            conn.close()

    def test_digest_top_jobs(self) -> None:
        from app.platform import digest

        self._make_run("run-digest-1", jobs=7)
        title, body = digest.build_digest("run-digest-1")
        self.assertEqual(title, "7 new matches today")
        lines = body.splitlines()
        self.assertEqual(len(lines), 5)
        self.assertTrue(lines[0].startswith("Role 6"))

    def test_no_digest_for_stopped_or_empty(self) -> None:
        from app.platform import digest

        self._make_run("run-digest-2", status="partial", step="stopped", jobs=2)
        self.assertIsNone(digest.build_digest("run-digest-2"))
        self._make_run("run-digest-3", jobs=0)
        self.assertIsNone(digest.build_digest("run-digest-3"))
        self.assertIsNone(digest.build_digest("missing"))

    def test_setting_and_notify(self) -> None:
        from app.platform import digest

        self._make_run("run-digest-4", jobs=1)
        with mock.patch("app.platform.notify.notify", return_value=True) as n:
            set_setting(digest.SETTING_KEY, "false")
            self.assertFalse(digest.notify_hunt_digest("run-digest-4"))
            n.assert_not_called()
            set_setting(digest.SETTING_KEY, "true")
            self.assertTrue(digest.notify_hunt_digest("run-digest-4"))
            self.assertEqual(n.call_args[0][0], "1 new match today")

    def test_hook_in_run_morning_hunt(self) -> None:
        """run_morning_hunt -> notify_hunt_digest (pipeline internals mocked: no network)."""
        import asyncio

        from app.pipeline import morning_hunt

        async def fake_impl(run_id: str, **_kw):
            self._make_run(run_id, jobs=2)
            return {"id": run_id, "status": "completed"}

        set_setting("digest_notifications_enabled", "true")
        with mock.patch.object(morning_hunt, "_run_morning_hunt_impl", side_effect=fake_impl), \
             mock.patch("app.platform.notify.notify", return_value=True) as n:
            out = asyncio.run(morning_hunt.run_morning_hunt(run_id="run-digest-hook", skip_jobspy=True, skip_llm=True))
        self.assertEqual(out["status"], "completed")
        n.assert_called_once()
        self.assertEqual(n.call_args[0][0], "2 new matches today")

    def test_prefers_fit_score_when_present(self) -> None:
        from app.platform import digest

        conn = get_connection()
        try:
            cols = {r[1] for r in conn.execute("PRAGMA table_info(jobs)").fetchall()}
            if "fit_score" not in cols:
                conn.execute("ALTER TABLE jobs ADD COLUMN fit_score INTEGER")
                conn.commit()
        finally:
            conn.close()
        self._make_run("run-digest-5", jobs=3)
        conn = get_connection()
        try:
            conn.execute("UPDATE jobs SET fit_score = 99 WHERE id = 'run-digest-5-j0'")
            conn.commit()
        finally:
            conn.close()
        _title, body = digest.build_digest("run-digest-5")
        self.assertTrue(body.splitlines()[0].startswith("Role 0"))
        self.assertIn("(99)", body.splitlines()[0])


class LaunchdTests(unittest.TestCase):
    def setUp(self) -> None:
        self.agents = tempfile.mkdtemp(prefix="ysy-launchagents-")
        self.env = mock.patch.dict(os.environ, {"YSY_LAUNCH_AGENTS_DIR": self.agents})
        self.env.start()

    def tearDown(self) -> None:
        self.env.stop()

    def test_scheduled_hunt_plist(self) -> None:
        from app.platform import launchd, macos_tasks

        exe = "/Applications/Yuva Sangrakshan Yojana.app/Contents/MacOS/YuvaSangrakshanYojana"
        with mock.patch.object(launchd, "app_executable", return_value=([exe], "/Applications")), \
             mock.patch.object(launchd, "bundle_location_problem", return_value=""), \
             mock.patch.object(launchd, "load", return_value=(True, "")) as load, \
             mock.patch.object(launchd, "is_loaded", return_value=True):
            st = macos_tasks.register_daily_scheduled_task("07:45")
            load.assert_called_once_with(launchd.HUNT_LABEL)
            self.assertTrue(st["registered"])
            self.assertEqual(st["state"], "Ready")
            self.assertRegex(st["next_run_time"], r" 07:45:00$")
            with open(Path(self.agents) / f"{launchd.HUNT_LABEL}.plist", "rb") as fh:
                data = plistlib.load(fh)
            self.assertEqual(data["ProgramArguments"], [exe, "--run-morning-hunt"])
            self.assertEqual(data["StartCalendarInterval"], {"Hour": 7, "Minute": 45})
            self.assertFalse(data["RunAtLoad"])
            with mock.patch.object(launchd, "unload") as unload:
                st2 = macos_tasks.unregister_daily_scheduled_task()
                unload.assert_called_once()
            self.assertFalse(st2["registered"])

    def test_rejects_bad_time_and_translocation(self) -> None:
        from app.platform import launchd, macos_tasks

        with self.assertRaises(ValueError):
            macos_tasks.register_daily_scheduled_task("25:00")
        with mock.patch.object(launchd, "bundle_location_problem", return_value="move to Applications"):
            with self.assertRaises(RuntimeError):
                macos_tasks.register_daily_scheduled_task("08:00")

    def test_login_item(self) -> None:
        from app.platform import launchd, macos_startup

        with mock.patch.object(launchd, "app_executable", return_value=(["/A/YSY"], "/A")), \
             mock.patch.object(launchd, "bundle_location_problem", return_value=""):
            st = macos_startup.set_startup(True)
            self.assertTrue(st["effective_enabled"])
            self.assertIn("Login Items", st["hint"])
            data = launchd.read_plist(launchd.LOGIN_LABEL)
            self.assertEqual(data["ProgramArguments"], ["/A/YSY", "--background"])
            self.assertTrue(data["RunAtLoad"])
            with mock.patch.object(launchd, "unload"):
                self.assertFalse(macos_startup.set_startup(False)["effective_enabled"])
            self.assertIsNone(launchd.read_plist(launchd.LOGIN_LABEL))

    def test_windows_modules_dispatch_on_macos(self) -> None:
        from app.platform import windows_startup, windows_tasks

        with mock.patch("sys.platform", "darwin"), mock.patch("app.platform.launchd.is_loaded", return_value=False):
            self.assertEqual(windows_startup.get_windows_startup_status()["platform"], "macos")
            self.assertEqual(windows_tasks.query_scheduled_task_status()["platform"], "macos")

    def test_translocation_detected(self) -> None:
        from app.platform import launchd

        with mock.patch("sys.platform", "darwin"), mock.patch("app.config.IS_FROZEN", True), \
             mock.patch.object(sys, "executable", "/private/var/folders/x/AppTranslocation/ABC/d/YSY.app/Contents/MacOS/YSY"):
            self.assertIn("Applications", launchd.bundle_location_problem())


class KeychainTests(unittest.TestCase):
    def test_write_uses_stdin_not_argv(self) -> None:
        from app.platform import keychain

        store: dict[str, str] = {}

        def fake_run(args, input=None, **_kw):
            if args[1:] == ["-i"]:
                parts = input.split()
                store["v"] = parts[parts.index("-w") + 1]
                return subprocess.CompletedProcess(args, 0, "", "")
            if args[1] == "find-generic-password":
                return subprocess.CompletedProcess(args, 0 if "v" in store else 44, store.get("v", "") + "\n", "")
            raise AssertionError(f"unexpected call {args}")

        with mock.patch.object(keychain.subprocess, "run", side_effect=fake_run) as run:
            self.assertTrue(keychain.write_secret(b'{"k": "secret"}'))
            self.assertEqual(keychain.read_secret(), b'{"k": "secret"}')
        for call in run.call_args_list:
            self.assertNotIn("secret", " ".join(call[0][0]))

    def test_secrets_store_on_macos(self) -> None:
        from app.harness import secrets_store
        from app.platform import keychain

        mem: dict[str, bytes] = {}
        with mock.patch("sys.platform", "darwin"), \
             mock.patch.object(keychain, "available", return_value=True), \
             mock.patch.object(keychain, "write_secret", side_effect=lambda d: mem.__setitem__("v", d) or True), \
             mock.patch.object(keychain, "read_secret", side_effect=lambda: mem.get("v")):
            st = secrets_store.update_secrets({"gemini_api_key": "AIza-test"})
            self.assertTrue(st["gemini_api_key_set"])
            self.assertEqual(st["vault_backend"], "keychain")
            self.assertEqual(secrets_store.get_secret_value("gemini_api_key"), "AIza-test")
            envelope = secrets_store.SECRETS_PATH.read_text(encoding="utf-8")
            self.assertNotIn("AIza", envelope)
            self.assertIn('"keychain"', envelope)
        secrets_store.SECRETS_PATH.unlink()

    def test_plain_fallback_when_keychain_fails(self) -> None:
        from app.harness import secrets_store
        from app.platform import keychain

        with mock.patch("sys.platform", "darwin"), \
             mock.patch.object(keychain, "available", return_value=True), \
             mock.patch.object(keychain, "write_secret", return_value=False):
            secrets_store.update_secrets({"openai_api_key": "sk-test"})
            self.assertEqual(secrets_store.get_secret_value("openai_api_key"), "sk-test")
            self.assertEqual(secrets_store.vault_backend(), "plain")
            if not IS_WIN:
                self.assertEqual(os.stat(secrets_store.SECRETS_PATH).st_mode & 0o777, 0o600)
        secrets_store.SECRETS_PATH.unlink()

    @unittest.skipUnless(IS_WIN, "DPAPI")
    def test_windows_dpapi_roundtrip_unchanged(self) -> None:
        import json

        from app.harness import secrets_store

        secrets_store.update_secrets({"anthropic_api_key": "sk-ant-test"})
        envelope = json.loads(secrets_store.SECRETS_PATH.read_text(encoding="utf-8"))
        self.assertEqual(envelope["cipher"], "dpapi")
        self.assertEqual(secrets_store.get_secret_value("anthropic_api_key"), "sk-ant-test")
        self.assertTrue(secrets_store.get_secrets_status()["vault_encrypted"])
        secrets_store.SECRETS_PATH.unlink()


class CliPathTests(unittest.TestCase):
    def test_finds_cli_in_user_dirs_on_macos(self) -> None:
        from app.platform import cli_paths

        home = Path(tempfile.mkdtemp(prefix="ysy-home-"))
        bin_dir = home / ".local" / "bin"
        bin_dir.mkdir(parents=True)
        fake = bin_dir / "ysy-fake-cli-xyz"
        fake.write_text("#!/bin/sh\n", encoding="utf-8")
        fake.chmod(0o755)
        nvm = home / ".nvm" / "versions" / "node" / "v22.1.0" / "bin"
        nvm.mkdir(parents=True)
        with mock.patch("sys.platform", "darwin"), mock.patch.object(cli_paths, "_home", return_value=home):
            self.assertEqual(cli_paths.find_cli("ysy-fake-cli-xyz"), str(fake))
            dirs = cli_paths.static_search_dirs()
            self.assertIn(str(nvm), dirs)
            self.assertIn(str(bin_dir), cli_paths.augmented_path("/usr/bin:/bin").split(os.pathsep))

    def test_windows_unchanged(self) -> None:
        from app.platform import cli_paths

        with mock.patch("sys.platform", "win32"):
            self.assertEqual(cli_paths.static_search_dirs(), [])
            self.assertEqual(cli_paths.augmented_path("X"), "X")


@unittest.skipIf(IS_WIN, "POSIX flock")
class PosixLockTests(unittest.TestCase):
    def test_flock_lock(self) -> None:
        from app.platform import headless_lock, locks

        path = DATA_DIR / "test.lock"
        fh = locks.try_lock_file(path)
        self.assertIsNotNone(fh)
        self.assertIsNone(locks.try_lock_file(path))
        self.assertTrue(locks.is_lock_held(path))
        locks.release_lock_file(fh)
        self.assertFalse(locks.is_lock_held(path))

        self.assertFalse(headless_lock.is_headless_hunt_running())
        h = headless_lock.acquire_headless_hunt_lock()
        self.assertTrue(headless_lock.is_headless_hunt_running())
        headless_lock.release_headless_hunt_lock(h)
        self.assertFalse(headless_lock.is_headless_hunt_running())


class ProcessTreeTests(unittest.TestCase):
    @unittest.skipIf(IS_WIN, "POSIX process groups")
    def test_kill_process_group(self) -> None:
        from app.platform.proc import kill_process_tree

        marker = DATA_DIR / "child.pid"
        proc = subprocess.Popen(
            ["/bin/sh", "-c", f"sleep 60 & echo $! > '{marker}'; wait"],
            start_new_session=True,
        )
        deadline = time.time() + 5
        while not marker.exists() and time.time() < deadline:
            time.sleep(0.05)
        child = int(marker.read_text().strip())
        kill_process_tree(proc, grace_sec=1.0)
        proc.wait(timeout=5)
        gone = False
        deadline = time.time() + 5
        while time.time() < deadline and not gone:
            try:
                os.kill(child, 0)
                time.sleep(0.1)  # may linger briefly as a zombie until init/launchd reaps it
            except ProcessLookupError:
                gone = True
        self.assertTrue(gone, "grandchild survived the process-group kill")

    def test_run_tracked_stop_kills_cli(self) -> None:
        """A hunt stop kills a running tracked CLI process (Windows: taskkill /T; POSIX: killpg)."""
        import threading

        from app.harness import hunt_control

        run_id = "run-stop-test"
        token = hunt_control.CURRENT_HUNT.set(run_id)
        result: dict[str, object] = {}

        def _target() -> None:
            hunt_control.CURRENT_HUNT.set(run_id)
            try:
                result["proc"] = hunt_control.run_tracked(
                    [sys.executable, "-c", "import time; time.sleep(60)"], timeout=90, text=True
                )
            except Exception as exc:  # pragma: no cover
                result["err"] = exc

        try:
            hunt_control._tasks[run_id] = mock.Mock(get_loop=mock.Mock(return_value=mock.Mock(is_running=lambda: False)))
            t = threading.Thread(target=_target)
            started = time.time()
            t.start()
            deadline = time.time() + 10
            while not hunt_control._procs.get(run_id) and time.time() < deadline:
                time.sleep(0.05)
            self.assertTrue(hunt_control._stop_locally(run_id))
            t.join(timeout=20)
            self.assertFalse(t.is_alive())
            self.assertLess(time.time() - started, 30)
            self.assertNotEqual(result["proc"].returncode, 0)  # type: ignore[union-attr]
        finally:
            hunt_control.unregister_hunt(run_id, None)
            hunt_control.CURRENT_HUNT.reset(token)


class ApiTests(unittest.TestCase):
    def test_platform_routes(self) -> None:
        from fastapi.testclient import TestClient

        from app.db.database import get_or_create_service_token
        from app.main import app

        with TestClient(app) as c:
            h = {"X-YSY-Service-Token": get_or_create_service_token()}
            self.assertTrue(c.get("/api/health").json()["ok"])
            info = c.get("/api/platform/info", headers=h).json()
            self.assertIn(info["platform"], ("windows", "macos", "linux", "other"))
            self.assertEqual(c.get("/api/platform/info").status_code, 200)
            self.assertEqual(c.get("/api/platform/notifications").status_code, 401)
            r = c.patch("/api/platform/notifications", headers=h, json={"digest_notifications_enabled": False})
            self.assertEqual(r.json(), {"digest_notifications_enabled": False})
            self.assertFalse(c.get("/api/platform/notifications", headers=h).json()["digest_notifications_enabled"])
            c.patch("/api/platform/notifications", headers=h, json={"digest_notifications_enabled": True})
            with mock.patch("app.platform.notify.notify", return_value=True):
                self.assertTrue(c.post("/api/platform/notifications/test", headers=h).json()["sent"])
            with mock.patch("app.platform.windows_tasks.unregister_daily_scheduled_task", return_value={"registered": False}):
                self.assertFalse(c.delete("/api/automations/register-task", headers=h).json()["registered"])
            bg = c.get("/api/automations/background-status", headers=h).json()
            self.assertIn("platform", bg["startup"])


if __name__ == "__main__":
    unittest.main()
