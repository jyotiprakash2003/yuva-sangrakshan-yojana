"""v7 Remote kill switches: a `features` block in latest.json can turn features off for every install.

The app already fetches latest.json every 12 hours for updates (app/updates/service.py) and caches it in
`app_settings.update_latest_json`. Features read that cache; a missing block, a missing key or a
non-boolean value means "use the default". Nothing is sent anywhere to read these.
"""

from __future__ import annotations

import json
from typing import Any

from app.db.database import get_setting

DEFAULTS: dict[str, bool] = {
    "share_cards": True,
    "ghost_signals": True,
    "checkin_notifications": True,
}


def _remote() -> dict[str, Any]:
    try:
        manifest = json.loads(get_setting("update_latest_json", "") or "{}")
    except (json.JSONDecodeError, TypeError):
        return {}
    block = manifest.get("features") if isinstance(manifest, dict) else None
    return block if isinstance(block, dict) else {}


def all_features() -> dict[str, bool]:
    remote = _remote()
    return {k: (remote[k] if isinstance(remote.get(k), bool) else v) for k, v in DEFAULTS.items()}


def feature_enabled(name: str) -> bool:
    return all_features().get(name, True)
