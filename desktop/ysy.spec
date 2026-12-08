# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path
from PyInstaller.utils.hooks import collect_all, collect_submodules, copy_metadata

ROOT = Path(SPECPATH).resolve().parent
BACKEND = ROOT / "backend"
FRONTEND_OUT = ROOT / "frontend" / "out"
CONTRACTS = ROOT / "contracts"
ICON_FILE = ROOT / "desktop" / "ysy-logo.ico"

datas = [
    (str(FRONTEND_OUT), "frontend_out"),
    (str(CONTRACTS), "contracts"),
    (str(ICON_FILE), "desktop"),
    # v6 India: Noto fonts (OFL) for Unicode (Hindi/Odia) resume PDF export
    (str(BACKEND / "app" / "assets" / "fonts"), "app/assets/fonts"),
]
binaries = []
hiddenimports = [
    "app",
    "app.main",
    "app.config",
    "app.api.routes",
    "app.db.database",
    "app.events.bus",
    "app.harness.manager",
    "app.harness.antigravity_adapter",
    "app.harness.claude_adapter",
    "app.harness.api_adapter",
    "app.harness.secrets_store",
    "app.scrapers.ats_scraper",
    "app.scrapers.feed_scraper",
    "app.scrapers.jobspy_scraper",
    "app.scrapers.normalizer",
    "app.agents.collector_sahab",
    "app.agents.vidhayak_ji",
    "app.agents.pa_sir",
    "app.agents.resume_export",
    "app.agents.resume_pdf_unicode",
    "app.scrapers.scam_shield",
    "app.scrapers.india_prefilter",
    "app.scrapers.india_watchlist",
    "app.api.india_routes",
    "app.pipeline.morning_hunt",
    "app.pipeline.scheduler",
    "app.platform",
    "app.platform.windows_tasks",
    "app.platform.windows_startup",
    "app.platform.headless_lock",
    # v6 platform layer (macOS beta + digest notifications)
    "app.platform.paths",
    "app.platform.locks",
    "app.platform.proc",
    "app.platform.instance",
    "app.platform.cli_paths",
    "app.platform.notify",
    "app.platform.digest",
    "app.api.platform_routes",
    # v6.1.0 in-app updates
    "app.updates",
    "app.updates.service",
    "app.api.update_routes",
    "app.harness.model_selection",
    "app.harness.hunt_control",
    "clr",
    "multipart",
    "python_multipart",
    "sse_starlette",
    "sse_starlette.sse",
    "pypdf",
    "docx",
    "feedparser",
    "jsonschema",
    "pystray._win32",
    # v6 MCP server (`YuvaSangrakshanYojana.exe --mcp`)
    "app.mcp_server",
    "app.mcp_backend",
    "app.mcp_runtime",
    "app.mcp_clients",
    "app.api.mcp_routes",
    "opentelemetry.context.contextvars_context",
]

for pkg in ("uvicorn", "fastapi", "starlette", "webview", "jobspy", "tls_client", "curl_cffi", "bs4", "lxml", "fpdf", "uharfbuzz", "fontTools"):
    try:
        d, b, h = collect_all(pkg)
        datas += d
        binaries += b
        hiddenimports += h
    except Exception:
        pass

hiddenimports += collect_submodules("uvicorn")

# v6 MCP: the official MCP SDK (skip mcp.cli, which needs the optional typer extra)
for pkg in ("mcp", "mcp_types", "httpx2", "httpcore2"):
    try:
        hiddenimports += collect_submodules(pkg, filter=lambda name: not name.startswith("mcp.cli"))
    except Exception:
        pass
for dist in ("mcp", "mcp-types", "opentelemetry-api"):
    try:
        datas += copy_metadata(dist)
    except Exception:
        pass

a = Analysis(
    [str(ROOT / "desktop" / "desktop_launcher.py")],
    pathex=[str(BACKEND)],
    binaries=binaries,
    datas=datas,
    hiddenimports=list(set(hiddenimports)),
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "matplotlib", "pytest"],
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
    icon=str(ICON_FILE),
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
