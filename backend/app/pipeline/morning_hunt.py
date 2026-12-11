"""Morning Hunt Pipeline: Collector Sahab -> Deduplicator -> Vidhayak Ji -> Ask Me Inbox."""

from __future__ import annotations

import asyncio
import json
import logging
import sqlite3
import uuid
from contextlib import contextmanager
from typing import Any, Iterator

from app.agents.collector_sahab import expand_search_queries
from app.agents.vidhayak_ji import apply_classifications_to_db, classify_jobs_batch
from app.db.database import get_connection, get_profile_dict
from app.events.bus import event_bus
from app.scrapers.ats_scraper import scrape_ats_sources
from app.scrapers.feed_scraper import scrape_feed_sources
from app.scrapers.jobspy_scraper import enrich_linkedin_applicants, scrape_jobspy_jobs
from app.scrapers import india_prefilter  # v6 India: pre-filter, ATS filter, scam shield storage
from app.scrapers.jobspy_scraper import default_country_for_profile, enrich_linkedin_jobs  # v6 India
from app.scrapers.normalizer import is_safe_http_url, soft_dedupe_key

logger = logging.getLogger(__name__)


@contextmanager
def _db_session() -> Iterator[sqlite3.Connection]:
    ctx = get_connection()
    if isinstance(ctx, sqlite3.Connection):
        try:
            with ctx:
                yield ctx
        finally:
            ctx.close()
    else:
        with ctx as conn:
            yield conn


def _row_to_hunt_run_out(row: sqlite3.Row) -> dict[str, Any]:
    try:
        source_counts = json.loads(row["source_counts_json"] or "{}")
    except Exception:
        source_counts = {}
    try:
        warnings = json.loads(row["warnings_json"] or "[]")
    except Exception:
        warnings = []

    return {
        "id": row["id"],
        "trigger_type": row["trigger_type"],
        "status": row["status"],
        "current_step": row["current_step"],
        "hours_old": row["hours_old"],
        "jobs_found": row["jobs_found"],
        "jobs_new": row["jobs_new"],
        "duplicates_skipped": row["duplicates_skipped"],
        "ask_me_created": row["ask_me_created"],
        "source_counts": source_counts if isinstance(source_counts, dict) else {},
        "warnings": warnings if isinstance(warnings, list) else [],
        "error_message": row["error_message"],
        "started_at": row["started_at"],
        "finished_at": row["finished_at"],
    }


async def _set_collector_status(status: str, current_task: str = "", last_error: str = "") -> None:
    """Update collector_sahab status in SQLite and broadcast agent_status SSE."""
    cli_provider = "antigravity"
    model_id = ""
    try:
        with _db_session() as conn:
            conn.execute(
                """
                UPDATE agents
                SET status = ?,
                    current_task = ?,
                    last_error = ?,
                    last_active_at = CASE WHEN ? = 'working' THEN datetime('now') ELSE last_active_at END,
                    updated_at = datetime('now')
                WHERE id = 'collector_sahab'
                """,
                (status, current_task[:200], last_error[:400], status),
            )
            row = conn.execute(
                "SELECT cli_provider, model_id FROM agents WHERE id = 'collector_sahab'"
            ).fetchone()
            if row is not None:
                cli_provider = row["cli_provider"]
                model_id = row["model_id"]
    except Exception:
        pass

    await event_bus.publish(
        "agent_status",
        {
            "agent_id": "collector_sahab",
            "status": status,
            "current_task": current_task,
            "last_error": last_error,
            "cli_provider": cli_provider,
            "model_id": model_id,
        },
    )


