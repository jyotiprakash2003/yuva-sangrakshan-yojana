"""Pick each agent's model from what the user's own CLI plan actually allows.

* Antigravity: `agy models` lists only the models the signed-in account is entitled to
  (a free account does not list Neon/Carbon), so that live list is the source of truth.
* Claude Code: the plan comes from `subscriptionType` in the local Claude login file.
  Only that single field is read; tokens are never read, logged, or sent anywhere.

Roles: PA Sir writes (strongest model), Vidhayak Ji classifies many jobs (balanced),
Collector Sahab expands search queries (cheapest/fastest).

Models the user picked by hand are "pinned" and are only replaced when the plan no
longer includes them.
"""

from __future__ import annotations

import json
import logging
import os
import re
from pathlib import Path
from typing import Any

from app.db.database import get_all_agents, get_connection, get_setting, set_setting

logger = logging.getLogger(__name__)

AGENT_IDS = ("vidhayak_ji", "collector_sahab", "pa_sir")
AUTO_PROVIDERS = ("antigravity", "claude_code")

_EFFORT_RANK = {"low": 1, "medium": 2, "high": 3, "xhigh": 4}
# Preferred effort per role, best first
_ROLE_EFFORT_PREFS: dict[str, tuple[str, ...]] = {
    "pa_sir": ("high", "medium", "xhigh", "low"),
    "vidhayak_ji": ("medium", "low", "high", "xhigh"),
    "collector_sahab": ("low", "medium", "high", "xhigh"),
}

# Error text meaning "this model is not usable on this account" (worth switching model)
_MODEL_UNAVAILABLE_RE = re.compile(
    r"unrecognized_model|unknown model|invalid model|model[^.\n]{0,40}not (?:found|available|supported|allowed)"
    r"|not entitled|does not have access to (?:the )?model|no access to model|model_not_found",
    re.IGNORECASE,
)
# Error text meaning "quota/credits used up" (switching model inside the same plan won't help)
_QUOTA_RE = re.compile(
    r"RESOURCE_EXHAUSTED|credits balance is too low|quota|rate.?limit|usage limit|limit reached",
    re.IGNORECASE,
)


def is_model_unavailable_error(error: str) -> bool:
    return bool(error) and bool(_MODEL_UNAVAILABLE_RE.search(error)) and not _QUOTA_RE.search(error)


def is_quota_error(error: str) -> bool:
    return bool(error) and bool(_QUOTA_RE.search(error))


# ---------------------------------------------------------------------------
# Plan detection
# ---------------------------------------------------------------------------


def detect_claude_plan() -> str:
    """Return 'max' | 'team' | 'enterprise' | 'pro' | 'free' | '' (unknown)."""
    candidates = []
    cfg_dir = os.environ.get("CLAUDE_CONFIG_DIR", "").strip()
    if cfg_dir:
        candidates.append(Path(cfg_dir) / ".credentials.json")
    candidates.append(Path.home() / ".claude" / ".credentials.json")
    for path in candidates:
        try:
            if not path.is_file():
                continue
            data = json.loads(path.read_text(encoding="utf-8"))
            oauth = data.get("claudeAiOauth") if isinstance(data, dict) else None
            plan = str((oauth or {}).get("subscriptionType") or "").strip().lower()
            if plan:
                return plan
        except Exception:
            continue
    return ""


def live_antigravity_models(refresh: bool = False) -> list[str]:
    """Model ids from `agy models` for this account; [] if the CLI is missing or the probe failed."""
    from app.harness.antigravity_adapter import AGY_FALLBACK_MODELS
    from app.harness.manager import harness_manager

    adapter = harness_manager.get_adapter("antigravity")
    if not adapter.resolve_binary():
        return []
    models = adapter.list_models(refresh=refresh)
    if not models or models == list(AGY_FALLBACK_MODELS):
        return []  # probe failed -> we only have a hard-coded guess, not the account's real list
    return [str(m.get("id") or "").strip() for m in models if str(m.get("id") or "").strip()]


