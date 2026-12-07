"""v6 MCP: settings + one-click connect endpoints for "Use YSY inside Claude (MCP)"."""

from __future__ import annotations

import asyncio
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.api.routes import require_auth
from app.db.database import get_setting, set_setting
from app import mcp_clients

router = APIRouter(prefix="/api/mcp", dependencies=[Depends(require_auth)])

WRITE_SETTING_KEY = "mcp_write_enabled"

ConnectableClient = Literal["claude_code", "antigravity"]


class McpSettingsPatch(BaseModel):
    write_enabled: bool


def _write_enabled() -> bool:
    return get_setting(WRITE_SETTING_KEY, "false").strip().lower() == "true"


def _status_payload() -> dict[str, Any]:
    spec = mcp_clients.server_launch_spec()
    return {
        "server_name": mcp_clients.SERVER_NAME,
        "write_enabled": _write_enabled(),
        "launch": spec,
        "desktop_snippet": mcp_clients.desktop_snippet(spec),
        "claude_code_command": mcp_clients.claude_code_manual_command(spec),
        "clients": mcp_clients.all_client_states(),
    }


@router.get("/status")
async def get_mcp_status() -> dict[str, Any]:
    return await asyncio.to_thread(_status_payload)


@router.put("/settings")
async def put_mcp_settings(body: McpSettingsPatch) -> dict[str, Any]:
    set_setting(WRITE_SETTING_KEY, "true" if body.write_enabled else "false")
    return {"write_enabled": _write_enabled()}


def _connect(client: str) -> dict[str, Any]:
    if client == "claude_code":
        return mcp_clients.connect_claude_code()
    return mcp_clients.connect_antigravity()


def _disconnect(client: str) -> dict[str, Any]:
    if client == "claude_code":
        return mcp_clients.disconnect_claude_code()
    return mcp_clients.disconnect_antigravity()


@router.post("/connect/{client}")
async def connect_mcp_client(client: ConnectableClient) -> dict[str, Any]:
    try:
        result = await asyncio.to_thread(_connect, client)
    except mcp_clients.McpConfigError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return {**result, "status": await asyncio.to_thread(_status_payload)}


@router.post("/disconnect/{client}")
async def disconnect_mcp_client(client: ConnectableClient) -> dict[str, Any]:
    try:
        result = await asyncio.to_thread(_disconnect, client)
    except mcp_clients.McpConfigError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return {**result, "status": await asyncio.to_thread(_status_payload)}
