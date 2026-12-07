# macOS Port & Distribution Plan (v4.0 Target)

> **Goal:** Bring the exact same local-first desktop office (Jobs + Internships, No. of Applicants, BYOK + Antigravity/Claude CLI, Warm Parchment Light & Dark Mode) to **macOS (Apple Silicon `arm64` & Intel `x86_64`)** packaged as a native drag-and-drop `.dmg` — without rewriting the core app.

---

## 1. What Already Works on macOS (Zero Changes Needed)
- **Next.js Static Export (`frontend/out/`):** 100% platform-agnostic HTML/JS/CSS rendered inside native macOS `WKWebView` via `pywebview`.
- **FastAPI Backend + SQLite WAL + 3 Scraping Layers (`jobspy`, `ats_scraper`, `feed_scraper`):** Cross-platform Python.
- **`DirectAPIAdapter` (`gemini_api`, `openai_api`, `anthropic_api`):** Cross-platform `httpx`.
- **`AntigravityAdapter` (`agy`) & `ClaudeCodeAdapter` (`claude`):** Both CLIs already have native macOS binaries (`brew` / official `curl | sh` installers) and `hidden_subprocess_kwargs()` cleanly returns `{}` on non-Windows OSes.

---

## 2. The 4 Small Platform Changes Required for macOS

| Area | Current (Windows) | macOS Implementation (`sys.platform == "darwin"`) |
| :--- | :--- | :--- |
| **1. Data Directory** (`backend/app/config.py`) | `%LOCALAPPDATA%\YuvaSangrakshanYojana\data\` | `~/Library/Application Support/YuvaSangrakshanYojana/data/` |
| **2. Encrypted API Key Vault** (`backend/app/harness/secrets_store.py`) | Windows DPAPI via `ctypes` (`CryptProtectData`) | **macOS Keychain** via `/usr/bin/security` CLI (`add-generic-password` / `find-generic-password`) or `keyring` package, falling back to `chmod 600` user-only file |
| **3. Daily 8:00 AM Scheduler** (`backend/app/api/routes.py`) | Windows Task Scheduler (`Register-ScheduledTask` / `schtasks.exe`) | **macOS LaunchAgent**: write `~/Library/LaunchAgents/com.ysy.morninghunt.plist` (`StartCalendarInterval` Hour=`8`, Minute=`0`, ProgramArguments=`[app_exe, "--run-morning-hunt"]`) + `launchctl load -w` |
| **4. Single-Instance Lock & Windowing** (`desktop/desktop_launcher.py`, `desktop/ysy.spec`) | Win32 `CreateMutexW` + `pystray` | POSIX `fcntl.flock` lock file in `DATA_DIR / "app.lock"`, macOS `.icns` icon, `pyobjc-framework-WebKit`, and PyInstaller `--windowed` `.app` bundle (`YuvaSangrakshanYojana.app`) |

*(Also update `requirements.txt` / conditional deps so `pywin32` / `pystray._win32` only apply on Windows and `pyobjc-core` / `pyobjc-framework-WebKit` install on `sys_platform == 'darwin'`.)*

---

## 3. How to Build & Ship `.dmg` Without Owning a Mac (CI Pipeline)

Add `.github/workflows/release-desktop.yml` using **GitHub-hosted runners** (free for public repos!):

1. **`macos-14` runner (Apple Silicon `arm64` — M1/M2/M3/M4 Macs)** -> produces `YuvaSangrakshanYojana-macOS-arm64-v4.0.dmg`
2. **`macos-13` (or universal Python build) runner (`x86_64` Intel Macs)** -> produces `YuvaSangrakshanYojana-macOS-x64-v4.0.dmg`
3. **`windows-latest` runner** -> builds `YuvaSangrakshanYojana-Setup-v4.0.exe`

Each macOS workflow job:
- Builds `frontend/out/` (`npm ci && npm run build`)
- Installs backend + desktop Python deps + `pyinstaller`
- Runs `pyinstaller --noconfirm --windowed ...` -> `dist/YuvaSangrakshanYojana.app`
- Packages `.app` + `/Applications` symlink into a clean `.dmg` via `hdiutil create -volname "Yuva Sangrakshan Yojana" -srcfolder dmg_stage -ov -format UDZO ...`
- Uploads the `.dmg` + SHA-256 checksum straight to the **GitHub Release** (`v4.0.0`).

---

## 4. Unsigned Beta Gatekeeper Note vs. Apple Notarization
- **Phase A (Free Unsigned Beta — Immediate Launch):**
  - Just like Windows SmartScreen for unsigned `.exe` builds, macOS Gatekeeper warns on unsigned `.dmg`/`.app` downloads (*"cannot be opened because the developer cannot be verified"*).
  - Add clear instructions in the Download Guide modal / FAQ:
    1. Drag **Yuva Sangrakshan Yojana.app** to **Applications**.
    2. First launch only: **Right-click → Open → Open** *(or run `xattr -cr "/Applications/Yuva Sangrakshan Yojana.app"` in Terminal)*.
- **Phase B (Full Trust Later):**
  - Join the **Apple Developer Program ($99/year)**, add Developer ID Application certificate secrets to GitHub Actions, run `codesign --deep --options runtime` + `xcrun notarytool submit --wait` + `xcrun stapler staple`, and macOS opens cleanly on double-click with zero Gatekeeper prompts.

---

## 5. Landing Page Integration (`landing/`)
- Add OS auto-detection via `navigator.userAgentData?.platform` / `navigator.platform`:
  - Visitors on **macOS** automatically see **"Download for macOS (Apple Silicon .dmg)"** as the primary CTA + Intel `.dmg` as secondary, while keeping the Windows `Setup.exe` link accessible via *"All platforms"*.
- Add a **macOS (`agy` / `claude` CLI)** tab to the CLI install guide on the landing page (`curl -fsSL https://claude.ai/install.sh | bash` / `agy` macOS installer).
