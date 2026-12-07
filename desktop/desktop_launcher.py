"""Standalone Windows Desktop Launcher for Yuva Sangrakshan Yojana."""

from __future__ import annotations

import argparse
import asyncio
import ctypes
import logging
import os
import socket
import sys
import threading
import time
import uuid
from pathlib import Path

# Ensure backend package is importable both from source and PyInstaller frozen bundle
if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
    _BUNDLE = Path(getattr(sys, "_MEIPASS"))
    _BACKEND = _BUNDLE / "backend"
else:
    _ROOT = Path(__file__).resolve().parent.parent
    _BACKEND = _ROOT / "backend"
    _BUNDLE = _ROOT

if str(_BACKEND) not in sys.path:
    sys.path.insert(0, str(_BACKEND))

os.environ.setdefault("YSY_DESKTOP_MODE", "1")
os.environ.setdefault("PYTHONIOENCODING", "utf-8")
os.environ.setdefault("PYTHONUTF8", "1")


def _run_mcp_server_and_exit() -> None:
    """v6 MCP: `YuvaSangrakshanYojana --mcp` serves MCP over stdio and never opens a window.

    Runs before any GUI, tray or single-instance logic. stdout carries the protocol only;
    logs go to DATA_DIR/mcp_server.log (and stderr when one exists).
    """
    if sys.platform == "win32" and (sys.stdin is None or sys.stdout is None):
        # Windowed (console=False) builds start with sys.stdin/stdout = None even when the
        # MCP client passed pipes; rebuild them from the inherited OS handles.
        import msvcrt

        k32 = ctypes.windll.kernel32
        k32.GetStdHandle.restype = ctypes.c_void_p
        for attr, std_id, mode in (("stdin", -10, "rb"), ("stdout", -11, "wb")):
            if getattr(sys, attr) is None:
                handle = k32.GetStdHandle(std_id)
                if handle and handle != ctypes.c_void_p(-1).value:
                    fd = msvcrt.open_osfhandle(handle, os.O_RDONLY if mode == "rb" else os.O_WRONLY)
                    import io

                    setattr(sys, attr, io.TextIOWrapper(os.fdopen(fd, mode), encoding="utf-8"))
    from app.mcp_server import main as mcp_main

    sys.exit(mcp_main())


if __name__ == "__main__" and "--mcp" in sys.argv[1:]:
    _run_mcp_server_and_exit()

from app.config import APP_NAME, BUNDLE_DIR, DATA_DIR  # noqa: E402
from app.db.database import get_or_create_service_token, get_setting, init_db  # noqa: E402

_WAKEUP_EVENT_NAME = "Local\\YuvaSangrakshanYojana_Wakeup_Event"


def _setup_logging() -> Path:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    log_path = DATA_DIR / "desktop.log"
    # PyInstaller --windowed sets sys.stdin / sys.stdout / sys.stderr to None; redirect safely
    if sys.stdin is None:
        sys.stdin = open(os.devnull, "r", encoding="utf-8", errors="replace")
    if sys.stdout is None:
        sys.stdout = open(log_path, "a", encoding="utf-8", errors="replace")
    elif hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if sys.stderr is None:
        sys.stderr = open(log_path, "a", encoding="utf-8", errors="replace")
    elif hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        handlers=[logging.FileHandler(log_path, encoding="utf-8")],
    )
    return log_path


def _pick_port(preferred: int = 18420) -> int:
    for candidate in (preferred, 0):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(("127.0.0.1", candidate))
                return int(s.getsockname()[1])
            except OSError:
                continue
    return 18420


def _wait_for_health(port: int, timeout: float = 20.0) -> bool:
    import httpx

    deadline = time.time() + timeout
    url = f"http://127.0.0.1:{port}/api/health"
    while time.time() < deadline:
        try:
            r = httpx.get(url, timeout=1.5)
            if r.status_code == 200 and r.json().get("ok"):
                return True
        except Exception:
            pass
        time.sleep(0.25)
    return False


