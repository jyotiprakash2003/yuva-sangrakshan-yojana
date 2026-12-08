"""ATS Readiness: a transparent, deterministic 0-100 score for the user's resume.

Categories: Parseability (30), Structure (20), Content quality (30), Completeness (20).
Each category is the sum of visible checks. Checks that cannot run for this resume (for
example layout checks when only pasted text exists) are reported as "not checked" and the
category is scaled over the checks that did run, so nobody is penalised for missing data.
"""

from __future__ import annotations

import hashlib
import re
from datetime import datetime, timezone
from typing import Any

from app.ats import SCORER_VERSION
from app.ats.extract import LayoutReport, analyze_file
from app.ats.resume_parse import (
    EMAIL_RE,
    LINKEDIN_RE,
    PHONE_RE,
    find_degrees,
    has_location,
    is_bullet,
    split_sections,
    strip_bullet,
)
from app.ats.synonyms import find_skill_counts

CATEGORY_META: list[tuple[str, str, int]] = [
    ("parseability", "Parseability", 30),
    ("structure", "Structure", 20),
    ("content", "Content quality", 30),
    ("completeness", "Completeness", 20),
]

_BASE_VERBS = """
achieve analyse analyze architect assemble assess assist audit automate balance boost build calculate
capture coach collaborate collect compile complete compose conduct configure consolidate construct
contribute convert coordinate create cut debug decrease define deliver deploy design detect develop
devise diagnose direct document draft drive earn edit eliminate enable engineer enhance establish
evaluate execute expand expedite facilitate finalize fix forecast formulate generate grow guide handle
headed help identify implement improve increase influence initiate innovate inspect install integrate
interview introduce investigate launch lead lower maintain manage mentor merge migrate model monitor
motivate negotiate operate optimise optimize orchestrate organise organize oversee participate perform
pilot plan predict prepare present prioritize process produce program programme promote propose
prototype provide publish raise reconcile recruit redesign reduce refactor regulate remodel render
reorganize replace report represent research resolve restructure review revamp run save scale schedule
score secure select sell serve set simplify solve spearhead standardize streamline strengthen
structure supervise support survey teach test track train transform translate troubleshoot tutor
unify upgrade utilize validate verify visualize volunteer win write
"""
_IRREGULAR = {
    "built", "led", "wrote", "ran", "won", "drove", "made", "taught", "took", "grew", "spoke", "sold",
    "oversaw", "set", "cut", "brought", "sought", "began", "chose", "found", "held", "kept", "met",
    "rebuilt", "undertook", "co-founded", "founded", "co-led", "headed", "shipped", "owned", "pioneered",
    "authored", "championed", "achieved", "awarded", "ranked", "secured", "earned", "completed",
}


def _verb_forms() -> set[str]:
    forms: set[str] = set(_IRREGULAR)
    for v in _BASE_VERBS.split():
        forms.add(v)
        forms.add(v + "s")
        forms.add(v + "ing")
        if v.endswith("e"):
            forms.add(v + "d")
            forms.add(v[:-1] + "ing")
        elif v.endswith("y") and len(v) > 2 and v[-2] not in "aeiou":
            forms.add(v[:-1] + "ied")
            forms.add(v[:-1] + "ies")
        else:
            forms.add(v + "ed")
            if len(v) >= 3 and v[-1] in "nptgm" and v[-2] in "aeiou" and v[-3] not in "aeiou":
                forms.add(v + v[-1] + "ed")
    return forms


ACTION_VERBS = _verb_forms()

