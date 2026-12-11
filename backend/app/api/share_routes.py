"""v7 Share cards: the page renders a PNG; we hand it back as a normal download.

Downloads in the desktop window go through pywebview's native Save dialog only for real URLs with
Content-Disposition (the same path resume export uses), not for blob: URLs. So the page POSTs the PNG
here, gets a short-lived id, and opens GET /api/share/{id}. Images live in memory for 10 minutes.
"""

from __future__ import annotations

import base64
import re
import secrets
import time
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field

from app.api.routes import require_auth
from app.features import feature_enabled

router = APIRouter(prefix="/api/share", tags=["share"], dependencies=[Depends(require_auth)])

PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
MAX_BYTES = 6 * 1024 * 1024
TTL_SEC = 600
MAX_ITEMS = 20
_NAME_RE = re.compile(r"[^A-Za-z0-9._-]+")

_staged: dict[str, tuple[float, str, bytes]] = {}


class StageBody(BaseModel):
    png_base64: str = Field(..., max_length=9_000_000)
    filename: str = Field(default="ysy-card.png", max_length=80)


def _prune(now: float) -> None:
    for k in [k for k, (t, _n, _b) in _staged.items() if now - t > TTL_SEC]:
        _staged.pop(k, None)
    while len(_staged) >= MAX_ITEMS:
        _staged.pop(min(_staged, key=lambda k: _staged[k][0]), None)


def _safe_name(name: str) -> str:
    base = _NAME_RE.sub("-", name.strip()).strip("-.") or "ysy-card"
    if not base.lower().endswith(".png"):
        base += ".png"
    return base[:80]


@router.post("/stage")
async def stage_png(body: StageBody) -> dict[str, Any]:
    if not feature_enabled("share_cards"):
        raise HTTPException(status_code=403, detail="Share cards are turned off for now.")
    raw = body.png_base64.split(",", 1)[1] if body.png_base64.startswith("data:") else body.png_base64
    try:
        data = base64.b64decode(raw, validate=True)
    except (ValueError, TypeError) as exc:
        raise HTTPException(status_code=400, detail="Not a valid image.") from exc
    if not data.startswith(PNG_MAGIC) or len(data) > MAX_BYTES:
        raise HTTPException(status_code=400, detail="Not a valid PNG image.")
    now = time.time()
    _prune(now)
    token = secrets.token_urlsafe(16)
    _staged[token] = (now, _safe_name(body.filename), data)
    return {"id": token, "url": f"/api/share/{token}"}


@router.get("/{token}")
async def download_png(token: str) -> Response:
    item = _staged.get(token)
    if item is None or time.time() - item[0] > TTL_SEC:
        raise HTTPException(status_code=404, detail="This image has expired. Make it again.")
    _t, name, data = item
    return Response(
        content=data,
        media_type="image/png",
        headers={"Content-Disposition": f'attachment; filename="{name}"', "Cache-Control": "no-store"},
    )
