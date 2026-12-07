# macOS Beta: Tester Guide

Thanks for testing **Yuva Sangrakshan Yojana for macOS (Beta)**. The beta is **unsigned** (we have no
Apple Developer account yet), so macOS will warn you the first time. Everything else should behave
like the Windows app.

Two downloads, pick the one for your Mac ( → About This Mac → *Chip* / *Processor*):

| Your Mac | File |
| --- | --- |
| Apple silicon (M1, M2, M3, M4…) | `YuvaSangrakshanYojana-macOS-arm64-v<version>.dmg` |
| Intel | `YuvaSangrakshanYojana-macOS-x64-v<version>.dmg` |

Each DMG has a `.sha256` file next to it. To check the download: `shasum -a 256 ~/Downloads/YuvaSangrakshanYojana-macOS-*.dmg`
and compare with the text in the `.sha256` file.

Supported: macOS 11 Big Sur or newer. Tested target: macOS 14 / 15.

---

## 1. Install (first launch)

1. Open the DMG and drag **Yuva Sangrakshan Yojana** onto **Applications**. Eject the DMG.
   *Always run it from Applications, not from the DMG.* (Login item and daily hunt refuse to install from the DMG.)
2. Open the app from Applications (Launchpad or Finder). macOS says it *"cannot verify the developer"*,
   or *"Apple could not verify… is free of malware"*. Click **Done** (not *Move to Trash*).
3. Open **System Settings → Privacy & Security**, scroll down to **Security**. You'll see
   *"Yuva Sangrakshan Yojana was blocked…"*. Click **Open Anyway**, then enter your password / Touch ID,
   then **Open Anyway** again.
   - On current macOS, right-click → Open no longer skips this step.
   - Terminal alternative (does the same thing):
     ```bash
     xattr -dr com.apple.quarantine "/Applications/Yuva Sangrakshan Yojana.app"
     ```
4. From now on it opens with a normal double-click.

Where things live:

| What | Path |
| --- | --- |
| App data (database, settings) | `~/Library/Application Support/YuvaSangrakshanYojana/data/` |
| Logs | same folder: `desktop.log`, `morning_hunt.log`, `launchd-morning-hunt.log` |
| Saved API keys | macOS Keychain, item `in.ysy.desktop.byok-vault` (open *Keychain Access* to see it) |
| Login item | `~/Library/LaunchAgents/in.ysy.desktop.login.plist` |
| Daily hunt | `~/Library/LaunchAgents/in.ysy.desktop.morninghunt.plist` |

Tip: in Finder press **⇧⌘G** and paste a path to open it.

---

## 2. Test checklist

Please tick each item and note anything odd (screenshots welcome). If something fails, see
**4. Sending logs**.

### A. First run & onboarding
- [ ] App opens after the Open Anyway step; window shows the office (not blank/white).
- [ ] Sign up / skip login works; onboarding steps 1–3 complete.
- [ ] Copy says **macOS**/**menu bar**/**Login Items** (not "Windows", "tray", "Task Manager") on Onboarding, Settings and Automations.
- [ ] Settings → AI API Keys: save a key. Message says *encrypted with macOS Keychain*. Quit and reopen: key still shows as set.

### B. CLI detection (Antigravity `agy` / Claude Code `claude`)
The app is started from Finder, so it does **not** get your Terminal's PATH. We look in Homebrew
(`/opt/homebrew/bin`, `/usr/local/bin`), `~/.local/bin`, `~/.npm-global/bin`, `~/.bun/bin`,
`~/.claude/local`, nvm (`~/.nvm/versions/node/*/bin`) and your login shell's PATH.
- [ ] Settings → CLI status shows the CLIs you have installed, with a version.
      In Terminal, `which agy claude` shows where they are; tell us if the app didn't find one.
- [ ] *Ping* an agent: it answers.
- [ ] If a CLI isn't found, setting its full path in Settings works.

### C. Manual Morning Hunt
- [ ] Automations → **Run Morning Hunt Now**: progress moves through the steps and finishes; new jobs show in Jobs.
- [ ] A notification **"N new matches today"** appears with up to 5 jobs (see F).

### D. Stop Hunt
- [ ] Start a hunt, then press **Stop Hunt** while it's classifying. It stops within a few seconds,
      the run shows *stopped*, and jobs found so far are kept.
