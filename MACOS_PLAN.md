# macOS Port: Status (v6 Beta)

> **Status:** implemented as an **unsigned macOS Beta** for Apple silicon (`arm64`) and Intel (`x86_64`),
> built on GitHub Actions macOS runners. Windows behaviour is unchanged.
> Tester guide: [`docs/MAC_BETA_TESTING.md`](docs/MAC_BETA_TESTING.md).

## 1. Platform layer (`backend/app/platform/`)

Public names used by the rest of the app did not change: `windows_startup.*` and `windows_tasks.*`
dispatch to the macOS modules when `sys.platform == "darwin"`. Linux falls back to no-ops / plain files.

| Area | Windows (unchanged) | macOS | Module(s) |
| --- | --- | --- | --- |
| Data dir | `%LOCALAPPDATA%\YuvaSangrakshanYojana\data` | `~/Library/Application Support/YuvaSangrakshanYojana/data` | `paths.py` (used by `config.py`) |
| API key vault | DPAPI (`cipher: dpapi`) | Login Keychain via `/usr/bin/security` (secret sent over stdin with `security -i`, not argv), file holds only a marker (`cipher: keychain`); fallback base64 file with mode 600 (`cipher: plain`) | `harness/secrets_store.py`, `keychain.py` |
| Start at login | HKCU Run key + StartupApproved | `~/Library/LaunchAgents/in.ysy.desktop.login.plist` (`RunAtLoad`, `--background`), on by default once, shown in System Settings → General → Login Items | `windows_startup.py` → `macos_startup.py`, `launchd.py` |
| Daily scheduled hunt | Task Scheduler (COM) | `~/Library/LaunchAgents/in.ysy.desktop.morninghunt.plist` (`StartCalendarInterval`, `--run-morning-hunt`), loaded with `launchctl bootstrap gui/<uid>`; re-registered when the time changes; runs on wake if the Mac slept | `windows_tasks.py` → `macos_tasks.py`, `launchd.py` |
| Remove daily task | new: COM `DeleteTask` / hidden `schtasks /Delete` | `launchctl bootout` + delete plist | `unregister_daily_scheduled_task()`, `DELETE /api/automations/register-task` |
| Headless-hunt marker | named mutex | `fcntl.flock` on `data/headless_hunt.lock` | `headless_lock.py`, `locks.py` |
| Single instance + "show window" | named mutex + named event | flock on `data/desktop.lock` + `data/desktop.wakeup` mtime signal | `instance.py` |
| Stop Hunt process-tree kill | `taskkill /F /T` | CLI started with `start_new_session=True`, killed with `os.killpg` (TERM, then KILL) | `proc.py`, `harness/hunt_control.py` |
| CLI discovery | `shutil.which` + WinGet/agy paths | + `/opt/homebrew/bin`, `/usr/local/bin`, `~/.local/bin`, `~/.npm-global/bin`, `~/.bun/bin`, `~/.claude/local`, nvm/fnm/volta, Antigravity.app, login-shell `PATH` (`$SHELL -lc`, 3 s timeout, cached); the same dirs are added to `PATH` for CLI subprocesses so `#!/usr/bin/env node` works | `cli_paths.py`, `harness/base.py` |
| Notifications | tray balloon (app running) / WinRT toast via hidden PowerShell with our AUMID `in.ysy.desktop` (headless) | `osascript display notification` | `notify.py` |
| Refusing unsafe locations | n/a | login item / daily task refuse to install while the app runs from the DMG or an App Translocation path | `launchd.bundle_location_problem()` |

Morning digest: `platform/digest.py` → "N new matches today" + top 5 by `fit_score` (falls back to
`match_score`), hooked once in `pipeline/morning_hunt.run_morning_hunt` (so it covers in-app and headless
runs). Setting `digest_notifications_enabled` (default on), toggle + test button on the Automations page.

API (`api/platform_routes.py`): `GET /api/platform/info` (OS labels for UI copy), `GET/PATCH
/api/platform/notifications`, `POST /api/platform/notifications/test`, `DELETE /api/automations/register-task`.

## 2. Desktop shell (`desktop/`)

- `desktop_launcher.py`: pywebview uses Cocoa/WKWebView on macOS (`gui=None`). New flags: `--self-test`
  (boots the backend headlessly, checks `/api/health` and the frontend, exits 0/1; used by CI, also works
  on Windows) and `--version`.
- `macos_shell.py`: **menu-bar icon** with the same menu as the Windows tray (Open Office, Run Morning
  Hunt Now, Stop Running Hunt, Quit Completely). pywebview owns the main-thread `NSApplication` run loop,
  so the pystray icon is created on the main thread before `webview.start()` and attached with
  `Icon.run_detached()` (pystray's documented integration mode), never `Icon.run()`. Its menu is rebuilt
  on the main thread (`AppHelper.callAfter`) when the hunt state changes. pywebview's AppDelegate is
  subclassed to add `applicationShouldHandleReopen:hasVisibleWindows:` (Dock click reopens the hidden
  window) and to make ⌘Q a real quit. Close-to-menu-bar works like close-to-tray; if the status item ever
  fails, the Dock icon + app menu fallback still works.
- `ysy-macos.spec`: PyInstaller `.app` (`in.ysy.desktop`, `LSMinimumSystemVersion` 11.0,
  `NSHighResolutionCapable`, `LSUIElement` false, ATS local networking), icon `ysy-logo.icns`
  (regenerate with `python desktop/make_icns.py`). PyInstaller ad-hoc signs the bundle (needed on arm64).
- `build-macos.sh`: `.app` → self-test → DMG (`hdiutil` UDZO, app + `Applications` symlink + READ ME)
  → `.sha256`. Names: `YuvaSangrakshanYojana-macOS-{arm64|x64}-v{major.minor}.dmg` from `APP_VERSION`.
- `requirements-desktop.txt`: desktop + packaging deps with `darwin` markers for pyobjc; `pythonnet`
  stays Windows-only in `backend/requirements.txt`.

## 3. CI (`.github/workflows/release-macos.yml`)

`workflow_dispatch` + tags `v*`. Matrix `macos-15` (arm64) and `macos-15-intel` (x86_64; `macos-13` was
retired in Dec 2025 and `macos-15-intel` is GitHub's last Intel image, supported until about Aug 2027).
Steps: Node 22 `npm ci && npm run build` → Python 3.13 → `pip install -r desktop/requirements-desktop.txt`
→ platform unit tests → `desktop/build-macos.sh` → upload artifacts → on tags, attach DMGs + checksums to
the GitHub Release (`softprops/action-gh-release`).

## 4. Distribution notes

- Unsigned beta: users click **Open Anyway** in System Settings → Privacy & Security once (right-click → Open
  no longer bypasses Gatekeeper), or run `xattr -dr com.apple.quarantine "/Applications/Yuva Sangrakshan Yojana.app"`.
- Later (Phase B): Apple Developer ID ($99/yr) → `codesign --options runtime` + `notarytool` + `stapler`
  in the same workflow; then notifications could move from `osascript` to `UNUserNotificationCenter` so
  they are attributed to the app and clicking them opens it.
- Landing page: show the macOS DMGs (Apple silicon primary, Intel secondary) labelled **macOS (Beta)**.