BUZZWORDS = [
    "hardworking", "hard working", "hard-working", "team player", "go-getter", "go getter", "synergy",
    "detail-oriented", "detail oriented", "self-motivated", "self motivated", "passionate", "results-driven",
    "result oriented", "result-oriented", "results oriented", "dynamic", "think outside the box",
    "quick learner", "fast learner", "dedicated", "highly motivated", "best of breed", "go-to person",
    "proactive", "dynamic individual", "seeking a challenging", "challenging position", "excellent communication",
]
_BUZZ_RE = re.compile(r"\b(?:" + "|".join(re.escape(b) for b in BUZZWORDS) + r")\b", re.IGNORECASE)
_PRONOUN_RE = re.compile(r"(?:\bI\b(?!\.)|\b(?:me|my|mine|myself|we|our|us)\b)", re.IGNORECASE)
_YEAR_RE = re.compile(r"\b(19[5-9]\d|20[0-4]\d)\b")
_QUANT_RE = re.compile(
    r"\d+(?:\.\d+)?\s?%|₹|\brs\.?\s?\d|\$\s?\d|\b\d+(?:\.\d+)?\s?(?:x|k|l|lakh|lakhs|cr|crore|crores|lpa|million|mn|m|hrs?|hours|users|students|customers|clients|members|people|projects|records|requests)\b|\b(?!(?:19|20)\d{2}\b)\d{2,}\b|\b[1-9]\b(?=\s+[a-z])",
    re.IGNORECASE,
)
_MONTHS = "jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec"
_MONTHS_FULL = "january|february|march|april|may|june|july|august|september|october|november|december"
_DATE_STYLES: list[tuple[str, re.Pattern[str]]] = [
    ("Month YYYY", re.compile(rf"\b(?:{_MONTHS_FULL})\s*,?\s*(?:19|20)\d{{2}}\b", re.IGNORECASE)),
    ("Mon YYYY", re.compile(rf"\b(?:{_MONTHS})\.?(?!\w)\s*'?,?\s*(?:(?:19|20)\d{{2}}|\d{{2}})\b", re.IGNORECASE)),
    ("MM/YYYY", re.compile(r"\b(?:0?[1-9]|1[0-2])\s*[/\-.]\s*(?:19|20)\d{2}\b")),
    ("YYYY-MM", re.compile(r"\b(?:19|20)\d{2}\s*[/\-]\s*(?:0[1-9]|1[0-2])\b")),
]
_RANGE_START_RE = re.compile(
    rf"((?:(?:{_MONTHS_FULL}|{_MONTHS})\.?\s*,?\s*)?(?:19|20)\d{{2}}|(?:0?[1-9]|1[0-2])/(?:19|20)\d{{2}})\s*(?:-|–|—|to|till|until)\s*"
    rf"((?:(?:{_MONTHS_FULL}|{_MONTHS})\.?\s*,?\s*)?(?:19|20)\d{{2}}|(?:0?[1-9]|1[0-2])/(?:19|20)\d{{2}}|present|current|now|ongoing|date)",
    re.IGNORECASE,
)


def text_hash(text: str) -> str:
    return hashlib.sha256((text or "").encode("utf-8")).hexdigest()


def _check(
    cid: str,
    label: str,
    max_points: int,
    points: float | None,
    detail: str,
    tip: str = "",
) -> dict[str, Any]:
    """Build one visible check. ``points=None`` means not checked."""
    if points is None:
        return {
            "id": cid,
            "label": label,
            "passed": None,
            "status": "not_checked",
            "points": 0,
            "max_points": max_points,
            "detail": detail,
            "tip": tip,
        }
    pts = round(max(0.0, min(float(max_points), float(points))), 1)
    status = "pass" if pts >= max_points else ("partial" if pts > 0 else "fail")
    return {
        "id": cid,
        "label": label,
        "passed": pts >= max_points,
        "status": status,
        "points": pts,
        "max_points": max_points,
        "detail": detail,
        "tip": "" if pts >= max_points else tip,
    }


def _bullets(sections: dict[str, str]) -> list[str]:
    """Achievement lines from experience/projects (falls back to the whole resume)."""
    pool = "\n".join(sections.get(k, "") for k in ("experience", "projects", "achievements")).strip()
    if not pool:
        pool = "\n".join(v for k, v in sections.items() if k not in ("skills", "education", "other"))
    lines = [ln for ln in pool.splitlines() if ln.strip()]
    marked = [strip_bullet(ln) for ln in lines if is_bullet(ln)]
    if len(marked) >= 2:
        return [b for b in marked if len(b.split()) >= 3]
    # No bullet glyphs (common after PDF extraction): treat sentence-like lines as bullets.
    return [
        ln.strip()
        for ln in lines
        if len(ln.split()) >= 6 and not _RANGE_START_RE.search(ln) and not ln.strip().endswith(":")
    ]


def _quote(line: str, limit: int = 70) -> str:
    """Short quoted excerpt of a resume line, so tips point at the user's own text."""
    s = " ".join(line.split())
    if len(s) > limit:
        s = s[:limit].rsplit(" ", 1)[0].rstrip(",;:-") + "…"
    return f"'{s}'"


def _first_word(line: str) -> str:
    m = re.match(r"[\W_]*([A-Za-z][A-Za-z\-]*)", line)
    return m.group(1).lower() if m else ""


