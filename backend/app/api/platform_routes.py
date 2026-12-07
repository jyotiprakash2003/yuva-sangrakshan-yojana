"""v6 platform routes: OS info for UI copy, digest notification toggle/test, removing the daily task."""

from __future__ import annotations

import asyncio
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.api.routes import require_auth
from app.config import APP_VERSION, DATA_DIR
from app.platform import platform_name
from app.platform.digest import digest_enabled, set_digest_enabled

router = APIRouter(prefix="/api", tags=["platform"])

_LABELS: dict[str, dict[str, str]] = {
    "windows": {
        "os_label": "Windows",
        "tray_label": "system tray",
        "startup_label": "Start on Windows startup",
        "startup_hint": "Also manageable in Windows Task Manager → Startup apps.",
        "scheduler_label": "Windows Task Scheduler",
        "task_label": "Windows Task",
        "vault_label": "Windows DPAPI",
    },
    "macos": {
        "os_label": "macOS",
        "tray_label": "menu bar",
        "startup_label": "Open at login",
        "startup_hint": "Turn off any time in System Settings → General → Login Items.",
        "scheduler_label": "macOS launchd (LaunchAgent)",
        "task_label": "macOS LaunchAgent",
        "vault_label": "macOS Keychain",
    },
}


class NotificationSettings(BaseModel):
    digest_notifications_enabled: bool


@router.get("/platform/info")  # public: onboarding copy is needed before sign-in (localhost-only server)
async def get_platform_info() -> dict[str, Any]:
    name = platform_name()
    labels = _LABELS.get(name, _LABELS["windows"] | {"os_label": "Linux", "scheduler_label": "not available"})
    return {
        "platform": name,
        "app_version": APP_VERSION,
        "data_dir": str(DATA_DIR),
        "logs_dir": str(DATA_DIR),
        "beta": name == "macos",
        **labels,
    }


@router.get("/platform/notifications", dependencies=[Depends(require_auth)])
async def get_notification_settings() -> dict[str, bool]:
    return {"digest_notifications_enabled": digest_enabled()}


@router.patch("/platform/notifications", dependencies=[Depends(require_auth)])
async def patch_notification_settings(body: NotificationSettings) -> dict[str, bool]:
    set_digest_enabled(body.digest_notifications_enabled)
    return {"digest_notifications_enabled": digest_enabled()}


@router.post("/platform/notifications/test", dependencies=[Depends(require_auth)])
async def send_test_notification() -> dict[str, bool]:
    from app.platform.notify import notify

    ok = await asyncio.to_thread(
        notify,
        "Morning digest is on",
        "This is how new matches will appear after each Morning Hunt.",
    )
    return {"sent": ok}


@router.delete("/automations/register-task", dependencies=[Depends(require_auth)])
async def unregister_scheduled_task() -> dict[str, Any]:
    from app.platform.windows_tasks import unregister_daily_scheduled_task

    try:
        return await asyncio.to_thread(unregister_daily_scheduled_task)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))
