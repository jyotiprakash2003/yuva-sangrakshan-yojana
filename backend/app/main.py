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
from app.config import APP_NAME, APP_VERSION, DATA_DIR, FRONTEND_OUT_DIR
from app.db.database import get_connection, init_db
from app.events.bus import event_bus

logger = logging.getLogger(__name__)


def _startup_recovery() -> None:
    """Recover stale working/running rows after crashes and prepare sandbox_cwd."""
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


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    init_db()
    _startup_recovery()
    event_bus.set_loop(asyncio.get_running_loop())
    try:
        yield
    finally:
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
