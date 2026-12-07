"""v6.0.1: role families, the other job titles a role is listed under.

Niche roles are often posted under broader or differently worded titles (a "Paint Artist" opening is
listed as "Roto/Paint Artist", "Cleanup Artist" or "2D VFX Artist"). Collector Sahab searches these
alternative titles too, and the relevance filters accept them, so a role-specific profile still finds jobs
without the AI query expansion.

Each family is (trigger patterns, alternative titles, industry keywords). A family applies when one of the
user's target roles matches a trigger pattern. Industry keywords only add titles when the user's role is
too generic to match a family by itself (e.g. role "Artist" + industry "VFX").
"""

from __future__ import annotations

import re
from typing import Any, Iterable

_Family = tuple[list[re.Pattern[str]], list[str], set[str]]


def _rx(*patterns: str) -> list[re.Pattern[str]]:
    return [re.compile(p, re.IGNORECASE) for p in patterns]


ROLE_FAMILIES: list[_Family] = [
    # ---- VFX & post-production ----
    (
        _rx(r"\bpaint\b", r"\bprep\b", r"\bclean\s*-?\s*up\b", r"\broto(?:scop\w*)?\b"),
        [
            # broadest first: the job-board sweep only searches the first few
            "Paint Artist", "Prep Artist", "Roto/Paint Artist", "2D VFX Artist", "Cleanup Artist",
            "Paint & Prep Artist", "Roto Artist", "Roto Prep Artist", "Digital Paint Artist", "VFX Artist",
            "Junior Compositor",
        ],
        {"vfx", "visual effects", "post production", "post-production"},
    ),
    (
        _rx(r"\bcomp(?:ositor|ositing)\b", r"\bnuke\b"),
        ["Compositor", "Compositing Artist", "Nuke Compositor", "2D VFX Artist", "VFX Artist", "Junior Compositor"],
        {"vfx", "visual effects", "post production", "post-production"},
    ),
    (
        _rx(r"\bmatch\s*-?\s*move\b", r"\bmatchmove\b", r"\bcamera\s+track\w*\b", r"\btracking\s+artist\b"),
        ["Matchmove Artist", "Tracking Artist", "Camera Tracker", "3D Tracking Artist", "VFX Artist"],
        {"vfx", "visual effects"},
    ),
    (
        _rx(r"\bfx\s+artist\b", r"\bfx\s+td\b", r"\bhoudini\b", r"\bsimulation\s+artist\b"),
        ["FX Artist", "FX TD", "Houdini Artist", "Effects Artist", "VFX Artist"],
        {"vfx", "visual effects"},
    ),
    (
        _rx(r"\blighting\b", r"\blook\s*dev\b", r"\brender(?:ing)?\s+artist\b"),
        ["Lighting Artist", "Lighting TD", "Look Development Artist", "Lookdev Artist", "Rendering Artist"],
        {"vfx", "animation", "visual effects"},
    ),
    (
        _rx(r"\bvfx\b", r"\bvisual\s+effects\b"),
        ["VFX Artist", "2D VFX Artist", "Compositor", "Roto/Paint Artist", "VFX Generalist"],
        {"vfx", "visual effects"},
    ),
    # ---- Animation & 3D ----
    (
        _rx(r"\banimator\b", r"\banimation\s+artist\b"),
        ["Animator", "3D Animator", "2D Animator", "Character Animator", "Animation Artist"],
        {"animation"},
    ),
    (
        _rx(r"\b3d\s+(?:artist|modell?er|generalist)\b", r"\bmodell?er\b", r"\btextur\w*\b", r"\brigg\w*\b"),
        ["3D Artist", "3D Modeler", "3D Generalist", "Texturing Artist", "Rigging Artist", "Asset Artist"],
        {"animation", "vfx", "gaming", "games"},
    ),
    (
        _rx(r"\bstoryboard\b", r"\blayout\s+artist\b", r"\bconcept\s+artist\b"),
        ["Storyboard Artist", "Layout Artist", "Concept Artist", "Illustrator"],
        {"animation", "gaming", "games", "film"},
    ),
    # ---- Film, video & media ----
    (
        _rx(r"\bvideo\s+editor\b", r"\bfilm\s+editor\b", r"\beditor\b.*\bvideo\b"),
        ["Video Editor", "Film Editor", "Post Production Editor", "Assistant Editor", "Offline Editor"],
        {"film", "media", "post production", "post-production", "broadcast"},
    ),
    (
        _rx(r"\bcolou?rist\b", r"\bcolou?r\s+grad\w*\b"),
        ["Colorist", "Colourist", "Color Grading Artist", "DI Colorist", "Assistant Colorist"],
        {"film", "post production", "post-production"},
    ),
    (
        _rx(r"\bmotion\s+(?:graphics?|designer)\b", r"\bmograph\b"),
        ["Motion Graphics Designer", "Motion Designer", "Motion Graphics Artist", "After Effects Artist"],
        {"media", "advertising", "film"},
    ),
    # ---- Games ----
    (
        _rx(r"\bgame\s+(?:artist|designer|developer)\b", r"\bunity\b", r"\bunreal\b"),
        ["Game Developer", "Game Designer", "Game Artist", "Unity Developer", "Unreal Developer"],
        {"gaming", "games"},
    ),
    # ---- Tech (kept from the original synonym table) ----
    (
        _rx(r"^software\s+engineer$", r"^software\s+developer$", r"^sde$"),
        ["Software Engineer", "Software Developer", "SDE", "Backend Engineer"],
        set(),
    ),
    (
        _rx(r"\bfull\s*-?\s*stack\b"),
        ["Full Stack Engineer", "Full Stack Developer", "Product Engineer"],
        set(),
    ),
    (
        _rx(r"\bfront\s*-?\s*end\b"),
        ["Frontend Engineer", "Frontend Developer", "UI Engineer", "React Developer"],
        set(),
    ),
    (
        _rx(r"\bback\s*-?\s*end\b"),
        ["Backend Engineer", "Backend Developer", "API Engineer", "Python Engineer"],
        set(),
    ),
    (
        _rx(r"^ai\s+engineer$", r"\bai/ml\b", r"\bmachine\s+learning\s+engineer\b", r"\bml\s+engineer\b"),
        ["AI Engineer", "ML Engineer", "Machine Learning Engineer", "Applied AI Engineer", "LLM Engineer"],
        set(),
    ),
    (
        _rx(r"\bdata\s+scientist\b"),
        ["Data Scientist", "Machine Learning Engineer", "Analytics Engineer"],
        set(),
    ),
    (
        _rx(r"\bdevops\b", r"\bsite\s+reliability\b", r"\bsre\b"),
        ["DevOps Engineer", "Site Reliability Engineer", "Platform Engineer"],
        set(),
    ),
]

