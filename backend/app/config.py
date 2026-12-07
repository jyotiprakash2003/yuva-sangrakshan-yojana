"""Path and application configuration for Yuva Sangrakshan Yojana (Desktop Edition)."""

from __future__ import annotations

import os
import sys
from pathlib import Path

APP_NAME = "Yuva Sangrakshan Yojana"
APP_VERSION = "5.0.0"
FEEDBACK_ENDPOINT = "https://yuva-sangrakshan-yojana.vercel.app/api/feedback"

IS_FROZEN = bool(getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"))

APP_DIR: Path = Path(__file__).resolve().parent
BACKEND_DIR: Path = APP_DIR.parent
ROOT_DIR: Path = BACKEND_DIR.parent

if IS_FROZEN:
    BUNDLE_DIR: Path = Path(getattr(sys, "_MEIPASS"))
    CONTRACTS_DIR: Path = BUNDLE_DIR / "contracts"
    FRONTEND_OUT_DIR: Path = BUNDLE_DIR / "frontend_out"
    SCRIPTS_DIR: Path = BUNDLE_DIR / "scripts"
else:
    BUNDLE_DIR = ROOT_DIR
    CONTRACTS_DIR = ROOT_DIR / "contracts"
    FRONTEND_OUT_DIR = ROOT_DIR / "frontend" / "out"
    SCRIPTS_DIR = ROOT_DIR / "scripts"

SCHEMAS_DIR: Path = CONTRACTS_DIR / "schemas"
SCHEMA_SQL_PATH: Path = CONTRACTS_DIR / "db_schema.sql"


def _resolve_data_dir() -> Path:
    override = os.environ.get("YSY_DATA_DIR", "").strip()
    if override:
        return Path(override)
    if IS_FROZEN or os.environ.get("YSY_DESKTOP_MODE", "") == "1":
        # Windows: %LOCALAPPDATA%\YuvaSangrakshanYojana\data (unchanged);
        # macOS: ~/Library/Application Support/YuvaSangrakshanYojana/data
        from app.platform.paths import default_data_dir

        return default_data_dir()
    return BACKEND_DIR / "data"


DATA_DIR: Path = _resolve_data_dir()
DB_PATH: Path = DATA_DIR / "ysy.db"
SECRETS_PATH: Path = DATA_DIR / "secrets.dpapi.json"

SCHEDULED_TASK_NAME = "YuvaSangrakshanYojana_8AM_Hunt"
