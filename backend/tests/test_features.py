"""v7 Remote kill switches read from the cached latest.json."""

from __future__ import annotations

import json

import india_testenv  # noqa: F401



class _Lazy:
    """Import app modules on first use, not at collection (test_mcp must import app.config first)."""

    def __init__(self, module: str, attr: str | None = None) -> None:
        self._module, self._attr = module, attr

    def _target(self):
        import importlib

        mod = importlib.import_module(self._module)
        return getattr(mod, self._attr) if self._attr else mod

    def __getattr__(self, name: str):
        if name.startswith("_") or name == "pytestmark":  # pytest probes such names while collecting
            raise AttributeError(name)
        return getattr(self._target(), name)

    def __call__(self, *a, **k):
        return self._target()(*a, **k)

init_db = _Lazy("app.db.database", "init_db")
set_setting = _Lazy("app.db.database", "set_setting")
all_features = _Lazy("app.features", "all_features")
feature_enabled = _Lazy("app.features", "feature_enabled")


def _defaults():
    from app.features import DEFAULTS

    return DEFAULTS


def test_defaults_without_manifest() -> None:
    init_db()
    set_setting("update_latest_json", "")
    assert all_features() == _defaults()


def test_remote_switch_off_and_bad_values_ignored() -> None:
    init_db()
    set_setting("update_latest_json", json.dumps({"version": "7.0.0", "features": {"share_cards": False, "ghost_signals": "no"}}))
    assert feature_enabled("share_cards") is False
    assert feature_enabled("ghost_signals") is True  # not a boolean -> default
    set_setting("update_latest_json", "{not json")
    assert feature_enabled("share_cards") is True
    set_setting("update_latest_json", "")


def test_features_endpoint() -> None:
    client, headers = india_testenv.client_and_token()
    r = client.get("/api/update/features", headers=headers)
    assert r.status_code == 200 and set(r.json()) == set(_defaults())


def test_share_stage_and_download() -> None:
    import base64

    client, headers = india_testenv.client_and_token()
    png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
    r = client.post("/api/share/stage", json={"png_base64": "data:image/png;base64," + base64.b64encode(png).decode(),
                                              "filename": "my ats/card"}, headers=headers)
    assert r.status_code == 200
    r2 = client.get(r.json()["url"], headers=headers)
    assert r2.status_code == 200 and r2.content == png
    assert 'filename="my-ats-card.png"' in r2.headers["content-disposition"]
    bad = client.post("/api/share/stage", json={"png_base64": base64.b64encode(b"GIF89a").decode()}, headers=headers)
    assert bad.status_code == 400
    assert client.get("/api/share/nope", headers=headers).status_code == 404
    set_setting("update_latest_json", json.dumps({"features": {"share_cards": False}}))
    off = client.post("/api/share/stage", json={"png_base64": base64.b64encode(png).decode()}, headers=headers)
    assert off.status_code == 403
    set_setting("update_latest_json", "")