# ---------------------------------------------------------------------------
# Categories
# ---------------------------------------------------------------------------


def _parseability(text: str, layout: LayoutReport) -> list[dict[str, Any]]:
    checks: list[dict[str, Any]] = []
    n = len(text.strip())
    scanned = bool(layout.scanned_or_image_only)
    if scanned or n < 200:
        checks.append(_check(
            "text_extractable", "Text can be extracted", 8, 0,
            f"Only {n} characters of text could be read"
            + (" — this looks like a scanned or image-only file." if scanned else "."),
            "Export your resume from Word/Google Docs as a text-based PDF or DOCX. ATS cannot read scanned images.",
        ))
    elif n < 600:
        checks.append(_check(
            "text_extractable", "Text can be extracted", 8, 5,
            f"Only {n} characters were extracted; the resume looks very thin to an ATS.",
            "Make sure all content is real text (not images) and add detail to experience and projects.",
        ))
    else:
        checks.append(_check("text_extractable", "Text can be extracted", 8, 8, f"{n:,} characters extracted cleanly."))

    na = "Not checked: upload the original PDF/DOCX to check layout." if layout.file_type == "text" else "Not checked for this file type."
    if layout.multi_column is None:
        checks.append(_check("single_column", "Single-column layout", 7, None, na))
    elif layout.multi_column:
        checks.append(_check(
            "single_column", "Single-column layout", 7, 0,
            "Two-column layout detected. Many ATS read across columns and mix up your sections.",
            "Use a single-column template. Put skills in their own section below experience instead of a sidebar.",
        ))
    else:
        checks.append(_check("single_column", "Single-column layout", 7, 7, "Single-column layout: reads top to bottom."))

    if layout.tables is None:
        checks.append(_check("no_tables", "No content in tables", 4, None, na if layout.file_type == "text" else "Not checked for PDF files."))
    elif layout.tables:
        checks.append(_check(
            "no_tables", "No content in tables", 4, 0,
            "Some content sits inside a table; ATS often scramble table cells.",
            "Move table content into plain lines (e.g. 'B.Tech, CSE — XYZ College, 2025 — CGPA 8.1').",
        ))
    else:
        checks.append(_check("no_tables", "No content in tables", 4, 4, "No tables found."))

    if layout.header_footer_contact_only is None:
        checks.append(_check("no_header_footer", "Contact details in the main body", 4, None, na if layout.file_type == "text" else "Not checked for PDF files."))
    elif layout.header_footer_contact_only:
        checks.append(_check(
            "no_header_footer", "Contact details in the main body", 4, 0,
            "Your email/phone appear only in the page header or footer, which many ATS ignore.",
            "Move your name, email and phone into the first lines of the document body.",
        ))
    else:
        checks.append(_check("no_header_footer", "Contact details in the main body", 4, 4, "No important content hidden in headers/footers."))

    if layout.text_boxes_or_images is None:
        checks.append(_check("no_text_boxes", "No text boxes or text-as-images", 3, None, na if layout.file_type == "text" else "Not checked for PDF files."))
    elif layout.text_boxes_or_images:
        checks.append(_check(
            "no_text_boxes", "No text boxes or text-as-images", 3, 0,
            "Text boxes or images were found; their text is usually skipped by ATS.",
            "Replace text boxes, icons-with-text and skill bars with plain text.",
        ))
    else:
        checks.append(_check("no_text_boxes", "No text boxes or text-as-images", 3, 3, "No text boxes found."))

    body_contact = bool(EMAIL_RE.search(text) or PHONE_RE.search(text))
    checks.append(_check(
        "contact_in_text", "Contact info readable as text", 2, 2 if body_contact else 0,
        "Email or phone found in the extracted text." if body_contact else "No email or phone number could be read from the text.",
        "Type your email and phone as plain text near the top (not as an icon or image).",
    ))

    weird = len(re.findall(r"[�-]|\(cid:\d+\)", text))
    bad_ratio = weird / max(1, n)
    checks.append(_check(
        "clean_characters", "Clean, standard characters", 2, 2 if bad_ratio < 0.003 else (1 if bad_ratio < 0.01 else 0),
        "No garbled characters." if bad_ratio < 0.003 else f"{weird} unreadable symbol(s) found (fancy fonts, icons or ligatures).",
        "Use a standard font (Calibri, Arial, Times New Roman) and plain bullets (•).",
    ))
    return checks


