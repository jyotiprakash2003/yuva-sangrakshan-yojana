"""Collector Sahab Agent: Smart search-query expansion with deterministic fallback."""

from __future__ import annotations

import json
import re
from typing import Any

from app.agents.role_families import related_titles, search_titles
from app.config import SCHEMAS_DIR
from app.harness.manager import harness_manager

_SCHEMA_PATH = SCHEMAS_DIR / "collector_expansion.schema.json"

# How many titles the job-board sweep searches (the user's own roles first, then related titles).
MAX_SEARCH_QUERIES = 5

def _dedupe_str_list(items: list[Any], limit: int = 8) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for item in items:
        s = str(item or "").strip()
        if not s:
            continue
        key = s.lower()
        if key not in seen:
            seen.add(key)
            out.append(s)
            if len(out) >= limit:
                break
    return out


_LOCATION_ALIASES: dict[str, str] = {
    "bbsr": "Bhubaneswar",
    "bhubaneshwar": "Bhubaneswar",
    "blr": "Bengaluru",
    "bangalore": "Bengaluru",
    "hyd": "Hyderabad",
    "vizag": "Visakhapatnam",
    "trivandrum": "Thiruvananthapuram",
    "cochin": "Kochi",
    "gurgaon": "Gurugram",
    "ctc": "Cuttack",
    "rkl": "Rourkela",
}


def _deterministic_expansion(profile: dict[str, Any]) -> dict[str, list[str]]:
    industry = str(profile.get("industry") or "").strip()
    target_roles = _dedupe_str_list(profile.get("target_roles") or [], limit=5)
    if not target_roles:
        target_roles = related_titles([], industry, limit=3) or ["Software Engineer", "Full Stack Engineer"]

    raw_locations = profile.get("preferred_locations") or []
    normalized_locations = [
        _LOCATION_ALIASES.get(str(loc or "").strip().lower(), str(loc or "").strip())
        for loc in raw_locations
    ]
    preferred_locations = _dedupe_str_list(normalized_locations, limit=5)
    if not preferred_locations:
        preferred_locations = ["Remote", "India"]

    synonyms = related_titles(target_roles, industry, limit=6)
    core_skills = _dedupe_str_list(profile.get("core_skills") or [], limit=3)
    if not synonyms and core_skills and target_roles:
        synonyms.append(f"{core_skills[0]} {target_roles[0]}")

    return {
        "search_queries": search_titles(target_roles, industry, limit=MAX_SEARCH_QUERIES),
        "role_synonyms": _dedupe_str_list(synonyms, limit=6),
        "location_queries": preferred_locations[:4],
    }


def _extract_json_dict(structured: dict[str, Any] | None, text: str) -> dict[str, Any] | None:
    if isinstance(structured, dict):
        return structured
    raw = (text or "").strip()
    if not raw:
        return None
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", raw, re.DOTALL | re.IGNORECASE)
    candidate = fenced.group(1) if fenced else raw
    if not candidate.startswith("{"):
        start = candidate.find("{")
        end = candidate.rfind("}")
        if start != -1 and end > start:
            candidate = candidate[start : end + 1]
    try:
        parsed = json.loads(candidate)
        return parsed if isinstance(parsed, dict) else None
    except Exception:
        return None


def _validate_expansion(payload: dict[str, Any]) -> bool:
    try:
        import jsonschema

        schema = json.loads(_SCHEMA_PATH.read_text(encoding="utf-8"))
        jsonschema.validate(instance=payload, schema=schema)
        return True
    except ImportError:
        return (
            isinstance(payload.get("search_queries"), list)
            and isinstance(payload.get("role_synonyms"), list)
            and isinstance(payload.get("location_queries"), list)
        )
    except Exception:
        return False


async def expand_search_queries(
    profile: dict[str, Any],
    skip_llm: bool = False,
) -> tuple[dict[str, list[str]], list[str]]:
    """
    Generate expanded search queries for Collector Sahab's Layer 1 sweep.

    Always falls back cleanly to deterministic profile-derived queries if skip_llm=True
    or if the CLI invocation fails/returns invalid JSON.
    """
    fallback = _deterministic_expansion(profile)
    warnings: list[str] = []

    if skip_llm:
        return fallback, warnings

    prompt = (
        "You are Collector Sahab, the Field Officer & Scraper for Yuva Sangrakshan Yojana.\n"
        "Given the candidate profile below, return concise, high-signal job-board search queries, "
        "role synonyms, and location queries as strict JSON matching the provided schema.\n\n"
        f"Target Roles: {json.dumps(profile.get('target_roles') or [])}\n"
        f"Industry / Field: {json.dumps(str(profile.get('industry') or ''))}\n"
        f"Core Skills: {json.dumps(profile.get('core_skills') or [])}\n"
        f"Preferred Locations: {json.dumps(profile.get('preferred_locations') or [])}\n"
        f"Work Modes: {json.dumps(profile.get('work_modes') or [])}\n"
        f"Years Experience: {profile.get('years_experience', 0)}\n"
        f"Excluded Keywords: {json.dumps(profile.get('excluded_keywords') or [])}\n\n"
        "Rules:\n"
        "- Return 2 to 4 crisp search_queries (2-4 words each), keeping the candidate's own target roles.\n"
        "- Return 2 to 6 role_synonyms: other job titles employers in this industry post the same work under "
        "(e.g. a VFX Paint Artist is also hired as Roto/Paint Artist, Cleanup Artist or 2D VFX Artist).\n"
        "- Return 1 to 4 location_queries.\n"
        "- Do not include markdown or commentary outside the JSON object."
    )

    try:
        result = await harness_manager.invoke_agent(
            "collector_sahab",
            prompt,
            task_label="Expand morning hunt search queries",
            json_schema_path=_SCHEMA_PATH,
        )
    except Exception as exc:
        warnings.append(f"Collector Sahab expansion error (using fallback): {exc}")
        return fallback, warnings

    if not result.ok:
        warnings.append(
            f"Collector Sahab CLI failed (using fallback): {result.error or 'unknown error'}"
        )
        return fallback, warnings

    payload = _extract_json_dict(result.structured, result.text)
    if not payload or not _validate_expansion(payload):
        warnings.append("Collector Sahab returned invalid JSON (using deterministic fallback)")
        return fallback, warnings

    llm_queries = _dedupe_str_list(payload.get("search_queries") or [], limit=4) or fallback["search_queries"]
    role_synonyms = _dedupe_str_list(payload.get("role_synonyms") or [], limit=6) or fallback["role_synonyms"]
    location_queries = _dedupe_str_list(payload.get("location_queries") or [], limit=4) or fallback["location_queries"]
    # The user's own roles always lead; then the LLM's queries, its synonyms and the built-in related titles.
    own_roles = _dedupe_str_list(profile.get("target_roles") or [], limit=3)
    search_queries = _dedupe_str_list(
        own_roles + llm_queries + role_synonyms + fallback["search_queries"], limit=MAX_SEARCH_QUERIES
    )
    role_synonyms = _dedupe_str_list(role_synonyms + fallback["role_synonyms"], limit=8)

    return (
        {
            "search_queries": search_queries,
            "role_synonyms": role_synonyms,
            "location_queries": location_queries,
        },
        warnings,
    )
