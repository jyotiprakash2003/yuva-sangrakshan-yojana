"""v6 MCP: tiny runtime file so out-of-process clients (the MCP server) can find the running app.

The desktop launcher may fall back to a random port when 18420 is busy, so the running
app records where it is listening in ``DATA_DIR/runtime.json``. The file holds only the
port, pid, version and start time: nothing secret (the service token stays in SQLite).
"""

from __future__ import annotations

import json
import logging
import os
import time
from pathlib import Path
from typing import Any

from app.config import APP_VERSION, DATA_DIR

logger = logging.getLogger(__name__)

RUNTIME_FILENAME = "runtime.json"


def runtime_file_path(data_dir: Path | None = None) -> Path:
    return (data_dir or DATA_DIR) / RUNTIME_FILENAME


def write_runtime_file(port: int, *, data_dir: Path | None = None) -> None:
    """Record the port of the running app. Never raises."""
    path = runtime_file_path(data_dir)
    payload = {
        "port": int(port),
        "pid": os.getpid(),
        "version": APP_VERSION,
        "started_at": int(time.time()),
    }
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_text(json.dumps(payload), encoding="utf-8")
        os.replace(tmp, path)
    except OSError:
        logger.warning("Could not write runtime file %s", path, exc_info=True)


def clear_runtime_file(*, data_dir: Path | None = None) -> None:
    """Remove the runtime file if it still belongs to this process. Never raises."""
    path = runtime_file_path(data_dir)
    try:
        current = read_runtime_file(data_dir=data_dir)
        if current is not None and int(current.get("pid", -1)) != os.getpid():
            return  # another instance owns it now
        path.unlink(missing_ok=True)
    except Exception:
        logger.debug("Could not clear runtime file %s", path, exc_info=True)


def read_runtime_file(*, data_dir: Path | None = None) -> dict[str, Any] | None:
    path = runtime_file_path(data_dir)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict):
        return None
    try:
        port = int(data.get("port", 0))
    except (TypeError, ValueError):
        return None
    if not (0 < port < 65536):
        return None
    data["port"] = port
    return data