def _structure(text: str, sections: dict[str, str], order: list[str], years_exp: float) -> list[dict[str, Any]]:
    checks: list[dict[str, Any]] = []
    has_exp = "experience" in order
    has_proj = "projects" in order
    if has_exp or has_proj:
        found = [h for h, ok in (("Experience/Internships", has_exp), ("Projects", has_proj)) if ok]
        checks.append(_check("heading_experience", "Experience or Projects section", 4, 4, f"Found: {', '.join(found)}."))
    else:
        checks.append(_check(
            "heading_experience", "Experience or Projects section", 4, 0,
            "No standard 'Experience', 'Internships' or 'Projects' heading found.",
            "Add a heading named exactly 'Experience' (or 'Internships' / 'Projects' if you are a fresher).",
        ))
    for key, label, pts in (("education", "Education section", 4), ("skills", "Skills section", 4)):
        ok = key in order
        checks.append(_check(
            f"heading_{key}", label, pts, pts if ok else 0,
            f"'{key.title()}' heading found." if ok else f"No standard '{key.title()}' heading found.",
            f"Add a heading named exactly '{key.title()}' so the ATS can file this information.",
        ))

    # Date consistency
    style_counts: dict[str, int] = {}
    consumed = text
    for name, pat in _DATE_STYLES:
        hits = pat.findall(consumed)
        if hits:
            style_counts[name] = len(hits)
            consumed = pat.sub(" ", consumed)
    years_only = len(_YEAR_RE.findall(consumed))
    total_month = sum(style_counts.values())
    if total_month == 0 and years_only == 0:
        checks.append(_check(
            "consistent_dates", "Dates present and consistent", 3, 0,
            "No dates found.",
            "Add dates to education, internships and projects (e.g. 'Jun 2024 – Aug 2024').",
        ))
    elif total_month == 0:
        checks.append(_check("consistent_dates", "Dates present and consistent", 3, 3, "Dates use years only, consistently."))
    else:
        dominant, dom_n = max(style_counts.items(), key=lambda kv: (kv[1], kv[0]))
        share = dom_n / total_month
        if share >= 0.8:
            checks.append(_check("consistent_dates", "Dates present and consistent", 3, 3, f"Dates consistently use '{dominant}'."))
        else:
            styles = ", ".join(f"{k} ({v})" for k, v in sorted(style_counts.items()))
            checks.append(_check(
                "consistent_dates", "Dates present and consistent", 3, 1,
                f"Mixed date formats: {styles}.",
                f"Use one date format everywhere, e.g. '{dominant}'.",
            ))

    # Reverse-chronological order inside experience (or projects)
    block = sections.get("experience") or sections.get("projects") or ""
    starts: list[int] = []
    for m in _RANGE_START_RE.finditer(block):
        y = _YEAR_RE.search(m.group(1))
        if y:
            starts.append(int(y.group(1)))
    if len(starts) < 2:
        checks.append(_check("reverse_chronological", "Most recent first", 2, 2, "Fewer than two dated entries; order not an issue."))
    elif all(a >= b for a, b in zip(starts, starts[1:])):
        checks.append(_check("reverse_chronological", "Most recent first", 2, 2, "Entries are in reverse-chronological order."))
    else:
        checks.append(_check(
            "reverse_chronological", "Most recent first", 2, 0,
            f"Entries are not newest-first (start years in order: {', '.join(map(str, starts[:6]))}).",
            "List your most recent internship/project first.",
        ))

    words = len(text.split())
    lo, hi = (200, 850) if years_exp < 2 else (300, 1300)
    if lo <= words <= hi:
        pts, detail = 3, f"{words} words: a good length."
    elif lo * 0.6 <= words < lo or hi < words <= hi * 1.3:
        pts, detail = 1.5, f"{words} words: {'a little short' if words < lo else 'a little long'} (aim for {lo}-{hi})."
    else:
        pts, detail = 0, f"{words} words: {'too short' if words < lo else 'too long'} (aim for {lo}-{hi})."
    checks.append(_check(
        "length", "Sensible length", 3, pts, detail,
        (
            f"Your resume is {words} words. "
            + (
                (f"Cut about {words - hi} words" + (" so it fits on one page." if years_exp < 2 else " so it fits on two pages."))
                if words > hi
                else f"Add about {lo - words} words of detail to your experience and projects (aim for {lo}-{hi})."
            )
        ),
    ))
    return checks


