"""Extract resume text the way a simple ATS would, and detect layout problems.

Layout checks need the original file (PDF/DOCX). Each layout signal is ``True`` (problem
found), ``False`` (checked, no problem) or ``None`` (not checked for this file type).
"""

from __future__ import annotations

import io
import re
import statistics
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
_PHONE_RE = re.compile(r"(?:\+?91[\s\-]?)?(?:\(?0?\)?[\s\-]?)?[6-9]\d{4}[\s\-]?\d{5}\b|\+\d{1,3}[\s\-]?\d{3,4}[\s\-]?\d{3,4}[\s\-]?\d{3,4}")


@dataclass
class LayoutReport:
    file_type: str = "text"  # pdf | docx | text
    page_count: int | None = None
    multi_column: bool | None = None
    tables: bool | None = None
    header_footer_contact_only: bool | None = None
    text_boxes_or_images: bool | None = None
    scanned_or_image_only: bool | None = None
    notes: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "file_type": self.file_type,
            "page_count": self.page_count,
            "multi_column": self.multi_column,
            "tables": self.tables,
            "header_footer_contact_only": self.header_footer_contact_only,
            "text_boxes_or_images": self.text_boxes_or_images,
            "scanned_or_image_only": self.scanned_or_image_only,
            "notes": list(self.notes),
        }


def has_contact(text: str) -> bool:
    return bool(_EMAIL_RE.search(text or "") or _PHONE_RE.search(text or ""))


# ---------------------------------------------------------------------------
# PDF
# ---------------------------------------------------------------------------


def _mat_mul(a: list[float], b: list[float]) -> list[float]:
    """Multiply 2D affine matrices [a b c d e f] (PDF order: a x b)."""
    return [
        a[0] * b[0] + a[1] * b[2],
        a[0] * b[1] + a[1] * b[3],
        a[2] * b[0] + a[3] * b[2],
        a[2] * b[1] + a[3] * b[3],
        a[4] * b[0] + a[5] * b[2] + b[4],
        a[4] * b[1] + a[5] * b[3] + b[5],
    ]


def _shown_text(operands: list[Any], op: bytes) -> str:
    if op == b"TJ":
        parts: list[str] = []
        arr = operands[0] if operands else []
        for item in arr if isinstance(arr, list) else []:
            if isinstance(item, (int, float)) or item.__class__.__name__ in ("FloatObject", "NumberObject"):
                try:
                    if float(item) < -200:
                        parts.append(" ")
                except (TypeError, ValueError):
                    pass
            else:
                parts.append(str(item))
        return "".join(parts)
    if not operands:
        return ""
    return str(operands[-1])


def _pdf_fragments_ops(page: Any) -> list[tuple[float, float, str, float]]:
    """Walk the page content stream and return (x, y, text, approx_width) per text-show op.

    Unlike ``extract_text`` (which merges everything on a baseline), this keeps separate runs,
    so text that sits side by side in two columns stays separate.
    """
    contents = page.get_contents()
    if contents is None:
        return []
    ops = contents.operations
    frags: list[tuple[float, float, str, float]] = []
    ctm = [1.0, 0.0, 0.0, 1.0, 0.0, 0.0]
    stack: list[list[float]] = []
    tm = [1.0, 0.0, 0.0, 1.0, 0.0, 0.0]
    tlm = list(tm)
    font_size = 10.0
    leading = 0.0

    def nums(operands: list[Any]) -> list[float]:
        return [float(x) for x in operands]

    for operands, op in ops:
        try:
            if op == b"q":
                stack.append(list(ctm))
            elif op == b"Q":
                ctm = stack.pop() if stack else ctm
            elif op == b"cm":
                ctm = _mat_mul(nums(operands), ctm)
            elif op == b"BT":
                tm = [1.0, 0.0, 0.0, 1.0, 0.0, 0.0]
                tlm = list(tm)
            elif op == b"Tf":
                font_size = float(operands[1])
            elif op == b"TL":
                leading = float(operands[0])
            elif op == b"Tm":
                tm = nums(operands)
                tlm = list(tm)
            elif op in (b"Td", b"TD"):
                tx, ty = nums(operands)
                if op == b"TD":
                    leading = -ty
                tlm = _mat_mul([1, 0, 0, 1, tx, ty], tlm)
                tm = list(tlm)
            elif op == b"T*":
                tlm = _mat_mul([1, 0, 0, 1, 0, -leading], tlm)
                tm = list(tlm)
            elif op in (b"Tj", b"TJ", b"'", b'"'):
                if op in (b"'", b'"'):
                    tlm = _mat_mul([1, 0, 0, 1, 0, -leading], tlm)
                    tm = list(tlm)
                text = _shown_text(operands, op)
                dev = _mat_mul(tm, ctm)
                scale = abs(dev[0]) or 1.0
                width = len(text) * font_size * 0.5 * scale
                if text.strip():
                    frags.append((dev[4], dev[5], text.strip(), width))
                # Advance the text matrix roughly so following runs land after this one.
                tm = _mat_mul([1, 0, 0, 1, len(text) * font_size * 0.5, 0], tm)
        except Exception:
            continue
    return frags