async def _update_and_emit(
    run_id: str,
    *,
    status: str,
    current_step: str,
    jobs_found: int,
    jobs_new: int,
    duplicates_skipped: int,
    ask_me_created: int,
    source_counts: dict[str, int],
    warnings: list[str],
    error_message: str = "",
    mark_finished: bool = False,
) -> dict[str, Any]:
    with _db_session() as conn:
        if mark_finished:
            conn.execute(
                """
                UPDATE hunt_runs
                SET status = ?,
                    current_step = ?,
                    jobs_found = ?,
                    jobs_new = ?,
                    duplicates_skipped = ?,
                    ask_me_created = ?,
                    source_counts_json = ?,
                    warnings_json = ?,
                    error_message = ?,
                    finished_at = datetime('now')
                WHERE id = ?
                """,
                (
                    status,
                    current_step,
                    jobs_found,
                    jobs_new,
                    duplicates_skipped,
                    ask_me_created,
                    json.dumps(source_counts),
                    json.dumps(warnings),
                    error_message[:1000],
                    run_id,
                ),
            )
        else:
            conn.execute(
                """
                UPDATE hunt_runs
                SET status = ?,
                    current_step = ?,
                    jobs_found = ?,
                    jobs_new = ?,
                    duplicates_skipped = ?,
                    ask_me_created = ?,
                    source_counts_json = ?,
                    warnings_json = ?,
                    error_message = ?
                WHERE id = ?
                """,
                (
                    status,
                    current_step,
                    jobs_found,
                    jobs_new,
                    duplicates_skipped,
                    ask_me_created,
                    json.dumps(source_counts),
                    json.dumps(warnings),
                    error_message[:1000],
                    run_id,
                ),
            )
        row = conn.execute("SELECT * FROM hunt_runs WHERE id = ?", (run_id,)).fetchone()

    await event_bus.publish(
        "hunt_progress",
        {
            "run_id": run_id,
            "status": status,
            "current_step": current_step,
            "jobs_found": jobs_found,
            "jobs_new": jobs_new,
            "duplicates_skipped": duplicates_skipped,
            "ask_me_created": ask_me_created,
            "warnings": warnings,
        },
    )
    return _row_to_hunt_run_out(row)


def _merge_counts(target: dict[str, int], addition: dict[str, int]) -> None:
    for key, val in addition.items():
        target[key] = target.get(key, 0) + int(val)


