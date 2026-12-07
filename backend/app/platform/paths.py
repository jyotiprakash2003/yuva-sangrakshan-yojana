"""Per-OS default data directory (no app imports: config.py imports this very early)."""

from __future__ import annotations

import os
import sys
from pathlib import Path

APP_DIR_NAME = "YuvaSangrakshanYojana"


def default_app_root() -> Path:
    """Folder that holds ``data/`` (and the ``webview/`` storage) for the packaged app."""
    if sys.platform == "win32":
        local_app_data = os.environ.get("LOCALAPPDATA", "").strip()
        base = Path(local_app_data) if local_app_data else (Path.home() / "AppData" / "Local")
        return base / APP_DIR_NAME
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / APP_DIR_NAME
    xdg = os.environ.get("XDG_DATA_HOME", "").strip()
    base = Path(xdg) if xdg else (Path.home() / ".local" / "share")
    return base / APP_DIR_NAME


def default_data_dir() -> Path:
    return default_app_root() / "data"