def _run_headless_morning_hunt(args: argparse.Namespace) -> int:
    """Entry point for the Windows Task Scheduler daily hunt (and manual --run-morning-hunt)."""
    from datetime import datetime

    from app.pipeline.scheduler import auto_hunt_enabled, claim_daily_run
    from app.platform.headless_lock import acquire_headless_hunt_lock, release_headless_hunt_lock

    init_db()
    hunt_log = DATA_DIR / "morning_hunt.log"

    def _log(line: str) -> None:
        with open(hunt_log, "a", encoding="utf-8", errors="replace") as fh:
            fh.write(f"[desktop-hunt] {datetime.now().isoformat(timespec='seconds')} {line}\n")

    if not args.force:
        if not auto_hunt_enabled():
            _log("skipped: daily auto-hunt is turned off in Settings")
            return 0
        # The tray app's in-app scheduler and this task share one atomic claim per day,
        # so only one of them ever runs today's hunt.
        if not claim_daily_run(datetime.now().strftime("%Y-%m-%d")):
            _log("skipped: today's scheduled hunt was already claimed (tray app or earlier run)")
            return 0

    hours = args.hours_old
    if hours is None:
        try:
            hours = max(1, min(168, int(get_setting("default_hours_old", "24"))))
        except ValueError:
            hours = 24

    from app.pipeline.morning_hunt import run_morning_hunt

    run_id = str(uuid.uuid4())
    lock = acquire_headless_hunt_lock()
    try:
        result = asyncio.run(
            run_morning_hunt(
                run_id=run_id,
                trigger_type="scheduled_8am",
                hours_old=hours,
                skip_jobspy=bool(args.skip_jobspy),
                skip_llm=bool(args.skip_llm),
                max_jobs_per_source=30,
            )
        )
    finally:
        release_headless_hunt_lock(lock)
    _log(
        f"id={run_id} status={result.get('status')} "
        f"found={result.get('jobs_found')} new={result.get('jobs_new')}"
    )
    print(
        f"HUNT_STATUS={result.get('status')} FOUND={result.get('jobs_found')} NEW={result.get('jobs_new')}",
        flush=True,
    )
    return 1 if result.get("status") == "failed" else 0


def _acquire_single_instance_mutex() -> object | None:
    if sys.platform != "win32":
        return object()
    kernel32 = ctypes.windll.kernel32
    handle = kernel32.CreateMutexW(None, False, "Local\\YuvaSangrakshanYojana_Desktop_Mutex")
    err = kernel32.GetLastError()
    if err == 183:  # ERROR_ALREADY_EXISTS
        return None
    return handle


def _signal_existing_instance_to_show() -> bool:
    if sys.platform != "win32":
        return False
    kernel32 = ctypes.windll.kernel32
    EVENT_MODIFY_STATE = 0x0002
    h = kernel32.OpenEventW(EVENT_MODIFY_STATE, False, _WAKEUP_EVENT_NAME)
    if not h:
        return False
    try:
        return bool(kernel32.SetEvent(h))
    finally:
        kernel32.CloseHandle(h)


