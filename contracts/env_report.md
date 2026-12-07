# Environment Verification Report — Yuva Sangrakshan Yojana

Verified on: 2026-12-06 (Windows)

| Tool / Asset | Version / Status | Exact Path / Notes |
| --- | --- | --- |
| Python | `3.13.15` | Base: `C:\Users\jyoti\AppData\Local\Programs\Python\Python313\python.exe`. Bare `python` resolves to a blocked Windows Store stub (`C:\WINDOWS\system32\python`). **Always use `backend\.venv\Scripts\python.exe`**. |
| Python Venv | Created | `D:\Yuva Sangrakshan Yojana\yuva-sangrakshan-yojana\backend\.venv` |
| Node.js | `v26.13.1` | `C:\Program Files\nodejs\node.exe` |
| npm | `11.20.0` | PowerShell execution policy blocks `npm.ps1`. **Always invoke `npm.cmd` and `npx.cmd`**. |
| Git | `2.56.0.windows.4` | `C:\Program Files\Git\cmd\git.exe` |
| Antigravity CLI (`agy`) | `1.5.25` | `C:\Users\jyoti\AppData\Local\agy\bin\agy.exe` — authenticated; `agy models` returns tab-separated `<slug>\t<display_name>` including `gemini-4-neon-medium`, `gemini-4-carbon-high`, `gemini-4-carbon-low`, `claude-sonnet-5-5-medium`, `claude-opus-5-5-medium`. |
| Claude Code (`claude`) | `2.1.332` | `C:\Users\jyoti\AppData\Local\Microsoft\WinGet\Links\claude.exe` — authenticated (`max_5x` subscription). |
| Herdr Core (`hc`) | Installed | `C:\Users\jyoti\AppData\Local\Programs\herdr-core\hc.exe` (installed CLI is `hc`, not `herdr`). Main orchestrator terminal: `t15`. |
| `ysy-icons.zip` | Extracted & Verified | Extracted to `frontend/public/avatars/`: `ysy-logo.png` (866,316 B), `vidhayak-ji.png` (965,385 B), `collector-sahab.png` (849,284 B), `pa-sir.png` (825,552 B). Copied `ysy-logo.png` -> `frontend/src/app/icon.png`. |
