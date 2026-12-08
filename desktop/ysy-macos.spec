# -*- mode: python ; coding: utf-8 -*-
# macOS (beta) build: produces dist/YuvaSangrakshanYojana.app for the architecture of the Python
# that runs PyInstaller (arm64 on Apple silicon runners, x86_64 on Intel runners). Unsigned;
# PyInstaller ad-hoc signs the bundle, which Apple silicon requires.
#
#   pyinstaller --noconfirm --clean desktop/ysy-macos.spec
import re
from pathlib import Path

from PyInstaller.utils.hooks import collect_all, collect_submodules

ROOT = Path(SPECPATH).resolve().parent
BACKEND = ROOT / "backend"
FRONTEND_OUT = ROOT / "frontend" / "out"
CONTRACTS = ROOT / "contracts"
ICON_ICO = ROOT / "desktop" / "ysy-logo.ico"
ICON_ICNS = ROOT / "desktop" / "ysy-logo.icns"

_ver = re.search(r'APP_VERSION\s*=\s*"([^"]+)"', (BACKEND / "app" / "config.py").read_text(encoding="utf-8"))
APP_VERSION = _ver.group(1) if _ver else "0.0.0"

datas = [
    (str(FRONTEND_OUT), "frontend_out"),
    (str(CONTRACTS), "contracts"),
    (str(ICON_ICO), "desktop"),
]
binaries = []
hiddenimports = [
    "app",
    "app.main",
    "app.config",
    "app.api.routes",
    "app.api.platform_routes",
    # v6.1.0 in-app updates
    "app.updates",
    "app.updates.service",
    "app.api.update_routes",
    "app.db.database",
    "app.events.bus",
    "app.harness.manager",
    "app.harness.antigravity_adapter",
    "app.harness.claude_adapter",
    "app.harness.api_adapter",
    "app.harness.secrets_store",
    "app.harness.model_selection",
    "app.harness.hunt_control",
    "app.scrapers.ats_scraper",
    "app.scrapers.feed_scraper",
    "app.scrapers.jobspy_scraper",
    "app.scrapers.normalizer",
    "app.agents.collector_sahab",
    "app.agents.vidhayak_ji",
    "app.agents.pa_sir",
    "app.agents.resume_export",
    "app.pipeline.morning_hunt",
    "app.pipeline.scheduler",
    "app.platform",
    "app.platform.paths",
    "app.platform.locks",
    "app.platform.proc",
    "app.platform.instance",
    "app.platform.cli_paths",
    "app.platform.keychain",
    "app.platform.launchd",
    "app.platform.macos_startup",
    "app.platform.macos_tasks",
    "app.platform.notify",
    "app.platform.digest",
    "app.platform.windows_tasks",
    "app.platform.windows_startup",
    "app.platform.headless_lock",
    "macos_shell",
    "multipart",
    "python_multipart",
    "sse_starlette",
    "sse_starlette.sse",
    "pypdf",
    "docx",
    "feedparser",
    "jsonschema",
    "pystray._darwin",
    "webview.platforms.cocoa",
    "AppKit",
    "Foundation",
    "WebKit",
    "objc",
    "PyObjCTools",
    "PyObjCTools.AppHelper",
    "PyObjCTools.MachSignals",
]

for pkg in ("uvicorn", "fastapi", "starlette", "webview", "jobspy", "tls_client", "curl_cffi", "bs4", "lxml"):
    try:
        d, b, h = collect_all(pkg)
        datas += d
        binaries += b
        hiddenimports += h
    except Exception:
        pass

hiddenimports += collect_submodules("uvicorn")

a = Analysis(
    [str(ROOT / "desktop" / "desktop_launcher.py")],
    pathex=[str(BACKEND), str(ROOT / "desktop")],
    binaries=binaries,
    datas=datas,
    hiddenimports=list(set(hiddenimports)),
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    # Windows-only GUI backends pywebview/pystray ship; never usable on macOS
    excludes=["tkinter", "matplotlib", "pytest", "clr", "pythonnet", "webview.platforms.winforms",
              "webview.platforms.edgechromium", "webview.platforms.mshtml", "webview.platforms.win32",
              "pystray._win32"],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="YuvaSangrakshanYojana",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    argv_emulation=False,
    target_arch=None,  # the runner's native arch (arm64 / x86_64)
    codesign_identity=None,
    entitlements_file=None,
    icon=str(ICON_ICNS),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="YuvaSangrakshanYojana",
)

app = BUNDLE(
    coll,
    name="YuvaSangrakshanYojana.app",
    icon=str(ICON_ICNS),
    bundle_identifier="in.ysy.desktop",
    version=APP_VERSION,
    info_plist={
        "CFBundleName": "Yuva Sangrakshan Yojana",
        "CFBundleDisplayName": "Yuva Sangrakshan Yojana",
        "CFBundleShortVersionString": APP_VERSION,
        "CFBundleVersion": APP_VERSION,
        "LSMinimumSystemVersion": "11.0",
        "NSHighResolutionCapable": True,
        "LSUIElement": False,
        "LSApplicationCategoryType": "public.app-category.productivity",
        "NSHumanReadableCopyright": "MIT License. Yuva Sangrakshan Yojana contributors.",
        # The app talks to its own backend on 127.0.0.1 over plain http
        "NSAppTransportSecurity": {"NSAllowsLocalNetworking": True, "NSAllowsArbitraryLoads": True},
        "NSAppleEventsUsageDescription": "Used to show desktop notifications for your Morning Hunt digest.",
    },
)