def _content(text: str, sections: dict[str, str]) -> tuple[list[dict[str, Any]], bool]:
    checks: list[dict[str, Any]] = []
    bullets = _bullets(sections)
    nb = len(bullets)
    if nb == 0:
        checks.append(_check(
            "action_verbs", "Bullets start with action verbs", 8, 0,
            "No achievement bullets found under Experience or Projects.",
            "Describe each internship/project in 2-4 bullets that start with a verb: 'Built…', 'Analysed…', 'Led…'.",
        ))
        checks.append(_check(
            "quantified", "Results are quantified", 7, 0,
            "No bullets to check for numbers.",
            "Add numbers that show impact: users, %, time saved, marks, ranks, ₹.",
        ))
        checks.append(_check("bullet_length", "Bullets are concise", 4, 0, "No bullets found.", "Use short bullets (8-30 words each)."))
    else:
        verb_n = sum(1 for b in bullets if _first_word(b) in ACTION_VERBS)
        share = verb_n / nb
        weak = [b for b in bullets if _first_word(b) not in ACTION_VERBS][:2]
        checks.append(_check(
            "action_verbs", "Bullets start with action verbs", 8, 8 * min(1.0, share / 0.7),
            f"{verb_n} of {nb} bullets start with an action verb.",
            "Start bullets with a strong verb. For example rewrite "
            + (f"'{weak[0][:60]}…'" if weak else "'Responsible for testing'")
            + " as 'Tested…', 'Built…' or 'Improved…'.",
        ))
        quant_n = sum(1 for b in bullets if _QUANT_RE.search(b))
        qshare = quant_n / nb
        # Prefer substantial bullets that start with a verb: those are the ones a number improves most.
        no_num = sorted(
            (b for b in bullets if not _QUANT_RE.search(b)),
            key=lambda b: (_first_word(b) not in ACTION_VERBS, -len(b.split())),
        )[:2]
        if no_num:
            quant_tip = (
                "These bullets have no number yet: " + " and ".join(_quote(b, 60) for b in no_num)
                + ". Add the scale or result if you know it (how many users or people, % change, time saved, ₹)."
                " Only use numbers you can back up."
            )
        else:
            quant_tip = "Add real numbers where you have them (users, %, time saved, ₹). Only use numbers you can back up."
        checks.append(_check(
            "quantified", "Results are quantified", 7, 7 * min(1.0, qshare / 0.4),
            f"{quant_n} of {nb} bullets include a number or measurable result.",
            quant_tip,
        ))
        good_len = sum(1 for b in bullets if 6 <= len(b.split()) <= 35)
        lshare = good_len / nb
        longest = max(bullets, key=lambda b: len(b.split()))
        short_ones = [b for b in bullets if len(b.split()) < 6]
        if len(longest.split()) > 35:
            len_tip = (
                f"Split this {len(longest.split())}-word bullet into short bullets of one idea each: {_quote(longest, 60)}."
            )
        elif short_ones:
            len_tip = f"Expand {_quote(short_ones[0], 50)}: say what you did and what came of it in one line."
        else:
            len_tip = "Split long paragraphs into short bullets of one idea each."
        checks.append(_check(
            "bullet_length", "Bullets are concise", 4, 4 * min(1.0, lshare / 0.75),
            f"{good_len} of {nb} bullets are 6-35 words long.",
            len_tip,
        ))

    pron_hits = list(_PRONOUN_RE.finditer(text))
    pron = len(pron_hits)
    pron_tip = "Drop 'I/my/we': write 'Built a chatbot…' instead of 'I built a chatbot…'."
    if pron_hits:
        first = pron_hits[0]
        line_start = text.rfind("\n", 0, first.start()) + 1
        line_end = text.find("\n", first.end())
        pron_line = text[line_start: line_end if line_end != -1 else len(text)].strip()
        if pron_line:
            pron_tip = (
                f"Drop 'I/my/we', starting with {_quote(pron_line, 60)}. Start the line with what you did instead."
            )
    checks.append(_check(
        "no_pronouns", "No first-person pronouns", 5, 5 if pron <= 2 else max(0, 5 - (pron - 2)),
        f"{pron} first-person pronoun(s) (I, me, my, we, our) found.",
        pron_tip,
    ))

    buzz = sorted({m.group(0).lower() for m in _BUZZ_RE.finditer(text)})
    if buzz:
        buzz_tip = (
            "Cut " + ", ".join(f"'{b}'" for b in buzz[:4])
            + ". Recruiters skip these words. Show the quality with a bullet that proves it instead."
        )
    else:
        buzz_tip = "Replace claims like 'hardworking' or 'team player' with a bullet that proves it."
    checks.append(_check(
        "buzzwords", "Few clichés and buzzwords", 3, 3 if len(buzz) <= 1 else (1.5 if len(buzz) <= 3 else 0),
        "No overused buzzwords." if not buzz else f"Buzzwords found: {', '.join(buzz[:6])}.",
        buzz_tip,
    ))

    counts = find_skill_counts(text)
    stuffed = sorted(k for k, v in counts.items() if v >= 9)
    skills_block = sections.get("skills", "")
    skill_items = [s for s in re.split(r"[,|•;/\n]", skills_block) if s.strip()]
    lines = [ln.strip().lower() for ln in text.splitlines() if len(ln.strip()) > 15]
    repeated_lines = len(lines) - len(set(lines))
    too_many_skills = len(skill_items) > 45
    is_stuffed = bool(stuffed) or too_many_skills or repeated_lines >= 3
    reasons: list[str] = []
    tip_parts: list[str] = []
    if stuffed:
        top = sorted(stuffed, key=lambda k: -counts[k])[:3]
        reasons.append(f"repeated many times: {', '.join(stuffed[:4])}")
        tip_parts.append(
            ", ".join(f"'{k}' appears {counts[k]} times" for k in top)
            + ". Keep each one in Skills plus the one or two bullets where you actually used it"
        )
    if too_many_skills:
        reasons.append(f"{len(skill_items)} items in the skills list")
        tip_parts.append(f"cut the Skills list from {len(skill_items)} items to the 15-25 you can talk about in an interview")
    if repeated_lines >= 3:
        reasons.append(f"{repeated_lines} duplicated lines")
        seen: set[str] = set()
        dup = next((ln for ln in lines if ln in seen or seen.add(ln)), "")
        tip_parts.append(
            f"remove the {repeated_lines} repeated lines" + (f" (for example {_quote(dup, 50)})" if dup else "")
        )
    stuffing_tip = (
        (tip_parts[0][0].upper() + tip_parts[0][1:] + ("; " + "; ".join(tip_parts[1:]) if len(tip_parts) > 1 else "")
         + ". Recruiters reject stuffed resumes even when the ATS passes them.")
        if tip_parts
        else "Mention each skill where you used it, not over and over. Recruiters reject stuffed resumes even when the ATS passes them."
    )
    checks.append(_check(
        "keyword_stuffing", "No keyword stuffing", 3, 0 if is_stuffed else 3,
        "No keyword stuffing." if not is_stuffed else "Looks like keyword stuffing (" + "; ".join(reasons) + ").",
        stuffing_tip,
    ))
    return checks, is_stuffed


