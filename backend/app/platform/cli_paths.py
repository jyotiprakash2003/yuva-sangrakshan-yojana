"""Find user-installed CLIs (agy, claude, node) when the app was not started from a shell.

macOS GUI apps (Finder, Dock, LaunchAgents) get launchd's minimal PATH (/usr/bin:/bin:/usr/sbin:/sbin),
not the user's shell PATH, so Homebrew / npm / nvm / bun installs are invisible to ``shutil.which``.
This module adds the usual install locations plus, once per process, the login shell's PATH.
On Windows nothing changes: callers keep their existing lookups.
"""

from __future__ import annotations

import glob
import os
import shutil
import subprocess
import sys
import threading
from pathlib import Path

_login_path_lock = threading.Lock()
_login_path_cache: list[str] | None = None


def _home() -> Path:
    return Path.home()


def static_search_dirs() -> list[str]:
    """Well-known per-user and system CLI install folders on macOS/Linux (existing ones only)."""
    if sys.platform == "win32":
        return []
    home = _home()
    candidates: list[Path] = [
        Path("/opt/homebrew/bin"),
        Path("/usr/local/bin"),
        home / ".local" / "bin",
        home / ".npm-global" / "bin",
        home / ".bun" / "bin",
        home / ".claude" / "local",
        home / ".claude" / "local" / "node_modules" / ".bin",
        home / ".volta" / "bin",
        home / ".yarn" / "bin",
        home / "Library" / "pnpm",
        home / ".antigravity" / "bin",
        home / ".agy" / "bin",
        home / "bin",
        Path("/Applications/Antigravity.app/Contents/Resources/app/bin"),
        home / "Applications" / "Antigravity.app" / "Contents" / "Resources" / "app" / "bin",
        Path("/opt/local/bin"),
    ]
    # nvm / fnm node versions, newest first
    nvm_bins = sorted(glob.glob(str(home / ".nvm" / "versions" / "node" / "*" / "bin")), reverse=True)
    fnm_bins = sorted(
        glob.glob(str(home / "Library" / "Application Support" / "fnm" / "node-versions" / "*" / "installation" / "bin")),
        reverse=True,
    )
    out: list[str] = []
    for p in [*candidates, *map(Path, nvm_bins), *map(Path, fnm_bins)]:
        s = str(p)
        if s not in out and p.is_dir():
            out.append(s)
    return out


def login_shell_path(timeout: float = 3.0) -> list[str]:
    """PATH entries from the user's login shell (cached; empty on Windows or on any failure)."""
    global _login_path_cache
    if sys.platform == "win32" or os.environ.get("YSY_SMOKE_TEST") == "1":
        return []
    with _login_path_lock:
        if _login_path_cache is not None:
            return list(_login_path_cache)
        entries: list[str] = []
        shell = os.environ.get("SHELL", "").strip() or ("/bin/zsh" if sys.platform == "darwin" else "/bin/sh")
        if not Path(shell).is_file():
            shell = "/bin/zsh" if Path("/bin/zsh").is_file() else "/bin/sh"
        try:
            proc = subprocess.run(
                [shell, "-lc", 'printf "__YSY_PATH__%s\\n" "$PATH"'],
                capture_output=True,
                text=True,
                timeout=timeout,
                stdin=subprocess.DEVNULL,
            )
            for line in (proc.stdout or "").splitlines():
                if line.startswith("__YSY_PATH__"):
                    entries = [e for e in line[len("__YSY_PATH__"):].split(":") if e]
        except Exception:
            entries = []
        _login_path_cache = entries
        return list(entries)


def extra_path_dirs(include_login_shell: bool = True) -> list[str]:
    if sys.platform == "win32":
        return []
    dirs = static_search_dirs()
    if include_login_shell:
        for d in login_shell_path():
            if d not in dirs:
                dirs.append(d)
    return dirs


def augmented_path(current: str | None = None) -> str:
    """PATH with the extra CLI folders appended (existing entries keep priority)."""
    cur = os.environ.get("PATH", "") if current is None else current
    if sys.platform == "win32":
        return cur
    parts = [p for p in cur.split(os.pathsep) if p]
    for d in extra_path_dirs():
        if d not in parts:
            parts.append(d)
    return os.pathsep.join(parts)


def find_cli(name: str) -> str | None:
    """`shutil.which` first, then (macOS/Linux) the extra install folders and the login shell PATH."""
    found = shutil.which(name)
    if found or sys.platform == "win32":
        return found
    for d in extra_path_dirs(include_login_shell=False):
        cand = Path(d) / name
        if cand.is_file() and os.access(cand, os.X_OK):
            return str(cand)
    login = login_shell_path()
    if login:
        return shutil.which(name, path=os.pathsep.join(login))
    return None
