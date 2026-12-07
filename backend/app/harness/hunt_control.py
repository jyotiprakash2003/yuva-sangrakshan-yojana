"""Stop a running Morning Hunt — in this process or in another one (Windows Task headless run).

How it works
* `request_stop(run_id)` writes `hunt_stop_requested = <run_id>` to app_settings (visible to every
  process) and, if the hunt runs in this process, stops it right away.
* Every hunt runs `watch_for_stop()` alongside itself; it polls that setting, so a hunt running in
  another process notices within ~1.5 s.
* Stopping = cancel the hunt's asyncio task + kill the model CLI processes (agy / claude) that hunt
  started, so an in-flight LLM call doesn't keep running and spending quota. Chat calls are never
  touched: CLI processes are tagged with the hunt id through a ContextVar, which `asyncio.to_thread`
  carries into the worker thread.
"""

from __future__ import annotations

import asyncio
import contextvars
import logging
import subprocess
import sys
import threading
from typing import Any

from app.db.database import get_setting, set_setting

logger = logging.getLogger(__name__)

STOP_SETTING_KEY = "hunt_stop_requested"
STOPPED_STEP = "stopped"
STOPPED_MESSAGE = "Stopped by you"

CURRENT_HUNT: contextvars.ContextVar[str | None] = contextvars.ContextVar("ysy_current_hunt", default=None)

_lock = threading.Lock()
_procs: dict[str, set[subprocess.Popen[str]]] = {}
_tasks: dict[str, asyncio.Task[Any]] = {}
_stop_requested: set[str] = set()


# ---------------------------------------------------------------------------
# CLI processes
# ---------------------------------------------------------------------------


def _kill_tree(proc: subprocess.Popen[str]) -> None:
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
    try:
        proc.kill()
    except Exception:
        pass


def run_tracked(
    cmd: list[str],
    *,
    input: str | None = None,
    timeout: float | None = None,
    **popen_kwargs: Any,
) -> subprocess.CompletedProcess[str]:
    """Drop-in for `subprocess.run(capture_output=True, text=True, ...)` that a hunt stop can kill."""
    popen_kwargs.pop("capture_output", None)
    popen_kwargs.setdefault("stdout", subprocess.PIPE)
    popen_kwargs.setdefault("stderr", subprocess.PIPE)
    if input is not None:
        popen_kwargs["stdin"] = subprocess.PIPE
    run_id = CURRENT_HUNT.get()

    proc: subprocess.Popen[str] = subprocess.Popen(cmd, **popen_kwargs)
    if run_id:
        with _lock:
            _procs.setdefault(run_id, set()).add(proc)
            already_stopped = run_id in _stop_requested
        if already_stopped:
            _kill_tree(proc)
    try:
        try:
            out, err = proc.communicate(input=input, timeout=timeout)
        except subprocess.TimeoutExpired:
            _kill_tree(proc)
            out, err = proc.communicate()
            raise subprocess.TimeoutExpired(cmd, timeout or 0, output=out, stderr=err)
        return subprocess.CompletedProcess(cmd, proc.returncode, out, err)
    finally:
        if run_id:
            with _lock:
                _procs.get(run_id, set()).discard(proc)


# ---------------------------------------------------------------------------
# Hunt registration & stopping
# ---------------------------------------------------------------------------


def register_hunt(run_id: str, task: asyncio.Task[Any] | None) -> contextvars.Token[str | None]:
    if task is not None:
        with _lock:
            _tasks[run_id] = task
    return CURRENT_HUNT.set(run_id)


def unregister_hunt(run_id: str, token: contextvars.Token[str | None] | None) -> None:
    with _lock:
        _tasks.pop(run_id, None)
        _procs.pop(run_id, None)
        _stop_requested.discard(run_id)
    if token is not None:
        try:
            CURRENT_HUNT.reset(token)
        except ValueError:
            pass
    if get_setting(STOP_SETTING_KEY, "") == run_id:
        set_setting(STOP_SETTING_KEY, "")


def is_stop_requested(run_id: str) -> bool:
    with _lock:
        return run_id in _stop_requested


def runs_here(run_id: str) -> bool:
    with _lock:
        return run_id in _tasks


def _stop_locally(run_id: str) -> bool:
    """Cancel the hunt task and kill its CLI processes if it runs in this process."""
    with _lock:
        task = _tasks.get(run_id)
        if task is None:
            return False
        _stop_requested.add(run_id)
        procs = list(_procs.get(run_id, ()))
    for p in procs:
        _kill_tree(p)
    loop = task.get_loop()
    if loop.is_running():
        loop.call_soon_threadsafe(task.cancel)
    return True


def request_stop(run_id: str) -> bool:
    """Ask a hunt to stop. Returns True if it was running in this process (stopped immediately)."""
    set_setting(STOP_SETTING_KEY, run_id)
    return _stop_locally(run_id)


async def watch_for_stop(run_id: str, interval: float = 1.5) -> None:
    """Runs next to a hunt; stops it when another process (or the API) requests it."""
    while True:
        await asyncio.sleep(interval)
        try:
            flagged = await asyncio.to_thread(get_setting, STOP_SETTING_KEY, "")
        except Exception:
            continue
        if flagged == run_id:
            logger.info("Stop requested for hunt %s", run_id)
            _stop_locally(run_id)
            return
