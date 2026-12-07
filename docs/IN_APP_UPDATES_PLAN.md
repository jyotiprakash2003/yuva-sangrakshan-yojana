# In-app updates: plan (target v6.1.0)

Agreed 2026-12-08. **Windows:** one-click update inside the app (download, verify, silent install, relaunch, old version replaced).
**macOS:** notify and link only (the DMGs are unsigned, so no self-replacing).
Nothing has been implemented yet.

---

## 0. Facts this plan relies on (checked in the code)
- `installer/ysy-setup.iss` uses a fixed `AppId` and per-user install (`{localappdata}\Programs\YuvaSangrakshanYojana`, `PrivilegesRequired=lowest`, so no UAC prompt). Running a newer Setup.exe **upgrades in place** and replaces the old files. `CloseApplications=yes` is set.
- User data lives elsewhere: `%LOCALAPPDATA%\YuvaSangrakshanYojana\data` (`backend/app/platform/paths.py`). An upgrade never touches it.
- The `[Run]` entry has `skipifsilent`, so **a silent install does not relaunch the app today**. This needs a change (step 3).
- The version comes from `backend/app/config.py` `APP_VERSION`. GitHub release assets are named `YuvaSangrakshanYojana-Setup-vX.Y.Z.exe` (full version since v6.0.1). The SHA-256 is in the release notes and in `landing/download-config.js`.
- There is a single-instance mutex (`desktop/desktop_launcher.py` `_acquire_single_instance_mutex`). There is a tray / background mode. The headless 8 AM hunt runs via Task Scheduler with `--headless-hunt` (`backend/app/platform/headless_lock.py`). `_hunt_is_running()` exists in the launcher.
- Settings are stored with `get_setting` / `set_setting` (`backend/app/db/database.py`, `app_settings` table). Notifications use `app.platform.notify.notify(title, body)`.
- The portable ZIP build runs from any folder and **cannot** be upgraded by the installer. Treat it like Mac (notify and link).

---

## 1. Release side: a machine-readable manifest
Do this first, because everything else reads it.
1. With every release, publish **`latest.json`** as a GitHub release asset **and** on the website at `https://yuva-sangrakshan-yojana.vercel.app/latest.json`. The app tries the website first and falls back to GitHub, which also avoids GitHub API rate limits:
   ```json
   {
     "version": "6.1.0",
     "released_at": "2026-12-10",
     "notes_url": "https://github.com/jyotiprakash2003/yuva-sangrakshan-yojana/releases/tag/v6.1.0",
     "highlights": ["Update YSY from inside the app", "..."],
     "min_supported_version": "6.0.0",
     "windows": {
       "setup_url": "https://github.com/jyotiprakash2003/yuva-sangrakshan-yojana/releases/download/v6.1.0/YuvaSangrakshanYojana-Setup-v6.1.0.exe",
       "setup_sha256": "<64 hex>",
       "setup_size": 61682219
     },
     "mac": {
       "arm64_url": "https://github.com/.../YuvaSangrakshanYojana-macOS-arm64-v6.1.0.dmg",
       "x64_url": "https://github.com/.../YuvaSangrakshanYojana-macOS-x64-v6.1.0.dmg",
       "download_page": "https://yuva-sangrakshan-yojana.vercel.app/#download"
     }
   }
   ```
2. Add `scripts/make_latest_json.py`. It reads `APP_VERSION`, hashes `dist/*Setup*.exe`, and writes `dist/latest.json` and `landing/latest.json`. Run it in the release flow after the build, before `gh release create`.
3. Add a no-cache header for `/latest.json` in `landing/vercel.json` (`Cache-Control: no-cache`).
4. **If Mac DMGs are missing** for a version (like v6.0.1), the `mac` block keeps pointing to the last version that has DMGs. The Mac check then compares against the `mac.version` field (add `"version"` inside `mac`), so Mac users are never told about a release they can't download.
5. Update the release memory/checklist: "regenerate latest.json and deploy the website" becomes a release step.

