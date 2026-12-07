"""Regenerate desktop/ysy-logo.icns from the 1024px app logo (Pillow writes ICNS on any OS).

    python desktop/make_icns.py
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "frontend" / "public" / "avatars" / "ysy-logo.png"
OUT = ROOT / "desktop" / "ysy-logo.icns"


def main() -> None:
    img = Image.open(SRC).convert("RGBA")
    if img.size != (1024, 1024):
        img = img.resize((1024, 1024), Image.LANCZOS)
    img.save(OUT, format="ICNS", sizes=[(16, 16), (32, 32), (64, 64), (128, 128), (256, 256), (512, 512), (1024, 1024)])
    print(f"wrote {OUT} ({OUT.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