- [ ] In Activity Monitor, no leftover `agy` / `claude` / `node` processes from that hunt keep running.

### E. Close to menu bar / Dock / Quit
- [ ] Closing the window (red ●) hides it; a notification says it's still running in the menu bar.
- [ ] The **menu-bar icon** (YSY logo, top right) shows: Open Office, Run Morning Hunt Now, Stop Running Hunt
      (greyed out unless a hunt runs; updates within ~3 s), Quit Completely. Each works.
- [ ] Clicking the **Dock icon** while the window is hidden brings it back.
- [ ] **⌘Q** (or app menu → Quit) really quits (menu-bar icon disappears).
- [ ] Settings → turn off *Run in background when closed* → closing the window quits the app.
- [ ] Opening the app again while it's already running shows the existing window (no second copy, no second menu-bar icon).

### F. Notifications (morning digest)
- [ ] Automations → *Morning digest notification* → **Send test notification** shows a notification.
      The first time, macOS may ask to allow notifications for **Script Editor** (that's how an
      unsigned app shows notifications): allow it. If nothing appears: System Settings → Notifications →
      Script Editor → Allow Notifications.
- [ ] Turning the toggle off stops the digest after hunts; turning it on brings it back.

### G. Open at login
- [ ] Settings → **Open at login** is on by default after the first launch from Applications.
- [ ] Log out and in (or restart): the app starts quietly (menu-bar icon, no window).
- [ ] System Settings → General → **Login Items** → *Allow in the Background* lists it; turning it off there stops it at next login.
- [ ] Turning the toggle off in our Settings removes `~/Library/LaunchAgents/in.ysy.desktop.login.plist`.

### H. Scheduled daily hunt (works even when the app is closed)
- [ ] Automations → set a time 3–4 minutes from now → **Install / Update macOS LaunchAgent**. Status shows *Ready* and the next run time.
- [ ] Check it's loaded:
      ```bash
      launchctl list | grep in.ysy
      launchctl print gui/$(id -u)/in.ysy.desktop.morninghunt | head -30
      ```
- [ ] Quit the app completely (⌘Q). At the chosen time the hunt runs headlessly: afterwards
      `morning_hunt.log` has a new `[desktop-hunt]` line and you get the digest notification.
      (If the app is open at that time, the in-app scheduler runs it instead. Only one of them runs per day.)
- [ ] Changing the time in Automations moves the LaunchAgent (check the plist's `Hour`/`Minute`).
- [ ] **Remove** deletes it (`launchctl list | grep in.ysy` no longer shows `morninghunt`).

### I. Resume export
- [ ] Profile → tailored resume → export **DOCX**, **PDF**, **MD**: a Save dialog appears, files open correctly.

### J. General
- [ ] Light/dark theme, scrolling, text input, copy/paste (⌘C/⌘V) all work in the window.
- [ ] Note your Mac model, chip, macOS version and which DMG you used.

---

## 3. Known beta limitations
- Unsigned: the Open Anyway step is needed once per install/update.
- Notifications appear under *Script Editor* and clicking them opens Script Editor, not our app.
- While the window is hidden the Dock icon stays visible (by design, so you can always get back to it).
- Updates are manual: download the new DMG and replace the app in Applications (your data stays).

## 4. Sending logs
1. Quit the app (⌘Q).
2. In Terminal:
   ```bash
   cd ~/Library/Application\ Support/YuvaSangrakshanYojana/data
   zip ~/Desktop/ysy-mac-logs.zip desktop.log morning_hunt.log launchd-morning-hunt.log 2>/dev/null
   launchctl list | grep in.ysy > ~/Desktop/ysy-launchctl.txt
   sw_vers >> ~/Desktop/ysy-launchctl.txt; uname -m >> ~/Desktop/ysy-launchctl.txt
   ```
3. Send `ysy-mac-logs.zip` and `ysy-launchctl.txt` (from the Desktop) with a short description,
   or open a GitHub Issue (Bug report) and attach them. The logs don't contain your API keys
   (those are in the Keychain); look through them first if you want.

To start completely fresh: quit the app, delete `~/Library/Application Support/YuvaSangrakshanYojana`,
the two `in.ysy.desktop.*.plist` files in `~/Library/LaunchAgents`, and the `in.ysy.desktop.byok-vault`
Keychain item.
