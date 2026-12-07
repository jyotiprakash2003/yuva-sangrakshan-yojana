"""macOS LaunchAgent helpers: write plists into ~/Library/LaunchAgents and (un)load them with launchctl."""

from __future__ import annotations

import logging
import os
import plistlib
import subprocess
import sys
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

LAUNCHCTL = "/bin/launchctl"

LOGIN_LABEL = "in.ysy.desktop.login"
HUNT_LABEL = "in.ysy.desktop.morninghunt"


def launch_agents_dir() -> Path:
    override = os.environ.get("YSY_LAUNCH_AGENTS_DIR", "").strip()  # tests
    return Path(override) if override else Path.home() / "Library" / "LaunchAgents"


def plist_path(label: str) -> Path:
    return launch_agents_dir() / f"{label}.plist"


def app_executable() -> tuple[list[str], str]:
    """(argv prefix that starts this app, working dir). Frozen: the .app's binary; source: python + launcher."""
    from app.config import IS_FROZEN, ROOT_DIR

    if IS_FROZEN:
        exe = sys.executable
        return [exe], str(Path(exe).parent)
    launcher = ROOT_DIR / "desktop" / "desktop_launcher.py"
    return [sys.executable, str(launcher)], str(ROOT_DIR)


def bundle_location_problem() -> str:
    """Non-empty message if the frozen app runs from a place a LaunchAgent can't rely on."""
    from app.config import IS_FROZEN

    if not IS_FROZEN or sys.platform != "darwin":
        return ""
    exe = sys.executable
    if "/AppTranslocation/" in exe:
        return (
            "macOS is running the app from a temporary (translocated) copy. Drag Yuva Sangrakshan Yojana "
            "into the Applications folder, open it from there, then try again."
        )
    if exe.startswith("/Volumes/"):
        return "The app is running from the disk image. Drag it into Applications, open it from there, then try again."
    return ""


def build_plist(
    label: str,
    program_arguments: list[str],
    *,
    working_dir: str = "",
    run_at_load: bool = False,
    calendar: dict[str, int] | None = None,
    log_path: str = "",
) -> bytes:
    data: dict[str, Any] = {
        "Label": label,
        "ProgramArguments": list(program_arguments),
        "RunAtLoad": bool(run_at_load),
        "ProcessType": "Interactive" if run_at_load else "Background",
        "EnvironmentVariables": {"YSY_DESKTOP_MODE": "1", "PYTHONUTF8": "1"},
    }
    if working_dir:
        data["WorkingDirectory"] = working_dir
    if calendar:
        data["StartCalendarInterval"] = dict(calendar)
    if log_path:
        data["StandardOutPath"] = log_path
        data["StandardErrorPath"] = log_path
    return plistlib.dumps(data, fmt=plistlib.FMT_XML)


def write_plist(label: str, content: bytes) -> Path:
    path = plist_path(label)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".plist.tmp")
    tmp.write_bytes(content)
    os.replace(tmp, path)
    try:
        os.chmod(path, 0o644)
    except OSError:
        pass
    return path


def read_plist(label: str) -> dict[str, Any] | None:
    path = plist_path(label)
    if not path.is_file():
        return None
    try:
        with open(path, "rb") as fh:
            data = plistlib.load(fh)
        return data if isinstance(data, dict) else None
    except Exception:
        return None


def remove_plist(label: str) -> bool:
    path = plist_path(label)
    try:
        path.unlink()
        return True
    except FileNotFoundError:
        return False


def _domain() -> str:
    return f"gui/{os.getuid()}"  # type: ignore[attr-defined]


def _launchctl(args: list[str], timeout: float = 15.0) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [LAUNCHCTL, *args],
        capture_output=True,
        text=True,
        timeout=timeout,
        stdin=subprocess.DEVNULL,
    )


def is_loaded(label: str) -> bool:
    if sys.platform != "darwin":
        return False
    try:
        return _launchctl(["print", f"{_domain()}/{label}"]).returncode == 0
    except Exception:
        return False


def load(label: str) -> tuple[bool, str]:
    """(Re)load a LaunchAgent from its plist. Returns (ok, error text)."""
    if sys.platform != "darwin":
        return False, "launchctl is only available on macOS"
    path = str(plist_path(label))
    unload(label)
    try:
        proc = _launchctl(["bootstrap", _domain(), path])
        if proc.returncode == 0:
            return True, ""
        err = (proc.stderr or proc.stdout or "").strip()
        # Older-style fallback
        proc2 = _launchctl(["load", "-w", path])
        if proc2.returncode == 0 and is_loaded(label):
            return True, ""
        return False, err or (proc2.stderr or "").strip() or f"launchctl exit {proc.returncode}"
    except Exception as exc:
        return False, str(exc)


def unload(label: str) -> None:
    if sys.platform != "darwin":
        return
    try:
        proc = _launchctl(["bootout", f"{_domain()}/{label}"])
        if proc.returncode != 0 and plist_path(label).is_file():
            _launchctl(["unload", str(plist_path(label))])
    except Exception:
        pass
