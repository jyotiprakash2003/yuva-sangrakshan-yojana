"""FastAPI application entrypoint for Yuva Sangrakshan Yojana (Desktop Edition)."""

from __future__ import annotations

import asyncio
import logging
import mimetypes
from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncIterator

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from app.api.routes import router as api_router
from app.api.ats_routes import router as ats_router  # v6 ats
from app.config import APP_NAME, APP_VERSION, DATA_DIR, FRONTEND_OUT_DIR
from app.db.database import get_connection, init_db
from app.events.bus import event_bus
from app.pipeline.scheduler import start_background_scheduler, stop_background_scheduler
from app.platform.windows_startup import ensure_default_windows_startup

logger = logging.getLogger(__name__)


def _startup_recovery() -> None:
    """Recover stale working/running rows after crashes and prepare sandbox_cwd."""
    (DATA_DIR / "sandbox_cwd").mkdir(parents=True, exist_ok=True)

    from app.platform.headless_lock import is_headless_hunt_running

    if is_headless_hunt_running():
        # A Windows Task Scheduler hunt is mid-run in another process: its rows and temp
        # prompt files are live, not stale. Leave them alone.
        logger.info("Headless scheduled hunt in progress; skipping startup recovery")
        return

    conn = get_connection()
    try:
        conn.execute(
            """
            UPDATE agents
            SET status = 'sleeping', current_task = '', updated_at = datetime('now')
            WHERE status = 'working'
            """
        )
        conn.execute(
            """
            UPDATE hunt_runs
            SET status = 'failed',
                current_step = 'failed',
                error_message = 'Interrupted by server restart',
                finished_at = datetime('now')
            WHERE status = 'running'
            """
        )
        conn.commit()
    finally:
        conn.close()

    tmp_prompts_dir = DATA_DIR / "tmp_prompts"
    if tmp_prompts_dir.is_dir():
        for entry in tmp_prompts_dir.iterdir():
            if entry.is_file():
                try:
                    entry.unlink(missing_ok=True)
                except OSError:
                    logger.warning("Failed to remove stale temp prompt file: %s", entry)

    (DATA_DIR / "sandbox_cwd").mkdir(parents=True, exist_ok=True)


async def _startup_model_sync() -> None:
    """Match agent models to the user's CLI plan without delaying app startup."""
    from app.db.database import get_all_agents
    from app.harness.model_selection import sync_agent_models, summarize

    await asyncio.sleep(3)
    try:
        changes = await asyncio.to_thread(sync_agent_models)
    except Exception:
        logger.exception("Startup model sync failed")
        return
    if not changes:
        return
    logger.info("Startup model sync: %s", summarize(changes))
    for a in get_all_agents():
        await event_bus.publish(
            "agent_status",
            {
                "agent_id": a["id"],
                "status": a["status"],
                "current_task": a["current_task"],
                "last_error": a["last_error"],
                "cli_provider": a["cli_provider"],
                "model_id": a["model_id"],
            },
        )


async def _startup_scam_backfill() -> None:
    """v6 Scam shield: assess jobs saved before v6 (or by other paths) once, off the startup path."""
    from app.scrapers.india_prefilter import backfill_scam_risk

    await asyncio.sleep(2)
    try:
        n = await asyncio.to_thread(backfill_scam_risk)
        if n:
            logger.info("Scam shield backfill assessed %d job(s)", n)
    except Exception:
        logger.exception("Scam shield backfill failed")


async def _startup_ghost_backfill() -> None:
    """v7 Ghost-job signals: assess jobs saved before v7 once, off the startup path."""
    from app.scrapers.ghost_signals import backfill

    await asyncio.sleep(4)
    try:
        n = await asyncio.to_thread(backfill)
        if n:
            logger.info("Ghost-job backfill assessed %d job(s)", n)
    except Exception:
        logger.exception("Ghost-job backfill failed")


def _start_update_checks() -> "asyncio.Task[None] | None":
    """v6.1.0: tidy up after an update, then check for new versions in the background."""
    import os

    from app.updates import service as update_service

    try:
        outcome = update_service.cleanup_after_update()
        if outcome.get("result") != "none":
            logger.info("Update cleanup: %s", outcome)
    except Exception:
        logger.exception("Update cleanup failed")
    if os.environ.get("YSY_SMOKE_TEST") == "1":
        return None
    from app.api.update_routes import background_update_checks

    return asyncio.create_task(background_update_checks(), name="ysy_update_checks")


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    init_db()
    _startup_recovery()
    ensure_default_windows_startup()
    event_bus.set_loop(asyncio.get_running_loop())
    start_background_scheduler()
    model_sync_task = asyncio.create_task(_startup_model_sync(), name="ysy_model_sync")
    scam_backfill_task = asyncio.create_task(_startup_scam_backfill(), name="ysy_scam_backfill")  # v6 Scam shield
    ghost_backfill_task = asyncio.create_task(_startup_ghost_backfill(), name="ysy_ghost_backfill")  # v7
    update_task = _start_update_checks()  # v6.1.0 in-app updates
    try:
        yield
    finally:
        model_sync_task.cancel()
        scam_backfill_task.cancel()
        ghost_backfill_task.cancel()
        if update_task is not None:
            update_task.cancel()
        await stop_background_scheduler()
        event_bus.shutdown()


app = FastAPI(
    title=APP_NAME,
    version=APP_VERSION,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:18420",
        "http://127.0.0.1:18420",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router)
from app.api.mcp_routes import router as mcp_router  # noqa: E402  # v6 MCP: settings + connect endpoints
app.include_router(mcp_router)  # v6 MCP
from app.api.india_routes import router as india_router  # noqa: E402  v6 India: scam shield + location presets

app.include_router(india_router)
app.include_router(ats_router)  # v6 ats: readiness, job fit, paste any job
from app.api.platform_routes import router as platform_router  # noqa: E402  v6 mac/platform: OS info, digest toggle, unregister task

app.include_router(platform_router)  # v6 mac/platform
from app.api.update_routes import router as update_router  # noqa: E402  v6.1.0 in-app updates

app.include_router(update_router)
from app.api.application_routes import router as application_router  # noqa: E402  v7 Applications register

app.include_router(application_router)
from app.api.share_routes import router as share_router  # noqa: E402  v7 Share cards

app.include_router(share_router)


@app.get("/", include_in_schema=False)
@app.get("/{full_path:path}", include_in_schema=False)
async def serve_desktop_frontend(full_path: str = "") -> FileResponse:
    """Serve the static Next.js export cleanly inside the standalone desktop binary."""
    if full_path.startswith("api/") or full_path == "api":
        raise HTTPException(status_code=404, detail="API route not found.")

    out_root = FRONTEND_OUT_DIR.resolve()
    if not out_root.is_dir():
        raise HTTPException(
            status_code=503,
            detail=f"Desktop frontend export directory not found at {out_root}.",
        )

    rel = full_path.strip("/")
    candidates: list[Path] = []
    if not rel:
        candidates.append(out_root / "index.html")
    else:
        candidates.append(out_root / rel)
        candidates.append(out_root / rel / "index.html")
        candidates.append(out_root / f"{rel}.html")
        candidates.append(out_root / "index.html")

    for candidate in candidates:
        try:
            resolved = candidate.resolve()
            if not resolved.is_relative_to(out_root):
                continue
            if resolved.is_file():
                media_type, _ = mimetypes.guess_type(str(resolved))
                return FileResponse(str(resolved), media_type=media_type)
        except OSError:
            continue

    raise HTTPException(status_code=404, detail="Frontend asset not found.")
