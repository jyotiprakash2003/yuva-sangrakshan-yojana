"""Start-at-login management.

Windows: Registry Run key (Task Manager controllable, zero subprocess flashes).
macOS: delegated to ``macos_startup`` (LaunchAgent with RunAtLoad). Public names are unchanged.
"""

from __future__ import annotations

import logging
import os
import sys
from pathlib import Path
from typing import Any

from app.config import IS_FROZEN, ROOT_DIR
from app.db.database import get_setting, set_setting

logger = logging.getLogger(__name__)

_STARTUP_VALUE_NAME = "YuvaSangrakshanYojana"
_RUN_SUBKEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
_STARTUP_APPROVED_SUBKEY = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run"
_ENABLED_APPROVAL_BYTES = b"\x02\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00"


def _startup_command() -> str:
    if IS_FROZEN:
        return f'"{sys.executable}" --background'
    launcher = ROOT_DIR / "desktop" / "desktop_launcher.py"
    venv_scripts = ROOT_DIR / "backend" / ".venv" / "Scripts"
    pythonw = venv_scripts / "pythonw.exe"
    python_exe = venv_scripts / "python.exe"
    exe = pythonw if pythonw.is_file() else (python_exe if python_exe.is_file() else Path(sys.executable))
    return f'"{exe}" "{launcher}" --background'


def get_windows_startup_status() -> dict[str, Any]:
    """Read HKCU\\...\\Run and Task Manager StartupApproved state without spawning any process."""
    if sys.platform == "darwin":
        from app.platform.macos_startup import get_startup_status

        return get_startup_status()
    if sys.platform != "win32":
        return {
            "platform": "linux",
            "supported": False,
            "run_key_present": False,
            "task_manager_disabled": False,
            "effective_enabled": False,
            "command": "",
        }

    import winreg

    run_cmd = ""
    run_key_present = False
    task_manager_disabled = False

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_SUBKEY, 0, winreg.KEY_READ) as key:
            val, _ = winreg.QueryValueEx(key, _STARTUP_VALUE_NAME)
            run_cmd = str(val or "")
            run_key_present = bool(run_cmd.strip())
    except FileNotFoundError:
        pass
    except OSError as exc:
        logger.debug("Could not read Run key: %s", exc)

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _STARTUP_APPROVED_SUBKEY, 0, winreg.KEY_READ) as key:
            raw, _ = winreg.QueryValueEx(key, _STARTUP_VALUE_NAME)
            if isinstance(raw, (bytes, bytearray)) and len(raw) >= 1:
                # Windows Task Manager writes 0x03 (or odd flag) when user disables a Run entry; 0x02 / 0x06 is enabled.
                task_manager_disabled = raw[0] not in (0x02, 0x06)
    except FileNotFoundError:
        pass
    except OSError as exc:
        logger.debug("Could not read StartupApproved key: %s", exc)

    return {
        "platform": "windows",
        "supported": True,
        "run_key_present": run_key_present,
        "task_manager_disabled": task_manager_disabled,
        "effective_enabled": bool(run_key_present and not task_manager_disabled),
        "command": run_cmd,
    }


def set_windows_startup(enabled: bool) -> dict[str, Any]:
    """Enable or disable automatic Windows boot startup (visible & controllable in Task Manager)."""
    if sys.platform == "darwin":
        from app.platform.macos_startup import set_startup

        return set_startup(enabled)
    if sys.platform != "win32":
        set_setting("start_on_boot", "false")
        return get_windows_startup_status()

    import winreg

    if enabled:
        cmd = _startup_command()
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, _RUN_SUBKEY) as key:
            winreg.SetValueEx(key, _STARTUP_VALUE_NAME, 0, winreg.REG_SZ, cmd)
        # If the user previously disabled it in Task Manager and now explicitly turns it ON in Settings, restore approval.
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _STARTUP_APPROVED_SUBKEY, 0, winreg.KEY_SET_VALUE) as key:
                winreg.SetValueEx(key, _STARTUP_VALUE_NAME, 0, winreg.REG_BINARY, _ENABLED_APPROVAL_BYTES)
        except FileNotFoundError:
            pass
        except OSError as exc:
            logger.debug("Could not clear StartupApproved flag: %s", exc)
        set_setting("start_on_boot", "true")
    else:
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_SUBKEY, 0, winreg.KEY_SET_VALUE) as key:
                winreg.DeleteValue(key, _STARTUP_VALUE_NAME)
        except FileNotFoundError:
            pass
        set_setting("start_on_boot", "false")

    set_setting("startup_initialized", "1")
    return get_windows_startup_status()


def ensure_default_windows_startup() -> dict[str, Any]:
    """Enable Windows startup by default once on first packaged launch, respecting user/Task Manager choices."""
    if sys.platform == "darwin":
        from app.platform.macos_startup import ensure_default_startup

        return ensure_default_startup()
    if sys.platform != "win32" or os.environ.get("YSY_SMOKE_TEST") == "1" or not IS_FROZEN:
        return get_windows_startup_status()

    initialized = get_setting("startup_initialized", "")
    if initialized != "1":
        want_boot = get_setting("start_on_boot", "true").strip().lower() != "false"
        if want_boot:
            try:
                return set_windows_startup(True)
            except Exception as exc:
                logger.warning("Could not initialize default Windows startup entry: %s", exc)
        set_setting("startup_initialized", "1")
    return get_windows_startup_status()
