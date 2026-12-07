"""Start at login on macOS: a LaunchAgent (RunAtLoad) that starts the app quietly in the menu bar.

macOS 13+ lists it under System Settings -> General -> Login Items -> "Allow in the Background",
where the user can switch it off. We don't load it now (that would start a second copy); launchd
picks it up at the next login.
"""

from __future__ import annotations

import logging
import os
from typing import Any

from app.platform import launchd

logger = logging.getLogger(__name__)

STARTUP_HINT = "Turn off any time in System Settings → General → Login Items."


def get_startup_status() -> dict[str, Any]:
    data = launchd.read_plist(launchd.LOGIN_LABEL)
    args = data.get("ProgramArguments", []) if data else []
    cmd = " ".join(f'"{a}"' if " " in str(a) else str(a) for a in args)
    present = bool(data)
    return {
        "supported": True,
        "platform": "macos",
        "run_key_present": present,
        "task_manager_disabled": False,
        "effective_enabled": present,
        "command": cmd,
        "hint": STARTUP_HINT,
        "plist_path": str(launchd.plist_path(launchd.LOGIN_LABEL)),
    }


def set_startup(enabled: bool) -> dict[str, Any]:
    from app.db.database import set_setting

    if enabled:
        problem = launchd.bundle_location_problem()
        if problem:
            raise RuntimeError(problem)
        argv, cwd = launchd.app_executable()
        content = launchd.build_plist(
            launchd.LOGIN_LABEL,
            [*argv, "--background"],
            working_dir=cwd,
            run_at_load=True,
        )
        launchd.write_plist(launchd.LOGIN_LABEL, content)
        set_setting("start_on_boot", "true")
    else:
        launchd.unload(launchd.LOGIN_LABEL)
        launchd.remove_plist(launchd.LOGIN_LABEL)
        set_setting("start_on_boot", "false")
    set_setting("startup_initialized", "1")
    return get_startup_status()


def ensure_default_startup() -> dict[str, Any]:
    """On by default (like Windows) once, on the first packaged launch from a stable location."""
    from app.config import IS_FROZEN
    from app.db.database import get_setting, set_setting

    if os.environ.get("YSY_SMOKE_TEST") == "1" or not IS_FROZEN:
        return get_startup_status()
    if get_setting("startup_initialized", "") != "1":
        if launchd.bundle_location_problem():
            # Running from the DMG / a translocated copy: try again on a later launch from /Applications
            return get_startup_status()
        want = get_setting("start_on_boot", "true").strip().lower() != "false"
        if want:
            try:
                return set_startup(True)
            except Exception as exc:
                logger.warning("Could not create the login LaunchAgent: %s", exc)
        set_setting("startup_initialized", "1")
    return get_startup_status()
