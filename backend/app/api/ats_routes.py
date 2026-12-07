"""v6 ATS routes: ATS Readiness, Job Fit and Paste-any-job (all under /api, same auth)."""

from __future__ import annotations

import asyncio
from typing import Any

from fastapi import APIRouter, Body, Depends, HTTPException
from pydantic import BaseModel, Field

from app.api.routes import require_auth
from app.ats import service
from app.ats.paste import PasteError, fetch_url, parse_job_html, parse_job_text

router = APIRouter(prefix="/api", dependencies=[Depends(require_auth)])


class PasteJobRequest(BaseModel):
    url: str | None = Field(default=None, max_length=2000)
    text: str | None = Field(default=None, max_length=60000)
    title: str | None = Field(default=None, max_length=240)
    company: str | None = Field(default=None, max_length=160)
    location: str | None = Field(default=None, max_length=160)


@router.get("/ats/readiness")
async def get_ats_readiness() -> dict[str, Any]:
    result = await asyncio.to_thread(service.get_readiness)
    if result is None:
        raise HTTPException(status_code=409, detail="Upload your resume on the Profile page to get an ATS Readiness score.")
    return result


@router.post("/ats/readiness")
async def recompute_ats_readiness() -> dict[str, Any]:
    result = await asyncio.to_thread(service.get_readiness, True)
    if result is None:
        raise HTTPException(status_code=409, detail="Upload your resume on the Profile page to get an ATS Readiness score.")
    # Readiness feeds the parseability part of every Job Fit, so refresh ledger scores too.
    await asyncio.to_thread(service.ensure_fit_scores)
    return result


@router.get("/jobs/{job_id}/fit")
async def get_job_fit(job_id: str) -> dict[str, Any]:
    try:
        return await asyncio.to_thread(service.get_job_fit, job_id)
    except service.JobNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except service.NoResumeError as exc:
        raise HTTPException(status_code=409, detail=str(exc))


@router.post("/jobs/{job_id}/fit")
async def run_deep_job_fit(job_id: str) -> dict[str, Any]:
    try:
        return await service.run_deep_fit(job_id)
    except service.JobNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except service.NoResumeError as exc:
        raise HTTPException(status_code=409, detail=str(exc))


@router.post("/jobs/paste")
async def paste_job(body: PasteJobRequest = Body(...)) -> dict[str, Any]:
    url = (body.url or "").strip()
    text = (body.text or "").strip()
    if not url and not text:
        raise HTTPException(status_code=422, detail="Paste a job link or the job description text.")
    try:
        if text:
            fields = parse_job_text(text)
            if url and not fields.get("apply_url"):
                fields["apply_url"] = url
        else:
            final_url, html = await fetch_url(url)
            fields = parse_job_html(html, final_url)
            if len(fields.get("description_raw") or "") < 150:
                raise PasteError(
                    "Couldn't read the job description from that page (it may need a login). "
                    "Copy the job description and paste it as text instead."
                )
        for key in ("title", "company", "location"):
            override = (getattr(body, key) or "").strip()
            if override:
                fields[key] = override
        job, _dup = await asyncio.to_thread(service.create_pasted_job, fields)
        # v6 India: scam-check pasted jobs right away instead of waiting for the startup backfill
        if job.get("id"):
            from app.scrapers.india_prefilter import assess_and_store_job

            assessed = await asyncio.to_thread(assess_and_store_job, job["id"])
            if assessed:
                job["scam_risk"], job["scam_flags"] = assessed
        return job
    except PasteError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
