"""Process-tree helpers: `taskkill /T` on Windows, POSIX process groups elsewhere."""

from __future__ import annotations

import subprocess
import sys
import time
from typing import Any


def process_group_kwargs() -> dict[str, Any]:
    """Popen kwargs that put a child in its own process group (POSIX) so the whole tree can be killed."""
    if sys.platform == "win32":
        return {}
    return {"start_new_session": True}


def kill_process_tree(proc: subprocess.Popen[Any], grace_sec: float = 2.0) -> None:
    """Kill `proc` and everything it spawned. Never raises."""
    if proc.poll() is not None:
        return
    if sys.platform == "win32":
        from app.harness.base import hidden_subprocess_kwargs

        try:
            # /T also ends child processes the CLI spawned
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                capture_output=True,
                timeout=10,
                **hidden_subprocess_kwargs(),
            )
        except Exception:
            pass
    else:
        import os
        import signal

        try:
            pgid = os.getpgid(proc.pid)
        except Exception:
            pgid = None
        # Only signal the group if the child leads its own group (never our own group).
        if pgid is not None and pgid == proc.pid and pgid != os.getpgrp():
            try:
                os.killpg(pgid, signal.SIGTERM)
            except Exception:
                pass
            deadline = time.monotonic() + grace_sec
            while time.monotonic() < deadline and proc.poll() is None:
                time.sleep(0.05)
            try:
                os.killpg(pgid, signal.SIGKILL)
            except Exception:
                pass
    try:
        proc.kill()
    except Exception:
        pass