# ---------------------------------------------------------------------------
# Picking
# ---------------------------------------------------------------------------


def _split_effort(model_id: str) -> tuple[str, str]:
    base, _, tail = model_id.rpartition("-")
    if base and tail in _EFFORT_RANK:
        return base, tail
    return model_id, ""


def pick_antigravity_models(available: list[str]) -> dict[str, str]:
    """Choose a model per agent from the account's live `agy models` list."""
    if not available:
        return {}
    families: dict[str, dict[str, str]] = {}
    family_order: list[str] = []
    for mid in available:
        fam, effort = _split_effort(mid)
        if fam not in families:
            families[fam] = {}
            family_order.append(fam)
        families[fam][effort] = mid

    # Prefer the first Gemini family agy lists (its default for this plan), else the first family.
    primary = next((f for f in family_order if f.startswith("gemini")), family_order[0])
    variants = families[primary]

    picks: dict[str, str] = {}
    for agent_id in AGENT_IDS:
        choice = next((variants[e] for e in _ROLE_EFFORT_PREFS[agent_id] if e in variants), None)
        picks[agent_id] = choice or next(iter(variants.values()))
    return picks


def pick_claude_models(plan: str) -> dict[str, str]:
    """Claude Code aliases always resolve to the newest model of each tier the plan allows."""
    strongest = "opus" if plan in ("max", "team", "enterprise") else "sonnet"
    return {"pa_sir": strongest, "vidhayak_ji": "sonnet", "collector_sahab": "haiku"}


def recommended_models(provider: str, *, refresh: bool = False) -> dict[str, str]:
    if provider == "antigravity":
        return pick_antigravity_models(live_antigravity_models(refresh=refresh))
    if provider == "claude_code":
        return pick_claude_models(detect_claude_plan())
    return {}


# ---------------------------------------------------------------------------
# Pinning + applying
# ---------------------------------------------------------------------------


def _pin_key(agent_id: str) -> str:
    return f"model_pinned_{agent_id}"


def set_model_pinned(agent_id: str, pinned: bool) -> None:
    set_setting(_pin_key(agent_id), "true" if pinned else "false")


def is_model_pinned(agent_id: str) -> bool:
    return get_setting(_pin_key(agent_id), "false").strip().lower() == "true"


def _write_agent_model(agent_id: str, model_id: str) -> None:
    conn = get_connection()
    try:
        conn.execute(
            "UPDATE agents SET model_id = ?, last_error = '', updated_at = datetime('now') WHERE id = ?",
            (model_id, agent_id),
        )
        conn.commit()
    finally:
        conn.close()


def sync_agent_models(*, refresh: bool = False, force_recommend: bool = False) -> list[dict[str, str]]:
    """Make every agent's model one its CLI plan can actually run.

    * A model not in the live list (e.g. Neon on free Antigravity) is always replaced.
    * Unpinned agents get the role recommendation once (first run after install/upgrade),
      or whenever `force_recommend` is set (onboarding / provider switch).
    Returns the changes made: [{agent_id, provider, old, new, reason}].
    """
    first_autoconfig = get_setting("models_autoconfigured_v5", "") != "1"
    changes: list[dict[str, str]] = []
    rec_cache: dict[str, dict[str, str]] = {}
    live_cache: dict[str, list[str]] = {}

    for agent in get_all_agents():
        agent_id = str(agent["id"])
        provider = str(agent["cli_provider"])
        current = str(agent["model_id"])
        if agent_id not in AGENT_IDS or provider not in AUTO_PROVIDERS:
            continue

        if provider not in rec_cache:
            rec_cache[provider] = recommended_models(provider, refresh=refresh)
            live_cache[provider] = live_antigravity_models() if provider == "antigravity" else []
        rec = rec_cache[provider].get(agent_id)
        if not rec:
            continue  # couldn't learn the plan (CLI missing/offline): leave it alone

        live = live_cache[provider]
        unavailable = provider == "antigravity" and bool(live) and current not in live
        if unavailable:
            # `agy models` can occasionally return a partial list; confirm with a fresh probe
            # before replacing a model the user may legitimately have.
            confirm = live_antigravity_models(refresh=True)
            if confirm:
                live_cache[provider] = confirm
                unavailable = current not in confirm
                if not unavailable:
                    continue
        pinned = is_model_pinned(agent_id)

        if unavailable:
            reason = "not included in your Antigravity plan"
        elif not pinned and (first_autoconfig or force_recommend) and current != rec:
            reason = "best match for your plan"
        else:
            continue

        _write_agent_model(agent_id, rec)
        if unavailable and pinned:
            set_model_pinned(agent_id, False)
        changes.append({"agent_id": agent_id, "provider": provider, "old": current, "new": rec, "reason": reason})
        logger.info("Model for %s: %s -> %s (%s)", agent_id, current, rec, reason)

    if rec_cache and any(rec_cache.values()):
        set_setting("models_autoconfigured_v5", "1")
    return changes


