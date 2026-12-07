"""v6 India test helper: isolated data dir + app import path. Import this before any `app.*` module."""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

if not os.environ.get("YSY_DATA_DIR"):
    os.environ["YSY_DATA_DIR"] = tempfile.mkdtemp(prefix="ysy-india-test-")
os.environ["YSY_SMOKE_TEST"] = "1"


def client_and_token():
    """A TestClient (lifespan NOT started: no scheduler, no real hunts) plus auth headers."""
    from fastapi.testclient import TestClient

    from app.db.database import get_or_create_service_token, init_db
    from app.main import app

    init_db()
    return TestClient(app), {"X-YSY-Service-Token": get_or_create_service_token()}