## 2. Backend: update service (`backend/app/updates/`)
New package `backend/app/updates/` with `service.py`:
1. `check_for_update(force: bool = False) -> dict`
   - Skip if the last check was under 12 h ago (`app_settings.update_last_checked_at`) unless `force`.
   - GET `latest.json` (website, then the GitHub asset `releases/latest/download/latest.json`) with `httpx`, a 6 s timeout and a plain `User-Agent: YSY-Desktop/<version>`. Send no user data.
   - Compare versions with a small tuple parser (`"6.0.1" -> (6,0,1)`); don't add a dependency.
   - Return `{current, latest, available, mandatory (current < min_supported_version), platform, install_mode, highlights, notes_url, download_url, size}`.
   - `install_mode`: `"in_app"` only when `sys.platform == "win32"`, the app is frozen, and the exe lives under `%LOCALAPPDATA%\Programs\YuvaSangrakshanYojana` (an installer install). Otherwise it is `"link"` (macOS, portable ZIP, dev mode).
   - Cache the result in `app_settings.update_latest_json`. Never raise: network errors give `available: false` plus `error`.
   - Respect `app_settings.update_check_enabled` (default `"true"`) and `update_skipped_version`.
2. `download_update() -> job` (Windows, in-app only)
   - Stream `setup_url` to `<data_dir>/updates/YuvaSangrakshanYojana-Setup-vX.Y.Z.exe.part`, reporting progress (bytes, total) through the existing events/SSE bus, or a polled status dict.
   - Then verify **SHA-256 == `setup_sha256`** and the size. On a mismatch, delete the file and report an error. On success, rename it to `.exe`.
   - Only allow URLs starting with `https://github.com/jyotiprakash2003/yuva-sangrakshan-yojana/releases/download/` (the redirect to objects.githubusercontent.com is fine).
   - Can be resumed or restarted; a second click while downloading returns the same job.
3. `install_update() -> {ok}` (Windows)
   - Refuse while a hunt is running (`SELECT 1 FROM hunt_runs WHERE status='running'`) or the headless hunt lock is held. Return `{ok:false, reason:"hunt_running"}`.
   - Start the downloaded installer **detached**:
     `Setup.exe /VERYSILENT /SUPPRESSMSGBOXES /NORESTART /CLOSEAPPLICATIONS /RESTARTAFTERUPDATE=1 /LOG="<data_dir>\updates\install.log"`
     using `subprocess.Popen(..., creationflags=DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP, close_fds=True)`.
   - Then ask the launcher to quit completely (step 4) so files aren't locked. Write `app_settings.update_pending_version = X.Y.Z` first.
4. `cleanup_after_update()`: call on startup. If `APP_VERSION == update_pending_version`, the update succeeded: delete `<data_dir>/updates/*.exe`, clear the pending flag, and set `update_just_installed = X.Y.Z` (for the "What's new" screen). If the version is still old and the pending flag is older than 10 min, the install failed: keep the installer, show an error with a link to `install.log`, and offer a manual download.
5. Background check: in the existing scheduler/lifespan startup, run `check_for_update()` 60 s after launch and then every 12 h. When a new version is first seen, call `notify("YSY update available", "Version X.Y.Z is ready. Open YSY to update.")` once per version (`update_notified_version`).

## 3. Installer changes (`installer/ysy-setup.iss`)
1. Relaunch after a silent update. Keep the normal entry and add one for silent runs:
   ```
   [Run]
   Filename: "{app}\{#MyAppExeName}"; Description: "..."; Flags: nowait postinstall skipifsilent
   Filename: "{app}\{#MyAppExeName}"; Flags: nowait; Check: ShouldRestartAfterUpdate
   ```
   with a `[Code]` function `ShouldRestartAfterUpdate()` that returns `WizardSilent and (ExpandConstant('{param:RESTARTAFTERUPDATE|0}') = '1')`.
2. Use `AppMutex` with the launcher's mutex name so Setup waits or asks if the app is still open (find the name in `app/platform/instance.py`). Keep `CloseApplications=yes`.
3. Make sure the upgrade doesn't re-run "create desktop icon" against the user's earlier choice (Inno remembers tasks by `AppId`; verify).
4. Optional: add `[InstallDelete]` for files removed between versions (Inno already overwrites; stale `_internal` files are harmless but grow the folder). Consider `Type: filesandordirs; Name: "{app}\_internal"` before `[Files]` so each upgrade is clean. This is safe because user data is not in `{app}`.

