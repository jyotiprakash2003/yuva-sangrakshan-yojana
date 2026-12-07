"""Platform integration layer.

Windows keeps its original modules (``windows_startup``, ``windows_tasks``, ``headless_lock``);
macOS equivalents live next to them (``macos_startup``, ``macos_tasks``, ``launchd``, ``keychain``).
Public function names used by the rest of the app are unchanged: the Windows modules dispatch to
the macOS implementation when running on macOS. Linux falls back to no-ops / plain files.
"""

from __future__ import annotations

import sys

IS_WINDOWS = sys.platform == "win32"
IS_MACOS = sys.platform == "darwin"
IS_LINUX = sys.platform.startswith("linux")


def platform_name() -> str:
    """'windows' | 'macos' | 'linux' | 'other' (read at call time so tests can patch sys.platform)."""
    if sys.platform == "win32":
        return "windows"
    if sys.platform == "darwin":
        return "macos"
    if sys.platform.startswith("linux"):
        return "linux"
    return "other"