def _completeness(text: str, sections: dict[str, str], order: list[str]) -> list[dict[str, Any]]:
    checks: list[dict[str, Any]] = []
    email = EMAIL_RE.search(text)
    checks.append(_check(
        "email", "Email address", 4, 4 if email else 0,
        "Email found." if email else "No email address found.",
        "Add a professional email (firstname.lastname@gmail.com) at the top.",
    ))
    phone = PHONE_RE.search(text)
    checks.append(_check(
        "phone", "Phone number", 4, 4 if phone else 0,
        "Phone number found." if phone else "No phone number found.",
        "Add your mobile number with country code, e.g. +91 98765 43210.",
    ))
    li = LINKEDIN_RE.search(text)
    checks.append(_check(
        "linkedin", "LinkedIn profile", 4, 4 if li else 0,
        "LinkedIn found." if li else "No LinkedIn profile link found.",
        "Add your LinkedIn URL (linkedin.com/in/your-name). Recruiters in India check it first.",
    ))
    loc = has_location(text)
    checks.append(_check(
        "location", "Location (city)", 2, 2 if loc else 0,
        "Location found." if loc else "No city or location found.",
        "Add your city and state (e.g. 'Bhubaneswar, Odisha') so location filters include you.",
    ))
    skills_src = sections.get("skills") or ""
    n_sk = len(find_skill_counts(skills_src or text))
    if "skills" in order and n_sk >= 5:
        pts, detail = 3, f"Skills section lists {n_sk} recognisable skills."
    elif n_sk >= 3:
        pts, detail = 1.5, f"Only {n_sk} recognisable skills found" + ("" if "skills" in order else " and no Skills section") + "."
    else:
        pts, detail = 0, "Fewer than 3 recognisable skills found."
    checks.append(_check(
        "skills_listed", "Skills clearly listed", 3, pts, detail,
        "List the tools and skills you have actually used, using their standard names (e.g. 'React', 'SQL', 'Tally').",
    ))
    edu = sections.get("education") or text
    degrees = find_degrees(edu)
    has_year = bool(_YEAR_RE.search(edu))
    has_inst = bool(re.search(r"\b(?:university|college|institute|school|iit|nit|iiit|nift|nid|academy|polytechnic|vidyalaya)\b", edu, re.IGNORECASE))
    if degrees and (has_year or has_inst):
        pts, detail = 3, "Degree with institution/year found."
    elif degrees:
        pts, detail = 1.5, "Degree found but no institution or year."
    else:
        pts, detail = 0, "No degree or qualification found."
    edu_lines = [ln.strip() for ln in (sections.get("education") or "").splitlines() if len(ln.strip()) > 3]
    if degrees and edu_lines:
        edu_tip = (
            f"Your education line {_quote(edu_lines[0], 60)} is missing the "
            + ("institution and year" if not (has_year or has_inst) else "details")
            + ". Write it as 'Degree, Subject — Institution, Year — CGPA/percentage'."
        )
    elif "education" not in order:
        edu_tip = "Add an 'Education' heading with your degree, institution and year, e.g. 'B.Tech, CSE — XYZ College, 2025'."
    else:
        edu_tip = "Your degree wasn't recognised. Spell it the standard way (e.g. 'B.Tech', 'B.Des', 'BCA', 'MBA') with the institution and year."
    checks.append(_check(
        "education_details", "Education details", 3, pts, detail,
        edu_tip,
    ))
    return checks


