"""Cross-process marker for a headless (scheduled task / LaunchAgent) Morning Hunt.

The headless runner holds a lock for the duration of its hunt: a named mutex on Windows, an
``fcntl.flock`` lock file on macOS/Linux. The desktop app checks for it at startup so it does not
mark that still-running hunt as "Interrupted by server restart".
"""

from __future__ import annotations

import sys
from pathlib import Path

_MUTEX_NAME = "Local\\YuvaSangrakshanYojana_HeadlessHunt"
_SYNCHRONIZE = 0x00100000
_LOCK_FILE_NAME = "headless_hunt.lock"


def _lock_path() -> Path:
    from app.config import DATA_DIR

    return DATA_DIR / _LOCK_FILE_NAME


def acquire_headless_hunt_lock() -> object | None:
    """Take the lock. Returns a handle to keep alive (int on Windows, open file on POSIX)."""
    if sys.platform != "win32":
        from app.platform.locks import try_lock_file

        try:
            return try_lock_file(_lock_path()) or object()
        except Exception:
            return object()
    import ctypes

    return ctypes.windll.kernel32.CreateMutexW(None, False, _MUTEX_NAME) or None


def release_headless_hunt_lock(handle: object | None) -> None:
    if sys.platform != "win32":
        from app.platform.locks import release_lock_file

        release_lock_file(handle)
        return
    if not handle or not isinstance(handle, int):
        return
    import ctypes

    ctypes.windll.kernel32.CloseHandle(handle)


def is_headless_hunt_running() -> bool:
    if sys.platform != "win32":
        from app.platform.locks import is_lock_held

        try:
            return is_lock_held(_lock_path())
        except Exception:
            return False
    import ctypes

    k32 = ctypes.windll.kernel32
    h = k32.OpenMutexW(_SYNCHRONIZE, False, _MUTEX_NAME)
    if h:
        k32.CloseHandle(h)
        return True
    return False
