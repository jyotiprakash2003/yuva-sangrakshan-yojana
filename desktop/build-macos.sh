#!/usr/bin/env bash
# Build the unsigned macOS beta: .app -> self-test -> .dmg (+ .sha256).
# Run on a Mac (or a GitHub macOS runner) from the repo root, after `npm run build` in frontend/
# and `pip install -r desktop/requirements-desktop.txt`.
#
#   bash desktop/build-macos.sh            # uses `python3` on PATH
#   PYTHON=/path/to/python bash desktop/build-macos.sh
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
PYTHON="${PYTHON:-python3}"

if [[ "$(uname -s)" != "Darwin" ]]; then
  echo "build-macos.sh must run on macOS" >&2
  exit 1
fi
if [[ ! -f frontend/out/index.html ]]; then
  echo "frontend/out/index.html missing: run 'npm ci && npm run build' in frontend/ first" >&2
  exit 1
fi

case "$("$PYTHON" -c 'import platform; print(platform.machine())')" in
  arm64) ARCH_LABEL="arm64" ;;
  x86_64) ARCH_LABEL="x64" ;;
  *) echo "Unsupported architecture" >&2; exit 1 ;;
esac

# full APP_VERSION, e.g. 6.0.1 (patch releases get their own file names)
VERSION="$("$PYTHON" - <<'PY'
import re, pathlib
m = re.search(r'APP_VERSION\s*=\s*"(\d+\.\d+\.\d+)', pathlib.Path("backend/app/config.py").read_text(encoding="utf-8"))
print(m.group(1))
PY
)"
DMG_NAME="YuvaSangrakshanYojana-macOS-${ARCH_LABEL}-v${VERSION}.dmg"
echo "=== Building ${DMG_NAME} ==="

echo "[1/4] PyInstaller .app"
"$PYTHON" -m PyInstaller --noconfirm --clean --distpath dist --workpath build desktop/ysy-macos.spec
APP="dist/YuvaSangrakshanYojana.app"
BIN="$APP/Contents/MacOS/YuvaSangrakshanYojana"
test -x "$BIN"
file "$BIN"

echo "[2/4] Self-test of the frozen binary (headless backend + /api/health + frontend)"
SMOKE_DIR="$(mktemp -d)"
"$BIN" --version
YSY_DATA_DIR="$SMOKE_DIR" "$BIN" --self-test | tee "$SMOKE_DIR/self-test.out"
grep -q "SELF_TEST=OK" "$SMOKE_DIR/self-test.out"
rm -rf "$SMOKE_DIR"

echo "[3/4] DMG"
STAGE="$(mktemp -d)/stage"
mkdir -p "$STAGE"
cp -R "$APP" "$STAGE/Yuva Sangrakshan Yojana.app"
ln -s /Applications "$STAGE/Applications"
cat > "$STAGE/READ ME FIRST.txt" <<'TXT'
Yuva Sangrakshan Yojana for macOS (Beta, unsigned)

1. Drag "Yuva Sangrakshan Yojana" onto the Applications folder.
2. Open it from Applications. macOS will say it can't verify the developer. Click Done.
3. Open System Settings -> Privacy & Security, scroll down, click "Open Anyway"
   next to Yuva Sangrakshan Yojana, then confirm with your password.
   (Or in Terminal: xattr -dr com.apple.quarantine "/Applications/Yuva Sangrakshan Yojana.app")
4. From then on it opens normally.
TXT
mkdir -p dist
rm -f "dist/$DMG_NAME"
hdiutil create -volname "Yuva Sangrakshan Yojana" -srcfolder "$STAGE" -ov -format UDZO "dist/$DMG_NAME"
hdiutil verify "dist/$DMG_NAME"

echo "[4/4] Checksum"
(cd dist && shasum -a 256 "$DMG_NAME" > "$DMG_NAME.sha256" && cat "$DMG_NAME.sha256")
echo "=== Done: dist/$DMG_NAME ==="
