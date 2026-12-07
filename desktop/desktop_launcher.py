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

from app.config import APP_NAME, BUNDLE_DIR, DATA_DIR  # noqa: E402
from app.db.database import get_setting, init_db  # noqa: E402


def _setup_logging() -> Path:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    log_path = DATA_DIR / "desktop.log"
    # PyInstaller --windowed sets sys.stdout / sys.stderr to None; redirect safely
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
    init_db()
    hours = args.hours_old
    if hours is None:
        try:
            hours = max(1, min(168, int(get_setting("default_hours_old", "24"))))
        except ValueError:
            hours = 24

    from app.pipeline.morning_hunt import run_morning_hunt

    run_id = str(uuid.uuid4())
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
    hunt_log = DATA_DIR / "morning_hunt.log"
    with open(hunt_log, "a", encoding="utf-8", errors="replace") as fh:
        fh.write(f"[desktop-hunt] id={run_id} status={result.get('status')} found={result.get('jobs_found')} new={result.get('jobs_new')}\n")
    print(f"HUNT_STATUS={result.get('status')} FOUND={result.get('jobs_found')} NEW={result.get('jobs_new')}", flush=True)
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


def main() -> int:
    parser = argparse.ArgumentParser(description=f"{APP_NAME} Desktop")
    parser.add_argument("--run-morning-hunt", action="store_true", help="Run scheduled morning hunt headlessly and exit.")
    parser.add_argument("--skip-jobspy", action="store_true", help="Skip JobSpy boards during headless hunt.")
    parser.add_argument("--skip-llm", action="store_true", help="Skip LLM calls during headless hunt.")
    parser.add_argument("--hours-old", type=int, default=None, help="Freshness lookback in hours.")
    parser.add_argument("--smoke-test", action="store_true", help="Start embedded server and print URL without GUI.")
    parser.add_argument("--port", type=int, default=18420, help="Preferred localhost port.")
    args = parser.parse_args()

    _setup_logging()

    if args.run_morning_hunt:
        return _run_headless_morning_hunt(args)

    if args.smoke_test:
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
        if sys.platform == "win32":
            ctypes.windll.user32.MessageBoxW(
                None,
                f"{APP_NAME} is already running.",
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
        if sys.platform == "win32":
            ctypes.windll.user32.MessageBoxW(
                None,
                "Failed to start local office backend. Check desktop.log in AppData\\Local\\YuvaSangrakshanYojana\\data.",
                APP_NAME,
                0x10,
            )
        return 1

    url = f"http://127.0.0.1:{port}/"
    webview_dir = DATA_DIR.parent / "webview"
    webview_dir.mkdir(parents=True, exist_ok=True)

    window = webview.create_window(
        APP_NAME,
        url,
        width=1366,
        height=840,
        min_size=(1024, 680),
        background_color="#F5F3EE",
    )

    tray_icon = None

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
                try:
                    window.show()
                    window.restore()
                except Exception:
                    pass

            def _quit_app(_icon: object, _item: object) -> None:
                try:
                    window.destroy()
                except Exception:
                    pass

            tray_icon = pystray.Icon(
                "YuvaSangrakshanYojana",
                img,
                APP_NAME,
                menu=pystray.Menu(
                    pystray.MenuItem("Open Office", _open_app, default=True),
                    pystray.MenuItem("Quit", _quit_app),
                ),
            )
            tray_icon.run()
        except Exception:
            logging.getLogger(__name__).exception("Tray icon could not start")

    tray_thread = threading.Thread(target=_start_tray, daemon=True)
    tray_thread.start()

    try:
        webview.start(
            gui="edgechromium",
            private_mode=False,
            storage_path=str(webview_dir),
        )
    finally:
        if tray_icon is not None:
            try:
                tray_icon.stop()
            except Exception:
                pass
        server.should_exit = True
        server_thread.join(timeout=3.0)

    return 0


if __name__ == "__main__":
    sys.exit(main())