def _pdf_fragments(page: Any) -> list[tuple[float, float, str]]:
    """Return (x, y, text) for each text-show operation on a PDF page."""
    frags: list[tuple[float, float, str]] = []

    def visitor(text: str, cm: Any, tm: Any, _font: Any, _size: Any) -> None:
        if not text or not text.strip():
            return
        try:
            x = float(tm[4]) * float(cm[0]) + float(tm[5]) * float(cm[2]) + float(cm[4])
            y = float(tm[4]) * float(cm[1]) + float(tm[5]) * float(cm[3]) + float(cm[5])
        except Exception:
            return
        frags.append((x, y, text.strip()))

    try:
        page.extract_text(visitor_text=visitor)
    except Exception:
        return []
    return frags


_DATEISH_RE = re.compile(
    r"^(?:[A-Za-z]{3,9}\.?\s*\d{4}|\d{1,2}/\d{4}|\d{4})(?:\s*(?:-|–|—|to)\s*(?:[A-Za-z]{3,9}\.?\s*\d{4}|\d{1,2}/\d{4}|\d{4}|present|current|now))?$",
    re.IGNORECASE,
)


def _detect_pdf_columns(frags: list[tuple[float, float, str, float]], page_width: float) -> bool:
    """Heuristic: many rows hold two independent text runs far apart horizontally."""
    if len(frags) < 8 or page_width <= 0:
        return False
    rows: dict[int, list[tuple[float, str, float]]] = {}
    for x, y, t, w in frags:
        rows.setdefault(int(round(y / 3.0)), []).append((x, t, w))
    split_rows = 0
    right_starts: list[float] = []
    for items in rows.values():
        items.sort()
        if len(items) < 2:
            continue
        # Find the widest gap between consecutive run starts (approximate run end by char width).
        best_gap = 0.0
        best_idx = -1
        for i in range(len(items) - 1):
            x0, _t0, w0 = items[i]
            x1 = items[i + 1][0]
            gap = x1 - (x0 + w0)
            if gap > best_gap:
                best_gap, best_idx = gap, i
        if best_idx < 0 or best_gap < page_width * 0.06:
            continue
        left = " ".join(t for _, t, _w in items[: best_idx + 1]).strip()
        right = " ".join(t for _, t, _w in items[best_idx + 1 :]).strip()
        if len(left) >= 10 and len(right) >= 10 and not _DATEISH_RE.match(right):
            split_rows += 1
            right_starts.append(items[best_idx + 1][0])
    total_rows = len(rows)
    if split_rows < 5 or split_rows < total_rows * 0.25:
        return False
    # Right column should start at a consistent x (a real column, not ragged text).
    try:
        spread = statistics.pstdev(right_starts)
    except statistics.StatisticsError:
        spread = 0.0
    return spread <= page_width * 0.08


