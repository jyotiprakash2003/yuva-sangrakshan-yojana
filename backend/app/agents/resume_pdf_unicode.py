"""v6 India: Unicode resume PDF writer (Latin + Devanagari + Odia) using fpdf2 and bundled Noto fonts.

The legacy hand-built PDF writer in ``resume_export.py`` only speaks Latin-1, so Hindi/Odia text
(names, college names, "ଓଡ଼ିଆ", "हिन्दी") turned into "?". This module embeds subsetted Noto Sans
TrueType fonts (SIL OFL 1.1, shipped in ``app/assets/fonts``) and, when ``uharfbuzz`` is available,
turns on HarfBuzz text shaping so conjuncts and pre-base vowel signs (ि, େ) render correctly.

``build_unicode_resume_pdf`` returns ``None`` when fpdf2 or the fonts are missing; the caller then
falls back to the legacy writer, so exports never hard-fail.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any

_LATIN = "NotoSans"
_FALLBACKS = ("NotoSansDevanagari", "NotoSansOriya")
_FONT_FILES = {
    "NotoSans": ("NotoSans-Regular.ttf", "NotoSans-Bold.ttf"),
    "NotoSansDevanagari": ("NotoSansDevanagari-Regular.ttf", "NotoSansDevanagari-Bold.ttf"),
    "NotoSansOriya": ("NotoSansOriya-Regular.ttf", "NotoSansOriya-Bold.ttf"),
}

# Characters our fonts may lack; map to safe look-alikes (Noto Sans has ₹, so it stays).
_CHAR_REPLACEMENTS = {
    "✓": "OK",
    "●": "•",
    "▪": "•",
    " ": " ",
}


def fonts_dir() -> Path:
    """Locate bundled fonts both from source and inside a PyInstaller bundle."""
    here = Path(__file__).resolve().parent.parent / "assets" / "fonts"
    if here.is_dir():
        return here
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        cand = Path(meipass) / "app" / "assets" / "fonts"
        if cand.is_dir():
            return cand
    return here


def unicode_pdf_available() -> bool:
    try:
        import fpdf  # noqa: F401
    except Exception:
        return False
    d = fonts_dir()
    return all((d / f).is_file() for pair in _FONT_FILES.values() for f in pair)


def _shaping_available() -> bool:
    try:
        import uharfbuzz  # noqa: F401
    except Exception:
        return False
    return True


_MD_LINK_RE = re.compile(r"\[([^\]]+)\]\((https?://[^)\s]+|mailto:[^)\s]+)\)")


def _flatten_links(text: str) -> str:
    def _sub(m: re.Match[str]) -> str:
        label, url = m.group(1).strip(), m.group(2).strip()
        short = re.sub(r"^(https?://|mailto:)", "", url).rstrip("/")
        return label if label.rstrip("/") in (url.rstrip("/"), short) else f"{label} ({short})"

    return _MD_LINK_RE.sub(_sub, text)


def _clean(text: str) -> str:
    out = _flatten_links(text)
    out = re.sub(r"\*\*(.+?)\*\*", r"\1", out)
    out = re.sub(r"__(.+?)__", r"\1", out)
    out = re.sub(r"`(.+?)`", r"\1", out)
    for src, dst in _CHAR_REPLACEMENTS.items():
        out = out.replace(src, dst)
    return out.strip()


def build_unicode_resume_pdf(
    *,
    full_name: str,
    target_role: str,
    company: str,
    tailored_summary: str,
    resume_markdown: str,
) -> bytes | None:
    """Render the tailored markdown resume to an A4 PDF with embedded Unicode fonts."""
    if not unicode_pdf_available():
        return None
    from fpdf import FPDF

    d = fonts_dir()
    pdf = FPDF(format="A4", unit="pt")
    pdf.set_margins(46, 46, 46)
    pdf.set_auto_page_break(True, margin=48)
    pdf.set_creator("Yuva Sangrakshan Yojana")
    for family, (reg, bold) in _FONT_FILES.items():
        pdf.add_font(family, "", str(d / reg))
        pdf.add_font(family, "B", str(d / bold))
    pdf.set_fallback_fonts(list(_FALLBACKS), exact_match=False)
    if _shaping_available():
        try:
            pdf.set_text_shaping(True)
        except Exception:
            pass
    pdf.add_page()
    pdf.set_text_color(28, 25, 23)
    width = pdf.w - pdf.l_margin - pdf.r_margin

    def para(text: str, size: float, bold: bool = False, line_h: float | None = None, indent: float = 0.0) -> None:
        if not text:
            return
        pdf.set_font(_LATIN, "B" if bold else "", size)
        pdf.set_x(pdf.l_margin + indent)
        pdf.multi_cell(width - indent, line_h or size * 1.35, text, new_x="LMARGIN", new_y="NEXT")

    def rule() -> None:
        y = pdf.get_y() + 1.5
        pdf.set_draw_color(209, 204, 194)
        pdf.set_line_width(0.6)
        pdf.line(pdf.l_margin, y, pdf.w - pdf.r_margin, y)
        pdf.ln(5)

    title_name = (full_name or "").strip()
    if title_name and not resume_markdown.lstrip().startswith("# "):
        para(_clean(title_name), 16, bold=True, line_h=21)
        if target_role:
            pdf.set_text_color(107, 101, 93)
            para(_clean(f"Target Role: {target_role}" + (f" @ {company}" if company else "")), 10)
            pdf.set_text_color(28, 25, 23)
            rule()

    if tailored_summary.strip() and "summary" not in resume_markdown.lower()[:220]:
        para("PROFESSIONAL SUMMARY", 11, bold=True, line_h=15)
        rule()
        para(_clean(tailored_summary.strip()), 10, line_h=13.5)
        pdf.ln(6)

    for raw_line in resume_markdown.splitlines():
        stripped = raw_line.strip()
        if not stripped:
            pdf.ln(4)
            continue
        if stripped in ("---", "***", "___"):
            continue
        if stripped.startswith("# "):
            para(_clean(stripped[2:]), 16, bold=True, line_h=21)
            rule()
        elif stripped.startswith("## "):
            pdf.ln(4)
            para(_clean(stripped[3:]).upper(), 11, bold=True, line_h=15)
            rule()
        elif stripped.startswith("### "):
            para(_clean(stripped[4:]), 10.5, bold=True, line_h=14.5)
        elif stripped.startswith(("- ", "* ", "• ")):
            para("•  " + _clean(stripped[2:]), 10, line_h=13.5, indent=10)
        else:
            para(_clean(stripped), 10, line_h=13.5)

    out: Any = pdf.output()
    return bytes(out)