# Generic one-word roles that are too broad to match a family by themselves ("Artist", "Editor").
_GENERIC_ROLE_RE = re.compile(r"^\s*(?:junior\s+|senior\s+|jr\.?\s+|sr\.?\s+)?(?:artist|editor|designer|generalist)\s*$", re.I)


def _norm(s: Any) -> str:
    return re.sub(r"\s+", " ", str(s or "")).strip()


def _dedupe(items: Iterable[str], exclude: Iterable[str] = ()) -> list[str]:
    seen = {_norm(x).lower() for x in exclude}
    out: list[str] = []
    for item in items:
        s = _norm(item)
        if s and s.lower() not in seen:
            seen.add(s.lower())
            out.append(s)
    return out


def _industry_words(industry: str) -> str:
    return _norm(industry).lower()


def related_titles(target_roles: Iterable[Any], industry: str = "", limit: int = 12) -> list[str]:
    """Alternative job titles for the user's target roles, most relevant first, excluding the roles themselves.

    Families matched directly by a role come first, in the order of the user's roles. When a role is too
    generic to match ("Artist") the user's industry picks the family instead.
    """
    roles = [_norm(r) for r in target_roles if _norm(r)]
    ind = _industry_words(industry)
    picked: list[str] = []
    for role in roles:
        for triggers, titles, _industries in ROLE_FAMILIES:
            if any(t.search(role) for t in triggers):
                picked.extend(titles)
    # Industry only steers generic roles ("Artist" in VFX), or an empty role list.
    if ind.strip() and (not roles or any(_GENERIC_ROLE_RE.match(r) for r in roles)):
        for _triggers, titles, industries in ROLE_FAMILIES:
            if industries and any(w in ind for w in industries):
                picked.extend(titles[:3])
    return _dedupe(picked, exclude=roles)[:limit]


def search_titles(target_roles: Iterable[Any], industry: str = "", limit: int = 5) -> list[str]:
    """Job-board search titles: the user's own roles first (up to 3), then related titles up to ``limit``."""
    roles = _dedupe(_norm(r) for r in target_roles)
    own = roles[:3]
    extra = related_titles(roles, industry, limit=limit)
    return _dedupe(own + extra)[:limit]


def industry_tokens(industry: str) -> set[str]:
    """Meaningful lower-case words of the industry ("VFX & Animation" -> {"vfx", "animation"})."""
    stop = {"and", "the", "of", "in", "for", "industry", "sector", "field"}
    return {t for t in re.findall(r"[a-z0-9]+", str(industry or "").lower()) if len(t) >= 2 and t not in stop}
