"""Write latest.json (the in-app update manifest) for a release.

Usage (after the Windows build, and ideally after the macOS CI attached the DMGs):
    python scripts/make_latest_json.py --highlight "..." --highlight "..."

Reads APP_VERSION from backend/app/config.py, hashes dist/YuvaSangrakshanYojana-Setup-vX.Y.Z.exe,
and writes dist/latest.json and landing/latest.json. The mac block is filled for this version only
when both DMGs are attached to the GitHub release (checked with `gh`); otherwise the previous
landing/latest.json mac block is kept, so Mac users are never offered a release they can't download.
Upload dist/latest.json to the release and deploy the website afterwards.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = "jyotiprakash2003/yuva-sangrakshan-yojana"
DL = f"https://github.com/{REPO}/releases/download"
SITE = "https://yuva-sangrakshan-yojana.vercel.app"

# Last Mac build before v6.1.0 (v6.0.1 shipped Windows-only, with old v6.0 DMG names)
FALLBACK_MAC = {
    "version": "6.0.0",
    "arm64_url": f"{DL}/v6.0.0/YuvaSangrakshanYojana-macOS-arm64-v6.0.dmg",
    "x64_url": f"{DL}/v6.0.0/YuvaSangrakshanYojana-macOS-x64-v6.0.dmg",
    "download_page": f"{SITE}/#download",
}


def app_version() -> str:
    text = (ROOT / "backend" / "app" / "config.py").read_text(encoding="utf-8")
    m = re.search(r'APP_VERSION\s*=\s*"(\d+\.\d+\.\d+)"', text)
    if not m:
        sys.exit("APP_VERSION not found")
    return m.group(1)


def release_assets(tag: str) -> set[str]:
    try:
        out = subprocess.run(
            ["gh", "release", "view", tag, "--repo", REPO, "--json", "assets"],
            capture_output=True, text=True, check=True, timeout=60,
        ).stdout
        return {a["name"] for a in json.loads(out).get("assets", [])}
    except Exception as exc:
        print(f"warning: could not list release assets for {tag}: {exc}", file=sys.stderr)
        return set()


DEFAULT_FEATURES = {"share_cards": True, "ghost_signals": True, "checkin_notifications": True}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--highlight", action="append", default=[], help="One line for the update banner (repeatable).")
    ap.add_argument("--min-supported", default="6.0.0")
    ap.add_argument("--released-at", default=dt.date.today().isoformat())
    ap.add_argument("--no-mac-check", action="store_true", help="Keep the previous mac block without asking gh.")
    args = ap.parse_args()

    version = app_version()
    tag = f"v{version}"
    setup_name = f"YuvaSangrakshanYojana-Setup-{tag}.exe"
    setup = ROOT / "dist" / setup_name
    if not setup.is_file():
        sys.exit(f"missing {setup}; build first")
    sha = hashlib.sha256(setup.read_bytes()).hexdigest()

    landing_json = ROOT / "landing" / "latest.json"
    previous: dict = {}
    if landing_json.is_file():
        try:
            previous = json.loads(landing_json.read_text(encoding="utf-8"))
        except ValueError:
            previous = {}

    mac = dict(previous.get("mac") or FALLBACK_MAC)
    arm = f"YuvaSangrakshanYojana-macOS-arm64-{tag}.dmg"
    x64 = f"YuvaSangrakshanYojana-macOS-x64-{tag}.dmg"
    if not args.no_mac_check:
        assets = release_assets(tag)
        if arm in assets and x64 in assets:
            mac = {
                "version": version,
                "arm64_url": f"{DL}/{tag}/{arm}",
                "x64_url": f"{DL}/{tag}/{x64}",
                "download_page": f"{SITE}/#download",
            }
        else:
            print(f"note: DMGs for {tag} not attached yet; mac stays on {mac.get('version')}", file=sys.stderr)

    manifest = {
        "version": version,
        "released_at": args.released_at,
        "notes_url": f"https://github.com/{REPO}/releases/tag/{tag}",
        "highlights": args.highlight or list(previous.get("highlights") or []),
        "min_supported_version": args.min_supported,
        "windows": {
            "setup_url": f"{DL}/{tag}/{setup_name}",
            "setup_sha256": sha,
            "setup_size": setup.stat().st_size,
        },
        "mac": mac,
        # v7 kill switches: kept from the previous manifest so a switch turned off stays off.
        # Edit landing/latest.json and redeploy the website to change one without a release.
        "features": dict(previous.get("features") or DEFAULT_FEATURES),
    }
    text = json.dumps(manifest, indent=2) + "\n"
    for out in (ROOT / "dist" / "latest.json", landing_json):
        out.write_text(text, encoding="utf-8")
        print(f"wrote {out}")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