def compute_readiness(
    resume_text: str = "",
    *,
    file_bytes: bytes | None = None,
    filename: str = "",
    years_experience: float = 0.0,
) -> dict[str, Any]:
    """Score a resume. With ``file_bytes`` the text is extracted from the file like an ATS would."""
    layout = LayoutReport(file_type="text")
    text = resume_text or ""
    if file_bytes:
        try:
            extracted, layout = analyze_file(filename, file_bytes)
            text = extracted
        except Exception as exc:  # corrupt file: fall back to stored text
            layout = LayoutReport(file_type="text", notes=[f"Could not open the original file: {exc}"])
            text = resume_text or ""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    sections, order = split_sections(text)

    content_checks, stuffed = _content(text, sections)
    by_cat = {
        "parseability": _parseability(text, layout),
        "structure": _structure(text, sections, order, years_experience),
        "content": content_checks,
        "completeness": _completeness(text, sections, order),
    }
    breakdown: list[dict[str, Any]] = []
    total = 0
    for key, label, cmax in CATEGORY_META:
        checks = by_cat[key]
        possible = sum(c["max_points"] for c in checks if c["status"] != "not_checked")
        earned = sum(c["points"] for c in checks if c["status"] != "not_checked")
        score = int(round(earned / possible * cmax)) if possible else 0
        total += score
        breakdown.append({"key": key, "label": label, "score": score, "max": cmax, "checks": checks})

    ranked = sorted(
        (c for cat in breakdown for c in cat["checks"] if c["status"] in ("fail", "partial") and c["tip"]),
        key=lambda c: -(c["max_points"] - c["points"]),
    )
    tips = [c["tip"] for c in ranked[:6]]
    return {
        "score": int(max(0, min(100, total))),
        "breakdown": breakdown,
        "tips": tips,
        "ats_view_text": text.strip(),
        "resume_hash": text_hash(resume_text or text),
        "layout": layout.as_dict(),
        "keyword_stuffing": stuffed,
        "computed_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "version": SCORER_VERSION,
    }


def parse_ratio(readiness: dict[str, Any] | None) -> float:
    """Parseability share (0..1) from a readiness result, used by Job Fit."""
    if not readiness:
        return 0.0
    for cat in readiness.get("breakdown") or []:
        if cat.get("key") == "parseability" and cat.get("max"):
            return float(cat.get("score") or 0) / float(cat["max"])
    return 0.0
