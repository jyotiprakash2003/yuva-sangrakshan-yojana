"""v6.1.0 in-app update endpoints (auth required)."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.api.routes import require_auth
from app.db.database import set_setting
from app.updates import service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/update", tags=["updates"], dependencies=[Depends(require_auth)])


class SkipBody(BaseModel):
    version: str


class SettingsBody(BaseModel):
    check_enabled: bool


@router.get("/status")
async def update_status() -> dict[str, Any]:
    return await asyncio.to_thread(service.get_status)


@router.post("/check")
async def update_check() -> dict[str, Any]:
    await asyncio.to_thread(service.check_for_update, True)
    return await asyncio.to_thread(service.get_status)


@router.post("/download")
async def update_download() -> dict[str, Any]:
    result = await asyncio.to_thread(service.start_download)
    if not result.get("ok"):
        raise HTTPException(status_code=409, detail=result.get("reason", "cannot_download"))
    return await asyncio.to_thread(service.get_status)


@router.post("/install")
async def update_install() -> dict[str, Any]:
    result = await asyncio.to_thread(service.install_update)
    if not result.get("ok"):
        raise HTTPException(status_code=409, detail=result.get("reason", "cannot_install"))
    return result


@router.post("/skip")
async def update_skip(body: SkipBody) -> dict[str, Any]:
    result = await asyncio.to_thread(service.skip_version, body.version)
    if not result.get("ok"):
        raise HTTPException(status_code=409, detail=result.get("reason", "cannot_skip"))
    return result


@router.put("/settings")
async def update_settings(body: SettingsBody) -> dict[str, Any]:
    await asyncio.to_thread(set_setting, "update_check_enabled", "true" if body.check_enabled else "false")
    return await asyncio.to_thread(service.get_status)


@router.post("/whats-new/seen")
async def whats_new_seen() -> dict[str, bool]:
    await asyncio.to_thread(service.clear_just_installed)
    return {"ok": True}


async def background_update_checks(first_delay: float = 60.0) -> None:
    """Check 60 s after launch, then hourly (the service throttles real fetches to every 12 h)."""
    await asyncio.sleep(first_delay)
    while True:
        try:
            result = await asyncio.to_thread(service.check_for_update)
            if result.get("checked"):
                await asyncio.to_thread(service.maybe_notify, result)
        except Exception:
            logger.exception("Background update check failed")
        await asyncio.sleep(3600)


@router.get("/features")
async def get_features() -> dict[str, bool]:
    """v7 kill switches from the cached latest.json (defaults when absent)."""
    from app.features import all_features

    return all_features()
