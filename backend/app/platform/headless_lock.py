"""Cross-process marker for a headless (Windows Task Scheduler) Morning Hunt.

The headless runner holds a named Windows mutex for the duration of its hunt.
The desktop app checks for it at startup so it does not mark that still-running
hunt as "Interrupted by server restart".
"""

from __future__ import annotations

import sys

_MUTEX_NAME = "Local\\YuvaSangrakshanYojana_HeadlessHunt"
_SYNCHRONIZE = 0x00100000


def acquire_headless_hunt_lock() -> object | None:
    """Create the named mutex. Returns a handle to keep alive (or a dummy off-Windows)."""
    if sys.platform != "win32":
        return object()
    import ctypes

    return ctypes.windll.kernel32.CreateMutexW(None, False, _MUTEX_NAME) or None


def release_headless_hunt_lock(handle: object | None) -> None:
    if sys.platform != "win32" or not handle or not isinstance(handle, int):
        return
    import ctypes

    ctypes.windll.kernel32.CloseHandle(handle)


def is_headless_hunt_running() -> bool:
    if sys.platform != "win32":
        return False
    import ctypes

    k32 = ctypes.windll.kernel32
    h = k32.OpenMutexW(_SYNCHRONIZE, False, _MUTEX_NAME)
    if h:
        k32.CloseHandle(h)
        return True
    return False
