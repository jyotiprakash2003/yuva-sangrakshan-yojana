"""Export tailored markdown resumes into ATS-friendly DOCX, PDF, or Markdown bytes."""

from __future__ import annotations

import io
import re
from typing import Iterable


_CHAR_REPLACEMENTS = {
    "\u2014": "--",
    "\u2013": "-",
    "\u2018": "'",
    "\u2019": "'",
    "\u201c": '"',
    "\u201d": '"',
    "\u2022": "-",
    "\u25cf": "-",
    "\u25aa": "-",
    "\u2026": "...",
    "\u2192": "->",
    "\u2713": "OK",
    "\u20b9": "INR ",
    "\u00a0": " ",
}


def _to_ascii_safe(text: str) -> str:
    for src, dst in _CHAR_REPLACEMENTS.items():
        text = text.replace(src, dst)
    return text.encode("latin-1", "replace").decode("latin-1")


_MD_LINK_RE = re.compile(r"\[([^\]]+)\]\((https?://[^)\s]+|mailto:[^)\s]+)\)")


def _flatten_links(text: str) -> str:
    """[GitHub](https://github.com/x) -> GitHub (github.com/x); keep bare text if label == url."""

    def _sub(m: re.Match[str]) -> str:
        label, url = m.group(1).strip(), m.group(2).strip()
        short = re.sub(r"^(https?://|mailto:)", "", url).rstrip("/")
        return label if label.rstrip("/") in (url.rstrip("/"), short) else f"{label} ({short})"

    return _MD_LINK_RE.sub(_sub, text)


def _strip_md_inline(text: str) -> str:
    cleaned = re.sub(r"\*\*(.+?)\*\*", r"\1", _flatten_links(text))
    cleaned = re.sub(r"__(.+?)__", r"\1", cleaned)
    cleaned = re.sub(r"`(.+?)`", r"\1", cleaned)
    return cleaned.strip()


def _add_formatted_runs(paragraph: object, text: str) -> None:
    """Split **bold** markdown segments into python-docx runs."""
    parts = re.split(r"(\*\*.+?\*\*)", _flatten_links(text))
    for part in parts:
        if not part:
            continue
        if part.startswith("**") and part.endswith("**") and len(part) > 4:
            run = paragraph.add_run(part[2:-2])  # type: ignore[attr-defined]
            run.bold = True
        else:
            paragraph.add_run(part)  # type: ignore[attr-defined]