def main() -> int:
    parser = argparse.ArgumentParser(description=f"{APP_NAME} Desktop")
    parser.add_argument("--run-morning-hunt", action="store_true", help="Run scheduled morning hunt headlessly and exit.")
    parser.add_argument("--background", "--minimized", action="store_true", help="Start quietly in the system tray without opening the window.")
    parser.add_argument("--force", action="store_true", help="With --run-morning-hunt: run even if today's scheduled hunt already ran.")
    parser.add_argument("--skip-jobspy", action="store_true", help="Skip JobSpy boards during headless hunt.")
    parser.add_argument("--skip-llm", action="store_true", help="Skip LLM calls during headless hunt.")
    parser.add_argument("--hours-old", type=int, default=None, help="Freshness lookback in hours.")
    parser.add_argument("--smoke-test", action="store_true", help="Start embedded server and print URL without GUI.")
    parser.add_argument("--port", type=int, default=18420, help="Preferred localhost port.")
    parser.add_argument("--mcp", action="store_true", help="Serve the YSY MCP server over stdio (for Claude Code, Claude Desktop, Antigravity, Cursor) and exit.")  # v6 MCP
    args = parser.parse_args()

    if args.mcp:  # v6 MCP: normally handled at import time above; kept for main() callers
        _run_mcp_server_and_exit()

    _setup_logging()

    if args.run_morning_hunt:
        return _run_headless_morning_hunt(args)

    if args.smoke_test:
        os.environ["YSY_SMOKE_TEST"] = "1"
        import uvicorn
        from app.main import app as fastapi_app

        port = _pick_port(0 if args.port == 18420 else args.port)
        config = uvicorn.Config(fastapi_app, host="127.0.0.1", port=port, log_config=None, access_log=False)
        server = uvicorn.Server(config)
        t = threading.Thread(target=server.run, daemon=True)
        t.start()
        if not _wait_for_health(port, timeout=25.0):
            print("SMOKE_SERVER_FAILED", flush=True)
            return 1
        print(f"DESKTOP_SERVER_URL=http://127.0.0.1:{port}", flush=True)
        try:
            while t.is_alive():
                time.sleep(0.5)
        except KeyboardInterrupt:
            server.should_exit = True
        return 0

    mutex = _acquire_single_instance_mutex()
    if mutex is None:
        if args.background:
            return 0
        if _signal_existing_instance_to_show():
            return 0
        if sys.platform == "win32":
            ctypes.windll.user32.MessageBoxW(
                None,
                f"{APP_NAME} is already running in the system tray.",
                APP_NAME,
                0x40,
            )
        return 0

    import uvicorn
    import webview
    from app.main import app as fastapi_app

    port = _pick_port(args.port)
    config = uvicorn.Config(fastapi_app, host="127.0.0.1", port=port, log_config=None, access_log=False)
    server = uvicorn.Server(config)
    server_thread = threading.Thread(target=server.run, daemon=True)
    server_thread.start()

    if not _wait_for_health(port, timeout=25.0):
        if sys.platform == "win32" and not args.background:
            ctypes.windll.user32.MessageBoxW(
                None,
                "Failed to start local office backend. Check desktop.log in AppData\\Local\\YuvaSangrakshanYojana\\data.",
                APP_NAME,
                0x10,
            )
        return 1

    # v6 MCP: tell out-of-process MCP clients which port this instance listens on
    from app.mcp_runtime import clear_runtime_file, write_runtime_file

    write_runtime_file(port)

    url = f"http://127.0.0.1:{port}/"
    webview_dir = DATA_DIR.parent / "webview"
    webview_dir.mkdir(parents=True, exist_ok=True)

    window = webview.create_window(
        APP_NAME,
        url,
        width=1366,
        height=840,
        min_size=(1024, 680),
        hidden=bool(args.background),
        background_color="#F5F3EE",
    )

    state = {
        "force_quit": False,
        "stopping": False,
        "tray_notified": False,
    }
    tray_icon = None

    def _show_window() -> None:
        try:
            window.show()
            window.restore()
        except Exception:
            pass

    def _on_closing() -> bool:
        # pywebview semantics: returning False CANCELS the close; True/None lets it proceed.
        if state["force_quit"]:
            return True  # Tray "Quit Completely" -> really close
        try:
            run_bg = get_setting("run_in_background", "true").strip().lower() != "false"
        except Exception:
            run_bg = True
        if not run_bg or tray_icon is None:
            return True  # Background mode off (or no tray to come back from) -> normal exit

        # Hide to the system tray instead of exiting so the daily automation keeps running
        try:
            window.hide()
        except Exception:
            pass
        if not state["tray_notified"]:
            state["tray_notified"] = True
            try:
                tray_icon.notify(
                    "Still running in the background for your daily hunt. Right-click the tray icon to quit.",
                    APP_NAME,
                )
            except Exception:
                pass
        return False  # Cancel the close: window is hidden, app keeps running

    window.events.closing += _on_closing

    wakeup_handle = None
    if sys.platform == "win32":
        kernel32 = ctypes.windll.kernel32
        wakeup_handle = kernel32.CreateEventW(None, False, False, _WAKEUP_EVENT_NAME)

        def _watch_wakeup() -> None:
            while not state["stopping"] and wakeup_handle:
                res = kernel32.WaitForSingleObject(wakeup_handle, 500)
                if res == 0 and not state["stopping"]:  # WAIT_OBJECT_0
                    _show_window()

        threading.Thread(target=_watch_wakeup, daemon=True).start()

    def _start_tray() -> None:
        nonlocal tray_icon
        try:
            import pystray
            from PIL import Image

            icon_path = BUNDLE_DIR / "desktop" / "ysy-logo.ico"
            if not icon_path.is_file():
                icon_path = BUNDLE_DIR / "frontend_out" / "avatars" / "ysy-logo.png"
            img = Image.open(icon_path)

            def _open_app(_icon: object, _item: object) -> None:
                _show_window()

            def _trigger_hunt_from_tray(_icon: object, _item: object) -> None:
                def _do() -> None:
                    try:
                        import httpx

                        token = get_or_create_service_token()
                        httpx.post(
                            f"http://127.0.0.1:{port}/api/hunt/run",
                            json={"trigger_type": "manual"},
                            headers={"X-YSY-Service-Token": token},
                            timeout=10.0,
                        )
                    except Exception:
                        logging.getLogger(__name__).exception("Tray hunt trigger failed")

                threading.Thread(target=_do, daemon=True).start()

            def _stop_hunt_from_tray(_icon: object, _item: object) -> None:
                def _do() -> None:
                    try:
                        import httpx

                        token = get_or_create_service_token()
                        httpx.post(
                            f"http://127.0.0.1:{port}/api/hunt/stop",
                            json={},
                            headers={"X-YSY-Service-Token": token},
                            timeout=20.0,
                        )
                    except Exception:
                        logging.getLogger(__name__).exception("Tray hunt stop failed")

                threading.Thread(target=_do, daemon=True).start()

            def _hunt_is_running(_item: object) -> bool:
                try:
                    from app.db.database import get_connection

                    conn = get_connection()
                    try:
                        return conn.execute("SELECT 1 FROM hunt_runs WHERE status = 'running' LIMIT 1").fetchone() is not None
                    finally:
                        conn.close()
                except Exception:
                    return False

            def _quit_app(_icon: object, _item: object) -> None:
                state["force_quit"] = True
                try:
                    window.destroy()
                except Exception:
                    pass

            tray_icon = pystray.Icon(
                "YuvaSangrakshanYojana",
                img,
                f"{APP_NAME} (Background Office)",
                menu=pystray.Menu(
                    pystray.MenuItem("Open Office", _open_app, default=True),
                    pystray.MenuItem("Run Morning Hunt Now", _trigger_hunt_from_tray),
                    pystray.MenuItem("Stop Running Hunt", _stop_hunt_from_tray, enabled=_hunt_is_running),
                    pystray.Menu.SEPARATOR,
                    pystray.MenuItem("Quit Completely", _quit_app),
                ),
            )
            tray_icon.run()
        except Exception:
            logging.getLogger(__name__).exception("Tray icon could not start")

    tray_thread = threading.Thread(target=_start_tray, daemon=True)
    tray_thread.start()

    # Resume export (DOCX/PDF/MD) uses normal browser downloads -> pywebview shows a native Save dialog
    webview.settings["ALLOW_DOWNLOADS"] = True

    try:
        webview.start(
            gui="edgechromium",
            private_mode=False,
            storage_path=str(webview_dir),
        )
    finally:
        state["stopping"] = True
        if wakeup_handle and sys.platform == "win32":
            try:
                ctypes.windll.kernel32.SetEvent(wakeup_handle)
                ctypes.windll.kernel32.CloseHandle(wakeup_handle)
            except Exception:
                pass
        if tray_icon is not None:
            try:
                tray_icon.stop()
            except Exception:
                pass
        clear_runtime_file()  # v6 MCP
        server.should_exit = True
        server_thread.join(timeout=3.0)

    return 0


if __name__ == "__main__":
    sys.exit(main())
