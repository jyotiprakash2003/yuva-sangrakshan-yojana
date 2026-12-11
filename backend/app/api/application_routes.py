"""v7 Applications register API ("File Movement"): stages after Apply, check-ins, follow-ups, stats."""

from __future__ import annotations

import asyncio
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from app.api.routes import require_auth
from app.applications import service
from app.events.bus import event_bus

router = APIRouter(prefix="/api", tags=["applications"], dependencies=[Depends(require_auth)])

Stage = Literal[
    "applied", "replied", "assessment", "interview", "offer", "accepted",
    "rejected", "ghosted", "withdrawn", "scam",
]
CheckinAnswer = Literal["not_yet", "replied", "assessment", "interview", "offer", "rejected", "withdrawn"]
Desk = Literal["applied", "replied", "interview", "offer", "closed"]


class EventCreate(BaseModel):
    stage: Stage
    occurred_at: str | None = Field(default=None, max_length=40)
    note: str = Field(default="", max_length=500)


class MetaPatch(BaseModel):
    applied_via: str | None = Field(default=None, max_length=40)
    resume_version_id: str | None = Field(default=None, max_length=80)


class CheckinAnswerBody(BaseModel):
    answer: CheckinAnswer


def _http(exc: service.ApplicationError) -> HTTPException:
    return HTTPException(status_code=404 if isinstance(exc, service.NotFound) else 400, detail=str(exc))


async def _changed(job_id: str) -> None:
    await event_bus.publish("application_changed", {"job_id": job_id})


@router.get("/applications")
async def list_applications(desk: Desk | None = Query(None), q: str | None = Query(None, max_length=200)) -> dict[str, Any]:
    items = await asyncio.to_thread(service.list_applications, desk, q)
    return {"items": items, "total": len(items)}


@router.get("/applications/stats")
async def application_stats() -> dict[str, Any]:
    return await asyncio.to_thread(service.stats)


@router.get("/applications/checkins")
async def list_checkins() -> dict[str, Any]:
    items = await asyncio.to_thread(service.due_checkins)
    return {"items": items, "total": len(items)}


@router.get("/applications/{job_id}")
async def get_application(job_id: str) -> dict[str, Any]:
    try:
        app_out = await asyncio.to_thread(service.get_application, job_id)
    except service.ApplicationError as exc:
        raise _http(exc) from exc
    return {"application": app_out}


@router.post("/applications/{job_id}/events")
async def add_event(job_id: str, body: EventCreate) -> dict[str, Any]:
    try:
        out = await asyncio.to_thread(
            service.record_stage, job_id, body.stage, occurred_at=body.occurred_at, note=body.note
        )
    except service.ApplicationError as exc:
        raise _http(exc) from exc
    await _changed(job_id)
    return {"application": out}


@router.delete("/applications/events/{event_id}")
async def delete_event(event_id: str) -> dict[str, Any]:
    try:
        out = await asyncio.to_thread(service.delete_event, event_id)
    except service.ApplicationError as exc:
        raise _http(exc) from exc
    if out:
        await _changed(out["job_id"])
    return {"application": out}


@router.patch("/applications/{job_id}/meta")
async def patch_meta(job_id: str, body: MetaPatch) -> dict[str, Any]:
    try:
        out = await asyncio.to_thread(
            service.update_meta, job_id, applied_via=body.applied_via, resume_version_id=body.resume_version_id
        )
    except service.ApplicationError as exc:
        raise _http(exc) from exc
    return {"application": out}


@router.post("/applications/{job_id}/checkin")
async def answer_checkin(job_id: str, body: CheckinAnswerBody) -> dict[str, Any]:
    try:
        out = await asyncio.to_thread(service.answer_checkin, job_id, body.answer)
    except service.ApplicationError as exc:
        raise _http(exc) from exc
    await _changed(job_id)
    return {"application": out}


@router.post("/applications/{job_id}/follow-up")
async def create_follow_up(job_id: str) -> dict[str, Any]:
    try:
        draft = await service.generate_follow_up(job_id)
    except service.ApplicationError as exc:
        raise _http(exc) from exc
    return {"follow_up": draft}