def build_resume_docx_bytes(
    *,
    full_name: str,
    target_role: str,
    company: str,
    tailored_summary: str,
    resume_markdown: str,
) -> bytes:
    """Build a crisp, single-column ATS-friendly DOCX document."""
    from docx import Document
    from docx.shared import Inches, Pt, RGBColor

    doc = Document()
    for sec in doc.sections:
        sec.top_margin = Inches(0.55)
        sec.bottom_margin = Inches(0.55)
        sec.left_margin = Inches(0.65)
        sec.right_margin = Inches(0.65)

    style = doc.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(10.5)
    style.font.color.rgb = RGBColor(0x1C, 0x19, 0x17)
    # v6 India: DOCX is already Unicode; also name a complex-script font that covers Devanagari + Odia
    # (Nirmala UI ships with Windows) so Word doesn't pick a font without those glyphs.
    try:
        from docx.oxml.ns import qn

        rpr = style.element.get_or_add_rPr()
        rfonts = rpr.find(qn("w:rFonts"))
        if rfonts is None:
            rfonts = rpr.makeelement(qn("w:rFonts"), {})
            rpr.append(rfonts)
        rfonts.set(qn("w:cs"), "Nirmala UI")
    except Exception:
        pass

    title_name = (full_name or "").strip()
    if title_name and not resume_markdown.lstrip().startswith("# "):
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(2)
        r = p.add_run(title_name)
        r.bold = True
        r.font.size = Pt(16)
        if target_role:
            sub = doc.add_paragraph()
            sub.paragraph_format.space_after = Pt(6)
            sr = sub.add_run(f"Target Role: {target_role}" + (f" @ {company}" if company else ""))
            sr.font.size = Pt(10)
            sr.font.color.rgb = RGBColor(0x6B, 0x65, 0x5D)

    if tailored_summary.strip() and "summary" not in resume_markdown.lower()[:220]:
        hp = doc.add_paragraph()
        hp.paragraph_format.space_before = Pt(4)
        hp.paragraph_format.space_after = Pt(2)
        hr = hp.add_run("PROFESSIONAL SUMMARY")
        hr.bold = True
        hr.font.size = Pt(11)
        hr.font.color.rgb = RGBColor(0x1C, 0x19, 0x17)

        sp = doc.add_paragraph()
        sp.paragraph_format.space_after = Pt(6)
        _add_formatted_runs(sp, tailored_summary.strip())

    for raw_line in resume_markdown.splitlines():
        line = raw_line.rstrip()
        stripped = line.strip()
        if not stripped:
            continue
        if stripped in ("---", "***", "___"):
            continue
        if stripped.startswith("# "):
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(2)
            p.paragraph_format.space_after = Pt(4)
            r = p.add_run(_strip_md_inline(stripped[2:]))
            r.bold = True
            r.font.size = Pt(16)
            continue
        if stripped.startswith("## "):
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(8)
            p.paragraph_format.space_after = Pt(2)
            r = p.add_run(_strip_md_inline(stripped[3:]).upper())
            r.bold = True
            r.font.size = Pt(11)
            r.font.color.rgb = RGBColor(0x1C, 0x19, 0x17)
            continue
        if stripped.startswith("### "):
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(5)
            p.paragraph_format.space_after = Pt(1)
            r = p.add_run(_strip_md_inline(stripped[4:]))
            r.bold = True
            r.font.size = Pt(10.5)
            continue
        if stripped.startswith(("- ", "* ", "• ")):
            p = doc.add_paragraph(style="List Bullet")
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(2)
            _add_formatted_runs(p, stripped[2:].strip())
            continue

        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(3)
        _add_formatted_runs(p, stripped)

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _wrap_text(text: str, max_chars: int) -> list[str]:
    words = text.split()
    if not words:
        return [""]
    lines: list[str] = []
    cur = words[0]
    for w in words[1:]:
        if len(cur) + 1 + len(w) <= max_chars:
            cur += " " + w
        else:
            lines.append(cur)
            cur = w
    lines.append(cur)
    return lines