## 4. Launcher changes (`desktop/desktop_launcher.py`)
1. Add an internal route or IPC so the backend can ask the launcher to quit completely (reuse `_quit_completely()` / `state["force_quit"]`). The simplest is an endpoint `POST /api/app/quit-for-update` that sets a flag the launcher polls, or call the same function the tray "Quit" uses.
2. On startup, call `cleanup_after_update()` before the window opens.
3. Make the headless `--headless-hunt` run skip if `update_pending_version` was set in the last 10 min (so it doesn't fight the installer).

## 5. API (`backend/app/api/routes.py`, auth required)
- `GET  /api/update/status` returns the check result plus download progress and state (`idle|checking|available|downloading|ready|installing|error`).
- `POST /api/update/check` forces a check.
- `POST /api/update/download` (Windows, in-app only).
- `POST /api/update/install` (Windows, in-app only; 409 if a hunt is running).
- `POST /api/update/skip` with `{version}` (not allowed when `mandatory`).
- Add `update_check_enabled` to the existing settings read/write.
- MCP: no write tools. Optionally add `version` and `update_available` to the read-only status.

## 6. Frontend (`frontend/src`)
1. `lib/api.ts` and `lib/types.ts`: add the `UpdateStatus` type and the calls above.
2. `components/layout/UpdateBanner.tsx`, shown in `AppShell.tsx` above `<main>`:
   - Text: "YSY vX.Y.Z is available · What's new" (expands the highlights) · **[Update now]** · [Later] · [Skip this version].
   - Windows in-app: Update now → progress bar → "Ready to install. YSY will close and reopen in about a minute." → **[Restart & update]**. If a hunt is running: "Finishing today's hunt first…" and retry when it ends.
   - Mac / portable ZIP: **[Download]** opens `download_url` (Mac: the arm64 or x64 DMG via `navigator.userAgent` / backend `platform.machine()`) or the website download section in the browser. Add one line: "Install it over the old app; your data is kept." For Mac, also mention dragging it into Applications and replacing the old one.
   - Mandatory (`current < min_supported_version`): no Later/Skip, with the banner in the warning colour.
   - Poll `/api/update/status` every 1 s while downloading, otherwise use the 12 h cache.
3. Settings page: an "Updates" card with the current version, "Check now", the automatic-check toggle, and the last-checked time.
4. "What's new" modal once after an update (when `update_just_installed` is set; clear it on close). Reuse the release highlights.
5. Match the existing style (colours `#E6A82E`, `#FDF6E3`, `#E3DFD6`, rounded 8–10 px).

## 7. macOS specifics (notify and link only)
- Same check, banner and notification, with `install_mode: "link"`. Never download or replace the app bundle.
- Choose arm64 or x64 from `platform.machine()` in the backend and return the matching URL.
- Revisit an in-app update only after the DMGs are signed and notarised (then consider Sparkle).

## 8. Tests
- `backend/tests/test_updates.py`:
  - version comparison; manifest parsing; 12 h throttle; skip-version; mandatory flag
  - `install_mode` rules for win32 installer path, portable path, darwin and dev
  - URL allow-list; a SHA mismatch deletes the file; size mismatch
  - `install_update` refuses while a hunt is running
  - `cleanup_after_update` success and failure paths
  - the network is always mocked (`httpx.MockTransport`)
- Frontend: `npm run typecheck`, then check the banner by hand with a fake `latest.json` (env override `YSY_UPDATE_MANIFEST_URL` pointing at a local file or server, **only** honoured when not frozen or under `--self-test`).
- End to end on Windows: install v6.1.0, then publish a test `v6.1.1-test` manifest pointing at a locally built Setup:
  update → app closes → installer runs silently → app relaunches at the new version → data intact → old installer deleted.
  Use a throwaway `YSY_DATA_DIR`, and **never** test against the user's installed app or mutex. Use a separate VM or user account if possible.

## 9. Order of work (suggested commits)
1. Manifest script + `latest.json` + vercel header (release side).
2. Backend `updates` service + API + tests.
3. Installer `[Run]` / `AppMutex` / `[InstallDelete]` changes.
4. Launcher quit-for-update + startup cleanup.
5. Frontend banner, settings card, What's new modal.
6. Release v6.1.0 using the normal flow (see the release memory), then publish `latest.json`.
   Note: **v6.0.x users have no updater**, so they need one manual update to 6.1.0 (announce it on the website and in the 6.1.0 release notes). After that, updates happen in the app.

## 10. Open points to decide tomorrow
- Version number: 6.1.0 (feature) is suggested.
- Check frequency (12 h suggested) and whether to show the Windows tray balloon.
- Whether to also clean up the old `_internal` folder on upgrade (`[InstallDelete]`, step 3.4).
- Code signing for Windows (removes SmartScreen prompts). Not required for this plan, because the SHA-256 check covers integrity.