def fallback_model_after_error(agent_id: str, provider: str, failed_model: str) -> str | None:
    """After an 'unknown/unavailable model' error, pick a different usable model (or None)."""
    if provider not in AUTO_PROVIDERS:
        return None
    rec = recommended_models(provider, refresh=True).get(agent_id)
    if rec and rec != failed_model:
        return rec
    if provider == "antigravity":
        for mid in live_antigravity_models():
            if mid != failed_model:
                return mid
    if provider == "claude_code":
        for alias in ("sonnet", "haiku"):
            if alias != failed_model:
                return alias
    return None


def antigravity_quota_hint() -> str:
    """One-line summary from `agy usage`, e.g. 'Gemini weekly quota 0% left (resets 2026-12-13)'."""
    import subprocess

    from app.harness.base import build_utf8_env, hidden_subprocess_kwargs
    from app.harness.manager import harness_manager

    binary = harness_manager.get_adapter("antigravity").resolve_binary()
    if not binary:
        return ""
    try:
        proc = subprocess.run(
            [binary, "usage"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=20,
            env=build_utf8_env(),
            **hidden_subprocess_kwargs(),
        )
    except Exception:
        return ""
    parts: list[str] = []
    for line in (proc.stdout or "").splitlines():
        cols = [c.strip() for c in line.split("\t")]
        if len(cols) >= 3 and "weekly" in cols[1].lower() and cols[2].endswith("%"):
            reset = f", resets {cols[3][:10]}" if len(cols) > 3 and cols[3] else ""
            parts.append(f"{cols[0]}: {cols[2]} of weekly quota left{reset}")
    return "; ".join(parts)


def describe_quota_error(provider: str, raw_error: str) -> str:
    if provider == "antigravity":
        hint = antigravity_quota_hint()
        base = "Antigravity quota or credits are used up for this account"
        return f"{base} ({hint}). Wait for the reset or switch the agents to Claude Code / an API key in Settings." if hint else (
            f"{base}. Wait for the reset or switch the agents to Claude Code / an API key in Settings."
        )
    if provider == "claude_code":
        return "Claude Code usage limit reached for your plan. Wait for the reset or switch provider in Settings."
    return raw_error


_QUOTA_MSG_CACHE: dict[str, tuple[float, str]] = {}


def describe_quota_error_cached(provider: str, raw_error: str, ttl_sec: float = 600.0) -> str:
    """Same as describe_quota_error, but runs `agy usage` at most once per 10 minutes
    (a hunt classifies many batches and each would otherwise re-run it)."""
    import time

    now = time.monotonic()
    hit = _QUOTA_MSG_CACHE.get(provider)
    if hit and now - hit[0] < ttl_sec:
        return hit[1]
    msg = describe_quota_error(provider, raw_error)
    _QUOTA_MSG_CACHE[provider] = (now, msg)
    return msg


def summarize(changes: list[dict[str, Any]]) -> str:
    return ", ".join(f"{c['agent_id']}: {c['old']} -> {c['new']}" for c in changes)