async def _run_morning_hunt_impl(
    run_id: str,
    trigger_type: str = "manual",
    hours_old: int = 24,
    skip_jobspy: bool = False,
    skip_llm: bool = False,
    max_jobs_per_source: int = 30,
) -> dict[str, Any]:
    """
    Orchestrate the full Morning Hunt pipeline:
      1. scraping (Collector Sahab expansion + Layer 1/2/3 scrapers)
      2. deduplicating (exact dedupe_hash + 14-day cross-source soft dedupe)
      3. classifying (Vidhayak Ji batched classification + ask_me_items creation)
      4. ready (final status + SSE broadcast)
    """
    if trigger_type not in ("manual", "scheduled_8am", "smoke_test"):
        trigger_type = "manual"

    with _db_session() as conn:
        conn.execute(
            """
            INSERT OR IGNORE INTO hunt_runs (id, trigger_type, status, current_step, hours_old)
            VALUES (?, ?, 'running', 'initializing', ?)
            """,
            (run_id, trigger_type, int(hours_old)),
        )

    jobs_found = 0
    jobs_new = 0
    duplicates_skipped = 0
    ask_me_created = 0
    source_counts: dict[str, int] = {}
    warnings: list[str] = []
    india_notes: list[str] = []  # v6 India: informational hunt-log lines (never mark a run 'partial')
    ats_filter_stats: dict[str, int] = {}  # v6 India

    try:
        # ── Step 1: Scraping ────────────────────────────────────────────────
        await _update_and_emit(
            run_id,
            status="running",
            current_step="scraping",
            jobs_found=0,
            jobs_new=0,
            duplicates_skipped=0,
            ask_me_created=0,
            source_counts=source_counts,
            warnings=warnings,
        )

        profile = get_profile_dict()
        raw_opp_types = profile.get("opportunity_types") or ["job", "internship"]
        opportunity_types = [t for t in raw_opp_types if t in ("job", "internship")] or ["job", "internship"]
        allowed_opp_types = set(opportunity_types)
        with _db_session() as conn:
            src_rows = conn.execute(
                "SELECT * FROM watchlist_sources WHERE enabled = 1 ORDER BY id ASC"
            ).fetchall()
            watchlist_sources = [dict(r) for r in src_rows]

        expansion, exp_warnings = await expand_search_queries(profile, skip_llm=skip_llm)
        warnings.extend(exp_warnings)

        ats_jobs: list[dict[str, Any]] = []
        feed_jobs: list[dict[str, Any]] = []
        js_jobs: list[dict[str, Any]] = []
        ats_errors: dict[int, str] = {}
        feed_errors: dict[int, str] = {}

        await _set_collector_status("working", "Scraping ATS boards, feeds & job boards")
        try:
            coros: list[Any] = [
                scrape_ats_sources(
                    watchlist_sources,
                    max_jobs_per_source=max_jobs_per_source,
                    hours_old=hours_old,
                    profile=profile,  # v6 India: role/location filter for company boards
                    filter_stats=ats_filter_stats,
                ),
                scrape_feed_sources(
                    watchlist_sources,
                    max_jobs_per_source=max_jobs_per_source,
                    hours_old=hours_old,
                ),
            ]
            if not skip_jobspy:
                coros.append(
                    scrape_jobspy_jobs(
                        search_queries=expansion.get("search_queries") or [],
                        locations=expansion.get("location_queries") or [],
                        hours_old=hours_old,
                        max_jobs_per_source=max_jobs_per_source,
                        opportunity_types=opportunity_types,
                        default_country=default_country_for_profile(profile),  # v6 India
                    )
                )

            gathered = await asyncio.gather(*coros, return_exceptions=True)

            # Layer 2 (ATS)
            if isinstance(gathered[0], BaseException):
                warnings.append(f"ATS scraper crashed: {gathered[0]}")
            else:
                ats_jobs, ats_counts, ats_warnings, ats_errors = gathered[0]
                _merge_counts(source_counts, ats_counts)
                warnings.extend(ats_warnings)

            # Layer 3 (Feeds)
            if isinstance(gathered[1], BaseException):
                warnings.append(f"Feed scraper crashed: {gathered[1]}")
            else:
                feed_jobs, feed_counts, feed_warnings, feed_errors = gathered[1]
                _merge_counts(source_counts, feed_counts)
                warnings.extend(feed_warnings)

            # Layer 1 (JobSpy)
            if not skip_jobspy and len(gathered) > 2:
                if isinstance(gathered[2], BaseException):
                    warnings.append(f"JobSpy scraper crashed: {gathered[2]}")
                else:
                    js_jobs, js_counts, js_warnings = gathered[2]
                    _merge_counts(source_counts, js_counts)
                    warnings.extend(js_warnings)
        finally:
            await _set_collector_status("sleeping", "")

        # Order ATS first so direct ATS postings win cross-source soft deduplication
        raw_scraped: list[dict[str, Any]] = []
        raw_scraped.extend(ats_jobs)
        raw_scraped.extend(feed_jobs)
        raw_scraped.extend(js_jobs)

        # Filter out jobs with invalid/missing apply_url or deselected opportunity types
        all_scraped = [
            job
            for job in raw_scraped
            if job.get("dedupe_hash")
            and is_safe_http_url(job.get("apply_url"))
            and (job.get("opportunity_type") or "job") in allowed_opp_types
        ]
        try:
            # v6 India: one bounded guest request per new LinkedIn job fills description + applicants
            with _db_session() as conn:
                known = india_prefilter.known_dedupe_hashes(conn, (j.get("dedupe_hash") for j in all_scraped))
            await enrich_linkedin_jobs(all_scraped, skip_hashes=known)
        except Exception as exc:
            warnings.append(f"Applicant enrichment skipped: {exc}")
        if ats_filter_stats:  # v6 India
            india_notes.append(
                "Company boards: skipped "
                + ", ".join(f"{v} off-{k}" for k, v in sorted(ats_filter_stats.items()))
                + " openings that don't fit your profile."
            )

        # Record fetch timestamps & errors on watchlist_sources
        source_errors = {**ats_errors, **feed_errors}
        if source_errors:
            with _db_session() as conn:
                for src_id, err_msg in source_errors.items():
                    conn.execute(
                        """
                        UPDATE watchlist_sources
                        SET last_fetched_at = datetime('now'),
                            last_error = ?
                        WHERE id = ?
                        """,
                        (err_msg[:500], src_id),
                    )

        jobs_found = len(all_scraped)

        # ── Step 2: Deduplicating ───────────────────────────────────────────
        await _update_and_emit(
            run_id,
            status="running",
            current_step="deduplicating",
            jobs_found=jobs_found,
            jobs_new=0,
            duplicates_skipped=0,
            ask_me_created=0,
            source_counts=source_counts,
            warnings=warnings,
        )

        new_jobs: list[dict[str, Any]] = []
        seen_hashes_in_run: set[str] = set()

        with _db_session() as conn:
            # Secondary cross-source soft-dedupe set from non-dismissed jobs in last 14 days
            recent_rows = conn.execute(
                """
                SELECT company, title, location, work_mode
                FROM jobs
                WHERE status != 'dismissed'
                  AND scraped_at >= datetime('now', '-14 days')
                """
            ).fetchall()
            recent_soft_keys: set[tuple[str, str, str]] = {
                soft_dedupe_key(
                    r["company"],
                    r["title"],
                    r["location"] or "",
                    r["work_mode"] or "",
                )
                for r in recent_rows
            }

            for job in all_scraped:
                dhash = job["dedupe_hash"]
                if dhash in seen_hashes_in_run:
                    duplicates_skipped += 1
                    continue

                skey = soft_dedupe_key(
                    job.get("company", ""),
                    job.get("title", ""),
                    job.get("location", ""),
                    job.get("work_mode", ""),
                )
                if skey[0] and skey[1] and skey in recent_soft_keys:
                    duplicates_skipped += 1
                    continue

                seen_hashes_in_run.add(dhash)
                job_id = f"job-{uuid.uuid4().hex[:12]}"
                cur = conn.execute(
                    """
                    INSERT OR IGNORE INTO jobs (
                        id, dedupe_hash, title, normalized_role, company, location,
                        work_mode, experience_min, experience_max, seniority, salary_display,
                        opportunity_type, applicants_count, applicants_display,
                        source, source_layer, apply_url, description_raw, description_clean,
                        hunt_run_id, posted_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        job_id,
                        dhash,
                        job["title"],
                        job.get("normalized_role") or job["title"],
                        job["company"],
                        job.get("location", ""),
                        job.get("work_mode", "Unknown"),
                        job.get("experience_min"),
                        job.get("experience_max"),
                        job.get("seniority", "Unknown"),
                        job.get("salary_display", ""),
                        job.get("opportunity_type", "job"),
                        job.get("applicants_count"),
                        job.get("applicants_display", ""),
                        job["source"],
                        job.get("source_layer", "ats"),
                        job["apply_url"],
                        job.get("description_raw", ""),
                        job.get("description_clean", ""),
                        run_id,
                        job.get("posted_at"),
                    ),
                )
                if cur.rowcount == 1:
                    if skey[0] and skey[1]:
                        recent_soft_keys.add(skey)
                    job_record = dict(job)
                    job_record["id"] = job_id
                    new_jobs.append(job_record)
                else:
                    duplicates_skipped += 1

        jobs_new = len(new_jobs)

        # v6 Scam shield: store scam_risk / scam_flags for the new jobs
        try:
            with _db_session() as conn:
                scam_counts = india_prefilter.store_scam_assessments(conn, new_jobs)
            if scam_counts.get("high"):
                india_notes.append(f"Scam shield: {scam_counts['high']} new job(s) look high-risk. Never pay to get a job.")
        except Exception as exc:
            india_notes.append(f"Scam shield skipped: {exc}")

        # ── Step 3: Classifying (Vidhayak Ji) ───────────────────────────────
        await _update_and_emit(
            run_id,
            status="running",
            current_step="classifying",
            jobs_found=jobs_found,
            jobs_new=jobs_new,
            duplicates_skipped=duplicates_skipped,
            ask_me_created=0,
            source_counts=source_counts,
            warnings=warnings,
        )

        if new_jobs:
            # v6 India: clear mismatches skip the LLM (deterministic low score); borderline ones get a note
            llm_jobs, pf_skipped, pf_marks, pf_notes = india_prefilter.split_for_llm(new_jobs, profile)
            india_notes.extend(pf_notes)
            if pf_notes:
                await _update_and_emit(
                    run_id,
                    status="running",
                    current_step="classifying",
                    jobs_found=jobs_found,
                    jobs_new=jobs_new,
                    duplicates_skipped=duplicates_skipped,
                    ask_me_created=0,
                    source_counts=source_counts,
                    warnings=warnings + india_notes,
                )
            classifications, cls_warnings = await classify_jobs_batch(
                llm_jobs,
                profile,
                skip_llm=skip_llm,
            )
            india_prefilter.apply_marks(classifications, pf_marks)
            classifications.extend(india_prefilter.skipped_classifications(pf_skipped, profile))
            warnings.extend(cls_warnings)
            jobs_by_id = {j["id"]: j for j in new_jobs}
            ask_me_created = apply_classifications_to_db(classifications, jobs_by_id)

            if ask_me_created > 0:
                with _db_session() as conn:
                    pending_row = conn.execute(
                        "SELECT COUNT(*) AS cnt FROM ask_me_items WHERE status = 'pending'"
                    ).fetchone()
                    pending_total = int(pending_row["cnt"]) if pending_row else ask_me_created
                await event_bus.publish(
                    "ask_me_created",
                    {"count": ask_me_created, "pending_total": pending_total},
                )

        # v6 ats: quick Job Fit (deterministic, no LLM) for the newly saved + classified jobs
        if new_jobs:
            from app.ats.service import ensure_fit_scores

            await asyncio.to_thread(ensure_fit_scores, [j["id"] for j in new_jobs])

        # v7 Ghost-job signals: repost key + risk for the new jobs (and older copies of the same role)
        from app.features import feature_enabled

        if new_jobs and feature_enabled("ghost_signals"):
            try:
                from app.scrapers import ghost_signals

                with _db_session() as conn:
                    ghost_counts = ghost_signals.refresh_for_jobs(conn, [j["id"] for j in new_jobs])
                if ghost_counts.get("likely"):
                    india_notes.append(f"Lokpal: {ghost_counts['likely']} job(s) look like ghost postings (reposted or stale).")
            except Exception:
                logger.exception("Ghost-job signals failed (hunt continues)")

        # ── Step 4: Ready ───────────────────────────────────────────────────
        if warnings and jobs_found > 0:
            final_status = "partial"
            final_error = ""
        elif warnings and jobs_found == 0:
            final_status = "failed"
            final_error = "; ".join(warnings[:3])
        else:
            final_status = "completed"
            final_error = ""
        warnings.extend(india_notes)  # v6 India: added after the status decision on purpose

        return await _update_and_emit(
            run_id,
            status=final_status,
            current_step="ready",
            jobs_found=jobs_found,
            jobs_new=jobs_new,
            duplicates_skipped=duplicates_skipped,
            ask_me_created=ask_me_created,
            source_counts=source_counts,
            warnings=warnings,
            error_message=final_error,
            mark_finished=True,
        )

    except Exception as exc:
        err_text = str(exc)
        warnings.append(f"Pipeline error: {err_text}")
        return await _update_and_emit(
            run_id,
            status="failed",
            current_step="ready",
            jobs_found=jobs_found,
            jobs_new=jobs_new,
            duplicates_skipped=duplicates_skipped,
            ask_me_created=ask_me_created,
            source_counts=source_counts,
            warnings=warnings,
            error_message=err_text,
            mark_finished=True,
        )


async def _finalize_stopped(run_id: str) -> dict[str, Any]:
    """Mark a user-stopped hunt. Jobs saved before the stop are kept."""
    from app.harness.hunt_control import STOPPED_MESSAGE, STOPPED_STEP

    with _db_session() as conn:
        conn.execute(
            """
            UPDATE hunt_runs
            SET status = CASE WHEN jobs_new > 0 THEN 'partial' ELSE 'failed' END,
                current_step = ?,
                error_message = ?,
                finished_at = datetime('now')
            WHERE id = ? AND status = 'running'
            """,
            (STOPPED_STEP, STOPPED_MESSAGE, run_id),
        )
        row = conn.execute("SELECT * FROM hunt_runs WHERE id = ?", (run_id,)).fetchone()
    try:
        await _set_collector_status("sleeping", "")
    except Exception:
        pass
    out = _row_to_hunt_run_out(row) if row is not None else {"id": run_id, "status": "failed"}
    await event_bus.publish(
        "hunt_progress",
        {
            "run_id": run_id,
            "status": out.get("status", "failed"),
            "current_step": STOPPED_STEP,
            "jobs_found": out.get("jobs_found", 0),
            "jobs_new": out.get("jobs_new", 0),
            "duplicates_skipped": out.get("duplicates_skipped", 0),
            "ask_me_created": out.get("ask_me_created", 0),
            "warnings": out.get("warnings", []),
            "error_message": STOPPED_MESSAGE,
        },
    )
    return out


async def run_morning_hunt(
    run_id: str,
    trigger_type: str = "manual",
    hours_old: int = 24,
    skip_jobspy: bool = False,
    skip_llm: bool = False,
    max_jobs_per_source: int = 30,
) -> dict[str, Any]:
    """Run the Morning Hunt pipeline; it can be stopped any time via hunt_control.request_stop()."""
    from app.harness import hunt_control

    task = asyncio.current_task()
    token = hunt_control.register_hunt(run_id, task)
    watcher = asyncio.create_task(hunt_control.watch_for_stop(run_id), name=f"hunt-stop-watch-{run_id}")
    try:
        return await _run_morning_hunt_impl(
            run_id=run_id,
            trigger_type=trigger_type,
            hours_old=hours_old,
            skip_jobspy=skip_jobspy,
            skip_llm=skip_llm,
            max_jobs_per_source=max_jobs_per_source,
        )
    except asyncio.CancelledError:
        if not hunt_control.is_stop_requested(run_id):
            raise  # app shutdown etc. -> let cancellation propagate
        # User asked to stop: swallow this cancellation so the caller (API task / scheduler loop) carries on
        if task is not None:
            while task.uncancel() > 0:
                pass
        return await _finalize_stopped(run_id)
    finally:
        watcher.cancel()
        hunt_control.unregister_hunt(run_id, token)
        from app.platform.digest import notify_hunt_digest  # v6 digest: "N new matches today" notification

        notify_hunt_digest(run_id)  # v6 digest: never raises; no-op unless the hunt saved new jobs
