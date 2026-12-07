# Yuva Sangrakshan Yojana — Standalone Windows Desktop Edition (`.exe`)

Completely isolated desktop build located at `D:\Yuva Sangrakshan Yojana\ysy-desktop\` so the web app at `D:\Yuva Sangrakshan Yojana\yuva-sangrakshan-yojana\` remains untouched.

## Outputs
- **Executable:** `dist\YuvaSangrakshanYojana\YuvaSangrakshanYojana.exe`
- **Portable Distribution Zip:** `dist\YuvaSangrakshanYojana-Windows-v1.0.zip`
- **Inno Setup Installer Script:** `installer\ysy-setup.iss`

## Features Added for End-User `.exe` Distribution
- **Native Desktop Window & System Tray:** Uses Microsoft Edge WebView2 (`pywebview`) + `pystray` system tray icon with single-instance lock.
- **No Node.js or Python Required for End Users:** Static Next.js export (`frontend/out/`) is bundled and served directly from embedded FastAPI.
- **No CLI Required (BYOK API Keys):** In addition to local `agy`/`claude` CLIs, users can paste their own **Gemini**, **OpenAI / OpenRouter / Ollama**, or **Anthropic** API key under **Settings -> AI API Keys**. Keys are encrypted per-Windows-user via Windows DPAPI in `%LOCALAPPDATA%\YuvaSangrakshanYojana\data\secrets.dpapi.json`.
- **Standalone 8:00 AM Task Scheduler:** When registering the scheduled hunt inside the `.exe`, Windows Task Scheduler runs `YuvaSangrakshanYojana.exe --run-morning-hunt` directly.
- **Safe User Data Location:** Database (`ysy.db`), logs, and WebView cache live in `%LOCALAPPDATA%\YuvaSangrakshanYojana\data\` so the app works even under `Program Files`.

## Rebuild Commands
```powershell
.\build-exe.ps1
```

To compile a single `YuvaSangrakshanYojana-Setup-v1.0.exe` wizard installer (once Inno Setup 6 is installed):
```powershell
& "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" .\installer\ysy-setup.iss
```
