"""Single-instance guard for the desktop app plus a "show yourself" wake-up signal.

Windows: named mutex + named auto-reset event (unchanged from v5).
macOS/Linux: an ``fcntl.flock`` lock file, and a wake-up file whose mtime the running app polls.
(On macOS, opening the .app again normally just activates the running copy through LaunchServices;
the file signal covers a second copy started directly, e.g. by the login LaunchAgent.)
"""

from __future__ import annotations

import os
import sys
import threading
import time
from pathlib import Path
from typing import Callable

_MUTEX_NAME = "Local\\YuvaSangrakshanYojana_Desktop_Mutex"
_WAKEUP_EVENT_NAME = "Local\\YuvaSangrakshanYojana_Wakeup_Event"
_LOCK_FILE = "desktop.lock"
_WAKE_FILE = "desktop.wakeup"


def _data_dir() -> Path:
    from app.config import DATA_DIR

    return DATA_DIR


def acquire_single_instance() -> object | None:
    """Returns a handle to keep alive, or None if another instance already runs."""
    if sys.platform == "win32":
        import ctypes

        kernel32 = ctypes.windll.kernel32
        handle = kernel32.CreateMutexW(None, False, _MUTEX_NAME)
        err = kernel32.GetLastError()
        if err == 183:  # ERROR_ALREADY_EXISTS
            return None
        return handle
    from app.platform.locks import try_lock_file

    try:
        return try_lock_file(_data_dir() / _LOCK_FILE)
    except Exception:
        return object()  # never block startup because of a lock-file problem


def signal_existing_instance() -> bool:
    """Ask the running instance to show its window."""
    if sys.platform == "win32":
        import ctypes

        kernel32 = ctypes.windll.kernel32
        EVENT_MODIFY_STATE = 0x0002
        h = kernel32.OpenEventW(EVENT_MODIFY_STATE, False, _WAKEUP_EVENT_NAME)
        if not h:
            return False
        try:
            return bool(kernel32.SetEvent(h))
        finally:
            kernel32.CloseHandle(h)
    try:
        path = _data_dir() / _WAKE_FILE
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(str(time.time()), encoding="utf-8")
        return True
    except OSError:
        return False


def start_wakeup_listener(on_wake: Callable[[], None], is_stopping: Callable[[], bool]) -> Callable[[], None]:
    """Run `on_wake` whenever another launch signals us. Returns a cleanup function."""
    if sys.platform == "win32":
        import ctypes

        kernel32 = ctypes.windll.kernel32
        handle = kernel32.CreateEventW(None, False, False, _WAKEUP_EVENT_NAME)

        def _watch_win() -> None:
            while not is_stopping() and handle:
                res = kernel32.WaitForSingleObject(handle, 500)
                if res == 0 and not is_stopping():  # WAIT_OBJECT_0
                    on_wake()

        threading.Thread(target=_watch_win, daemon=True).start()

        def _cleanup_win() -> None:
            if handle:
                try:
                    kernel32.SetEvent(handle)
                    kernel32.CloseHandle(handle)
                except Exception:
                    pass

        return _cleanup_win

    path = _data_dir() / _WAKE_FILE

    def _mtime() -> float:
        try:
            return os.stat(path).st_mtime
        except OSError:
            return 0.0

    baseline = {"m": _mtime()}

    def _watch_posix() -> None:
        while not is_stopping():
            time.sleep(0.5)
            m = _mtime()
            if m and m != baseline["m"]:
                baseline["m"] = m
                if not is_stopping():
                    on_wake()

    threading.Thread(target=_watch_posix, daemon=True).start()
    return lambda: None


def release_single_instance(handle: object | None) -> None:
    if sys.platform == "win32" or handle is None:
        return
    from app.platform.locks import release_lock_file

    release_lock_file(handle)
