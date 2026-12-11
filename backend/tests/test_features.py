"""v7 Remote kill switches read from the cached latest.json."""

from __future__ import annotations

import json

import india_testenv  # noqa: F401

from app.db.database import init_db, set_setting
from app.features import DEFAULTS, all_features, feature_enabled


def test_defaults_without_manifest() -> None:
    init_db()
    set_setting("update_latest_json", "")
    assert all_features() == DEFAULTS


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
    assert r.status_code == 200 and set(r.json()) == set(DEFAULTS)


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