def analyze_pdf(raw: bytes) -> tuple[str, LayoutReport]:
    from pypdf import PdfReader

    report = LayoutReport(file_type="pdf")
    reader = PdfReader(io.BytesIO(raw))
    pages_text: list[str] = []
    column_pages = 0
    image_pages = 0
    report.page_count = len(reader.pages)
    for page in reader.pages:
        text = (page.extract_text() or "").strip()
        pages_text.append(text)
        try:
            width = float(page.mediabox.width)
        except Exception:
            width = 612.0
        try:
            frags = _pdf_fragments_ops(page)
        except Exception:
            frags = []
        if not frags:
            frags = [(x, y, t, len(t) * 5.0) for x, y, t in _pdf_fragments(page)]
        if _detect_pdf_columns(frags, width):
            column_pages += 1
        try:
            has_images = len(page.images) > 0
        except Exception:
            has_images = False
        if has_images and len(text) < 80:
            image_pages += 1
    full = "\n\n".join(t for t in pages_text if t).strip()
    report.multi_column = column_pages > 0
    report.scanned_or_image_only = (len(full) < 200 and report.page_count > 0) or (
        image_pages > 0 and image_pages >= max(1, report.page_count // 2 + 1)
    )
    # Tables, headers/footers and text boxes cannot be told apart reliably in a PDF.
    report.tables = None
    report.header_footer_contact_only = None
    report.text_boxes_or_images = None
    if report.multi_column:
        report.notes.append(f"Two-column layout detected on {column_pages} page(s).")
    return full, report


# ---------------------------------------------------------------------------
# DOCX
# ---------------------------------------------------------------------------


def analyze_docx(raw: bytes) -> tuple[str, LayoutReport]:
    import docx

    report = LayoutReport(file_type="docx")
    doc = docx.Document(io.BytesIO(raw))
    body_parts = [p.text.strip() for p in doc.paragraphs if p.text and p.text.strip()]
    table_parts: list[str] = []
    for table in doc.tables:
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells if c.text and c.text.strip()]
            if cells:
                table_parts.append(" | ".join(cells))
    body_text = "\n".join(body_parts)
    table_text = "\n".join(table_parts)

    # Many ATS flatten tables badly; flag when a table holds real content.
    report.tables = len(table_text) >= 40

    # Multi-column sections: <w:cols w:num="2"> in section properties.
    multi = False
    try:
        for section in doc.sections:
            cols = section._sectPr.xpath("./w:cols")
            for c in cols:
                num = c.get("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}num")
                if num and int(num) > 1:
                    multi = True
    except Exception:
        pass
    # Layout tables with 2+ wide columns are the other common way to build two columns.
    if not multi and doc.tables:
        for table in doc.tables:
            try:
                if len(table.columns) >= 2 and len(table.rows) >= 3 and len(table.rows[0].cells) >= 2:
                    col_lens = [
                        sum(len(row.cells[i].text) for row in table.rows) for i in range(min(2, len(table.columns)))
                    ]
                    if min(col_lens) >= 150:
                        multi = True
            except Exception:
                continue
    report.multi_column = multi

    # Text boxes (w:txbxContent) and pictures are skipped by most parsers.
    xml = ""
    try:
        xml = doc.element.body.xml
    except Exception:
        pass
    has_textbox = "txbxContent" in xml
    has_images = len(doc.inline_shapes) > 0 if hasattr(doc, "inline_shapes") else False
    report.text_boxes_or_images = has_textbox or (has_images and len(body_text) < 300)
    if has_textbox:
        report.notes.append("Some text sits in text boxes, which many ATS skip.")

    # Contact details only in header/footer.
    hf_text = []
    try:
        for section in doc.sections:
            for part in (section.header, section.footer):
                hf_text.extend(p.text for p in part.paragraphs if p.text)
                for t in part.tables:
                    for row in t.rows:
                        hf_text.extend(c.text for c in row.cells if c.text)
    except Exception:
        pass
    hf_joined = "\n".join(hf_text)
    report.header_footer_contact_only = has_contact(hf_joined) and not has_contact(body_text + "\n" + table_text)

    ats_text = "\n".join(x for x in (body_text, table_text) if x).strip()
    report.scanned_or_image_only = len(ats_text) < 200 and (has_images or has_textbox)
    return ats_text, report


def analyze_file(filename: str, raw: bytes) -> tuple[str, LayoutReport]:
    """Extract ATS-view text + layout signals. Falls back to a text-only report."""
    ext = Path(filename or "").suffix.lower()
    if ext == ".pdf":
        return analyze_pdf(raw)
    if ext == ".docx":
        return analyze_docx(raw)
    text = raw.decode("utf-8", errors="replace").strip()
    return text, LayoutReport(file_type="text")
