# Manual visual check for the Unicode resume PDF (needs fpdf2, uharfbuzz, pymupdf on PYTHONPATH).
# Usage: python scratch_tests/pdf_check.py <out-prefix>  -> writes <out-prefix>.pdf and .png
import sys, os
sys.path.insert(0, "backend")
from app.agents.resume_export import build_resume_pdf_bytes
md = """# ଜ୍ୟୋତି ପ୍ରକାଶ (Jyoti Prakash)
## Summary
Fresher from Bhubaneswar. हिन्दी: मैं सॉफ्टवेयर इंजीनियर बनना चाहता हूँ। Expected ₹4.5 LPA.
## Languages
- ଓଡ଼ିଆ (Odia) — native; କ୍ଷ୍ମ ଶ୍ରୀ ଜଗନ୍ନାଥ
- हिन्दी — fluent; क्षत्रिय श्री प्रधानमंत्री
- English — fluent
"""
b = build_resume_pdf_bytes(full_name="Test", target_role="SDE", company="TCS", tailored_summary="", resume_markdown=md)
out = sys.argv[1]
open(out + ".pdf", "wb").write(b)
print("bytes", len(b), b[:8])
import fitz
doc = fitz.open(out + ".pdf")
print("fonts", [f[3] for f in doc[0].get_fonts()])
txt = doc[0].get_text()
print(txt)
print("has ?", "?" in txt)
doc[0].get_pixmap(dpi=110).save(out + ".png")
