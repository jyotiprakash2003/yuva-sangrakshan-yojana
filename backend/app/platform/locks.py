"""POSIX advisory file locks (fcntl.flock) used instead of Windows named mutexes."""

from __future__ import annotations

import os
from pathlib import Path
from typing import IO, Any


def try_lock_file(path: Path) -> IO[Any] | None:
    """Take an exclusive non-blocking flock. Returns the open file (keep it alive) or None if held."""
    import fcntl  # POSIX only

    path.parent.mkdir(parents=True, exist_ok=True)
    fh = open(path, "a+", encoding="utf-8")
    try:
        fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        fh.close()
        return None
    try:
        fh.seek(0)
        fh.truncate()
        fh.write(str(os.getpid()))
        fh.flush()
    except OSError:
        pass
    return fh


def release_lock_file(fh: Any) -> None:
    if fh is None or not hasattr(fh, "fileno"):
        return
    try:
        import fcntl

        fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
    except Exception:
        pass
    try:
        fh.close()
    except Exception:
        pass


def is_lock_held(path: Path) -> bool:
    """True if some process (including this one, via another open file) holds the lock."""
    if not path.exists():
        return False
    fh = try_lock_file(path)
    if fh is None:
        return True
    release_lock_file(fh)
    return False
