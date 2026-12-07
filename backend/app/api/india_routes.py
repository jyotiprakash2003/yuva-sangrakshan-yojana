"""v6 India routes: scam-shield check and location presets (included in main.py with one line)."""

from __future__ import annotations

import asyncio
from typing import Any

from fastapi import APIRouter, Depends, HTTPException

from app.api.routes import require_auth
from app.scrapers.india_prefilter import assess_and_store_job
from app.scrapers.scam_shield import NEVER_PAY_NOTE

router = APIRouter(prefix="/api")

# Shown in the profile/onboarding location picker. "expands_to" is what gets added to preferred_locations.
LOCATION_PRESETS: list[dict[str, Any]] = [
    {"id": "bhubaneswar", "label": "Bhubaneswar", "expands_to": ["Bhubaneswar"]},
    {
        "id": "all_odisha",
        "label": "All Odisha",
        "expands_to": ["Odisha", "Bhubaneswar", "Cuttack", "Rourkela", "Berhampur", "Sambalpur", "Balasore"],
    },
    {"id": "remote_india", "label": "Remote (India)", "expands_to": ["Remote (India)"]},
    {
        "id": "tech_hubs",
        "label": "Bengaluru + Hyderabad + Pune (tech hubs)",
        "expands_to": ["Bengaluru", "Hyderabad", "Pune"],
    },
]


@router.get("/india/location-presets", dependencies=[Depends(require_auth)])
async def get_location_presets() -> dict[str, Any]:
    return {"items": LOCATION_PRESETS}


@router.post("/jobs/{job_id}/scam-check", dependencies=[Depends(require_auth)])
async def scam_check_job(job_id: str) -> dict[str, Any]:
    """Re-run the scam shield for one job (e.g. after it was pasted) and store the result."""
    result = await asyncio.to_thread(assess_and_store_job, job_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Job not found.")
    risk, reasons = result
    return {"job_id": job_id, "scam_risk": risk, "scam_flags": reasons, "note": NEVER_PAY_NOTE}