def _pdf_escape(text: str) -> str:
    safe = _to_ascii_safe(text)
    return safe.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def build_resume_pdf_bytes(
    *,
    full_name: str,
    target_role: str,
    company: str,
    tailored_summary: str,
    resume_markdown: str,
) -> bytes:
    """Build a clean, multi-page ATS-readable PDF (Type1 Helvetica) with zero external dependencies."""
    # v6 India: prefer the Unicode writer (embedded Noto fonts: Latin + Devanagari + Odia) so Hindi/Odia
    # text no longer becomes "?". Falls back to the Latin-1 writer below if fpdf2/fonts are unavailable.
    try:
        from app.agents.resume_pdf_unicode import build_unicode_resume_pdf

        unicode_pdf = build_unicode_resume_pdf(
            full_name=full_name,
            target_role=target_role,
            company=company,
            tailored_summary=tailored_summary,
            resume_markdown=resume_markdown,
        )
        if unicode_pdf:
            return unicode_pdf
    except Exception:
        pass
    page_w = 595.0  # A4
    page_h = 842.0
    margin_x = 46.0
    top_y = 796.0
    bottom_y = 48.0

    # Build drawing operations as (font, size, x, line_height, text, draw_rule)
    ops: list[tuple[str, float, float, float, str, bool]] = []

    title_name = (full_name or "").strip()
    if title_name and not resume_markdown.lstrip().startswith("# "):
        ops.append(("F2", 16.0, margin_x, 20.0, title_name, False))
        if target_role:
            sub = f"Target Role: {target_role}" + (f" @ {company}" if company else "")
            ops.append(("F1", 10.0, margin_x, 15.0, sub, True))

    if tailored_summary.strip() and "summary" not in resume_markdown.lower()[:220]:
        ops.append(("F2", 11.0, margin_x, 16.0, "PROFESSIONAL SUMMARY", True))
        for wrapped in _wrap_text(_strip_md_inline(tailored_summary.strip()), 92):
            ops.append(("F1", 10.0, margin_x, 13.5, wrapped, False))
        ops.append(("F1", 10.0, margin_x, 6.0, "", False))

    for raw_line in resume_markdown.splitlines():
        stripped = raw_line.strip()
        if not stripped:
            ops.append(("F1", 10.0, margin_x, 5.0, "", False))
            continue
        if stripped in ("---", "***", "___"):
            continue
        if stripped.startswith("# "):
            ops.append(("F2", 16.0, margin_x, 21.0, _strip_md_inline(stripped[2:]), True))
        elif stripped.startswith("## "):
            ops.append(("F1", 10.0, margin_x, 5.0, "", False))
            ops.append(("F2", 11.0, margin_x, 16.0, _strip_md_inline(stripped[3:]).upper(), True))
        elif stripped.startswith("### "):
            ops.append(("F2", 10.5, margin_x, 14.5, _strip_md_inline(stripped[4:]), False))
        elif stripped.startswith(("- ", "* ", "• ")):
            bullet_body = _strip_md_inline(stripped[2:].strip())
            wrapped_lines = _wrap_text(bullet_body, 86)
            for idx, wl in enumerate(wrapped_lines):
                prefix = "- " if idx == 0 else "  "
                ops.append(("F1", 10.0, margin_x + 10.0, 13.5, f"{prefix}{wl}", False))
        else:
            for wl in _wrap_text(_strip_md_inline(stripped), 92):
                ops.append(("F1", 10.0, margin_x, 13.5, wl, False))

    pages_streams: list[str] = []
    cur_cmds: list[str] = []
    y = top_y

    for font, size, x, lh, text, draw_rule in ops:
        if y - lh < bottom_y:
            pages_streams.append("\n".join(cur_cmds))
            cur_cmds = []
            y = top_y

        if text:
            cur_cmds.append(
                f"BT /{font} {size:.1f} Tf 0.11 0.10 0.09 rg 1 0 0 1 {x:.1f} {y:.1f} Tm ({_pdf_escape(text)}) Tj ET"
            )
        if draw_rule:
            rule_y = y - 3.5
            cur_cmds.append(
                f"0.82 0.80 0.76 RG 0.6 w {margin_x:.1f} {rule_y:.1f} m {page_w - margin_x:.1f} {rule_y:.1f} l S"
            )
            y -= 4.0
        y -= lh

    if cur_cmds or not pages_streams:
        pages_streams.append("\n".join(cur_cmds))

    # Assemble minimal valid PDF 1.4 object table
    objects: list[bytes] = []
    # 1: Catalog, 2: Pages, 3: F1 Helvetica, 4: F2 Helvetica-Bold
    num_pages = len(pages_streams)
    page_ids: list[int] = []
    content_ids: list[int] = []
    next_id = 5
    for _ in range(num_pages):
        page_ids.append(next_id)
        content_ids.append(next_id + 1)
        next_id += 2

    objects.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    kids_str = " ".join(f"{pid} 0 R" for pid in page_ids)
    objects.append(f"<< /Type /Pages /Kids [{kids_str}] /Count {num_pages} >>".encode("ascii"))
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>")
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>")

    for pid, cid, stream_txt in zip(page_ids, content_ids, pages_streams):
        stream_bytes = stream_txt.encode("latin-1", "replace")
        page_obj = (
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {page_w:.0f} {page_h:.0f}] "
            f"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents {cid} 0 R >>"
        ).encode("ascii")
        content_obj = (
            f"<< /Length {len(stream_bytes)} >>\nstream\n".encode("ascii")
            + stream_bytes
            + b"\nendstream"
        )
        objects.append(page_obj)
        objects.append(content_obj)

    out = io.BytesIO()
    out.write(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets: list[int] = [0]
    for idx, body in enumerate(objects, start=1):
        offsets.append(out.tell())
        out.write(f"{idx} 0 obj\n".encode("ascii"))
        out.write(body)
        out.write(b"\nendobj\n")

    xref_pos = out.tell()
    out.write(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    out.write(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        out.write(f"{off:010d} 00000 n \n".encode("ascii"))
    out.write(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii")
    )
    return out.getvalue()
