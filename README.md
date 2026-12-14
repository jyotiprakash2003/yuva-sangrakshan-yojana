<div align="center">

<img src="landing/assets/avatars/ysy-logo.png" alt="Yuva Sangrakshan Yojana logo" width="112" height="112">

# Yuva Sangrakshan Yojana

**Wake up to jobs that actually fit you.**<br>
A free, open-source desktop job finder for Indian freshers: every morning it searches job boards and company career pages, ranks each job and internship against your resume, flags scams, and tailors your resume for the ones you pick.

[![Latest release](https://img.shields.io/github/v/release/jyotiprakash2003/yuva-sangrakshan-yojana?label=release&color=E6A82E)](https://github.com/jyotiprakash2003/yuva-sangrakshan-yojana/releases/latest)
[![Downloads](https://img.shields.io/github/downloads/jyotiprakash2003/yuva-sangrakshan-yojana/total?color=1E7A44)](https://github.com/jyotiprakash2003/yuva-sangrakshan-yojana/releases)
[![License: MIT](https://img.shields.io/github/license/jyotiprakash2003/yuva-sangrakshan-yojana?color=6B655D)](LICENSE)
[![Platform](https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20beta-1C1917)](#install)
[![Stars](https://img.shields.io/github/stars/jyotiprakash2003/yuva-sangrakshan-yojana?style=flat&color=E6A82E)](https://github.com/jyotiprakash2003/yuva-sangrakshan-yojana/stargazers)

### [Download for Windows](https://yuva-sangrakshan-yojana.vercel.app) &nbsp;·&nbsp; [macOS Beta (DMG)](https://github.com/jyotiprakash2003/yuva-sangrakshan-yojana/releases/latest) &nbsp;·&nbsp; [Website](https://yuva-sangrakshan-yojana.vercel.app) &nbsp;·&nbsp; [Report a bug](https://github.com/jyotiprakash2003/yuva-sangrakshan-yojana/issues/new/choose)

</div>

<br>

<p align="center">
  <img src="docs/images/jobs.png" alt="The Jobs Ledger: ranked jobs and internships in Bhubaneswar, Bengaluru, Pune and remote, with match and Fit scores, applicant counts, a scam-risk warning and the Paste a job button" width="900">
</p>

## Why

Applying as a fresher in India means refreshing ten job boards every day, guessing why your resume never gets a reply, and dodging "pay ₹1,999 to confirm your joining" scams. YSY does the job hunting for you: it finds the openings, shows which ones fit, and helps you apply with a resume tailored to each job, without ever inventing experience you don't have.

## What it does

- **Finds jobs every morning.** A scheduled Morning Hunt searches LinkedIn, Indeed, Naukri and more, company career pages (Greenhouse, Lever, Ashby) and remote feeds, then removes duplicates and stale reposts.
- **Ranks them for you.** Every job and internship gets a match score and a **Job Fit** score out of 100 against your resume; jobs needing far more experience are skipped before they cost any AI quota.
- **Keeps you safe.** **Scam shield** flags fee-demanding, Telegram-only and too-good-to-be-true postings.
- **Helps you apply.** Tailored resumes (DOCX/PDF), cover letters, cold emails and LinkedIn DMs, drafted by three AI helpers: Collector Sahab, Vidhayak Ji and PA Sir.
- **Checks your resume.** **ATS Readiness** shows what a hiring system reads from your resume and what to fix.
- **Runs quietly.** Pick your hunt time, keep it running in the background, and get a morning digest of the best new matches.
- **Follows up after you apply.** File Movement tracks replies, tests, interviews and offers, checks in after 7, 14 and 30 days, and drafts polite follow-ups.

## What's new in v7

<p align="center">
  <img src="docs/images/v7-gazette.png" alt="The Morning Gazette on Home: Collector Sahab brings 7 files from 7 sources, a top story with a PRIORITY stamp, files pending and Lokpal's notice" width="760">
</p>

| Feature | What it does |
|---|---|
| **Morning Gazette** | Home opens as a one-page paper: what Collector Sahab found, today's top story, files waiting for replies, and Lokpal's notice. Headlines are filled from real counts, never written by AI. |
| **File Movement** | Every application is a file moving across desks: Applied → Replied → Test / Interview → Offer. YSY asks "did they reply?" after 7, 14 and 30 days, shows your reply rate and which channel gets replies, and PA Sir drafts follow-ups and interview prep from the resume you actually sent. |
| **Triage mode** | Clear today's new jobs one at a time with the keyboard (A prepare, S save, D dismiss, Z undo). Every decision lands as a rubber stamp. |
| **Lokpal** | A fourth officer who checks every job for scams and **ghost jobs** (reposted again and again, stale, "fresher" roles that ask for years of experience). Rule-based: no AI, no tokens. |
| **Share cards** | Save your ATS score, a Job Fit jump, a scam warning or an offer as an image to post. Only scores and counts, never resume text, email or phone numbers. |
| **Free web scam check** | Anyone can paste a job message at [yuva-sangrakshan-yojana.vercel.app/check](https://yuva-sangrakshan-yojana.vercel.app/check), no install needed. Same rules as the app, now with Hinglish and Hindi fee demands. Nothing pasted is stored. |

<table>
  <tr>
    <td width="50%"><img src="docs/images/v7-triage.png" alt="Triage mode: a job file with a FILED stamp"></td>
    <td width="50%"><img src="docs/images/v7-file-panel.png" alt="File Movement panel in the job drawer: channel, resume sent, what happened, timeline and follow-up"></td>
  </tr>
  <tr>
    <td align="center"><sub><b>Triage mode</b>: one file at a time, every decision stamped</sub></td>
    <td align="center"><sub><b>File Movement</b> inside each job: what happened after you applied</sub></td>
  </tr>
</table>

<p align="center"><img src="docs/images/v7-file-movement.png" alt="File Movement board with reply stats, a check-in and four desks" width="900"></p>

## v6 highlights

| Feature | What it does |
|---|---|
| **ATS Readiness** | Your resume scored out of 100 across Parseability, Structure, Content and Completeness. Every point is a check you can read and fix. **ATS View** shows the plain text a hiring system extracts from your file. |
| **Job Fit** | Every job gets a fit score out of 100 (must-have and nice-to-have skills with synonyms, experience, title, education). Tailor your resume for a job and see the before and after, e.g. **58 → 84**. |
| **Your job hunt, inside Claude** | YSY is now an MCP server. Ask Claude Code, Claude Desktop, Antigravity or Cursor about your jobs, applications and scores. Read-only by default. |
| **Paste any job** | Add a job from a link or pasted text (a WhatsApp forward, an email) and get its fit score straight away. |
| **Scam shield** | Flags fees and deposits, Telegram/WhatsApp-only contact, free-mail "recruiters" and too-good-to-be-true pay, with the reasons. Hide high-risk jobs in one click. |
| **Morning digest** | A desktop notification with the top five new matches after each daily hunt. |
| **India relevance pack** | Location presets (Bhubaneswar, All Odisha, Remote India, tech hubs), skips jobs needing far more experience *before* spending AI quota, and Indian employers in the default watchlist. |
| **macOS Beta** | Apple silicon and Intel builds. |

The scores are **deterministic**: the same resume and the same job always give the same number. The quick Job Fit score needs no AI at all; *Deep check* uses AI only to read a job's requirements, and the number is still calculated, not guessed. Tips are phrased "if you have this experience, add it", and keyword stuffing lowers your score.

<details>
<summary><b>v6 also fixes</b></summary>

- Local Ollama and LM Studio servers (`http://localhost:11434/v1`) can now be set as the AI provider.
- Smaller Odisha towns (Berhampur, Balasore, Jharsuguda, …) are no longer searched as if they were in the USA.
- LinkedIn jobs now include their descriptions.
- Resume PDF export keeps Hindi and Odia text.
- The same role in two different cities is no longer merged into one job.

</details>

## Screenshots

<table>
  <tr>
    <td width="50%"><img src="docs/images/job-fit.png" alt="Job drawer with the Job Fit panel: 87 out of 100, a breakdown by must-have skills, nice-to-have skills, title, experience, education and parseability, matched keywords, and missing keywords with a tip"></td>
    <td width="50%"><img src="docs/images/ats-readiness.png" alt="Profile page with the ATS Readiness card: score ring, four category bars and the expanded Structure checks with a fix tip"></td>
  </tr>
  <tr>
    <td align="center"><sub><b>Job Fit</b>: every point explained, plus Deep check and Tailor for this job</sub></td>
    <td align="center"><sub><b>ATS Readiness</b>: checks you can fix, and the ATS View of your resume</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/images/mcp-settings.png" alt="Settings card 'Use YSY inside Claude (MCP)' with the Allow changes switch, one-click Claude Code and Antigravity connect buttons, and the config for Claude Desktop and Cursor"></td>
    <td width="50%"><img src="docs/images/home-dark.png" alt="Home dashboard in the Warm Charcoal dark theme with the completed Morning Hunt pipeline"></td>
  </tr>
  <tr>
    <td align="center"><sub><b>Use YSY inside Claude</b>: one-click connect, read-only by default</sub></td>
    <td align="center"><sub><b>Home</b> after the Morning Hunt, in the Warm Charcoal dark theme</sub></td>
  </tr>
</table>

<sub>Screenshots use made-up demo data. The MCP card was captured from a source build; the installed app shows its own <code>.exe</code> path there.</sub>

## How it works

### Four officers, one office

| Agent | Role | What it does for you |
|---|---|---|
| <img src="landing/assets/avatars/collector-sahab.png" width="40" alt=""><br>**Collector Sahab** | Job gatherer | Expands your roles into smart search queries and pulls jobs from three layers: job boards (LinkedIn, Indeed, Naukri, Glassdoor, Google Jobs via JobSpy), company career pages (Greenhouse, Lever, Ashby) and remote feeds (Remotive, Arbeitnow, RSS). Deduplicates everything. |
| <img src="landing/assets/avatars/vidhayak-ji.png" width="40" alt=""><br>**Vidhayak Ji** | Ranker | Scores each role 0–100 against your real resume, sorts them into Priority / Review / Skip, and sends borderline ones to your **Ask Me** inbox instead of guessing. |
| <img src="landing/assets/avatars/pa-sir.png" width="40" alt=""><br>**PA Sir** | Personal assistant | Chats with you, drafts cover letters, cold emails and LinkedIn DMs, tailors your resume to a job (DOCX / PDF / Markdown), and answers "what's my ATS score?". Uses only facts from your resume. |
| <img src="landing/assets/avatars/lokpal.png" width="40" alt=""><br>**Lokpal** | Inspector | Checks every job for scams and ghost jobs and explains why. Rule-based, so it costs no AI tokens and gives the same answer every time. |

### Morning Hunt

Every day at **the time you choose**, YSY runs the hunt in the background: gather, deduplicate, filter out jobs that clearly don't fit, score, and draft. You get a notification with the best new matches.

- **Runs in the background:** closing the window hides it to the system tray; quit from the tray icon.
- **Starts on login:** on by default; turn it off in Settings (or Task Manager → Startup apps on Windows).
- **Custom hunt time:** set during onboarding or in Settings. An optional OS-scheduled task uses the same time, and a hunt never runs twice in a day.
- **Stop a hunt:** from the sidebar, the Home or Automations page, or the tray menu. Jobs found so far are kept.
- Also tracks **internships** and LinkedIn **applicant counts**, with a "low competition (< 50)" filter.

### Architecture

```mermaid
flowchart LR
    subgraph PC["Your computer"]
        UI["Desktop window<br/>(Next.js UI in a native WebView)"]
        API["FastAPI backend<br/>127.0.0.1"]
        DB[("SQLite<br/>jobs, resume, scores, drafts")]
        Vault["Encrypted keys<br/>DPAPI / Keychain"]
        Agents["Collector Sahab · Vidhayak Ji · PA Sir"]
        ATS["ATS Readiness + Job Fit<br/>(deterministic scorer)"]
        MCP["MCP server<br/>(--mcp, stdio)"]
        Tray["Tray + daily scheduler"]
    end
    Boards["Job boards, company<br/>career pages, feeds"]
    LLM["Your AI provider<br/>Claude Code · Antigravity · API key<br/>or local Ollama / LM Studio"]
    Claude["Claude Code / Claude Desktop<br/>Antigravity / Cursor"]

    UI <--> API
    Tray --> API
    API --> DB
    API --> Vault
    API --> Agents
    API --> ATS
    Agents -->|search| Boards
    Agents -->|resume + job text| LLM
    Claude <-->|stdio| MCP
    MCP <-->|localhost HTTP| API
```

## Choose your AI

YSY uses **your own** AI account. Pick one in onboarding and switch any time in Settings; **Switch All** moves all three agents in one click.

| Provider | Cost | Setup | Good for |
|---|---|---|---|
| **Claude Code** (`claude` CLI) | Uses your Claude plan | Install the CLI, sign in once | Strong drafts and resume tailoring. YSY picks the best model your plan allows. |
| **Antigravity** (`agy` CLI) | Uses your Google plan | Install the CLI, sign in once | Sign in with Google; YSY reads `agy models` and assigns a model per agent. |
| **API key** (Gemini, OpenAI, OpenRouter, Anthropic) | Free tier or pay per use | Paste the key in onboarding | Fastest start, no CLI needed. Gemini has a free tier. |
| **Local** (Ollama, LM Studio) | Free | Set the OpenAI-compatible base URL, e.g. `http://localhost:11434/v1` | Maximum privacy: nothing leaves your machine. Slower and less accurate on small models. |

CLI calls run hidden, with no terminal pop-ups. If a quota runs out, YSY tells you when it resets.

## Privacy

- **Your data stays on your computer.** Resume, Jobs Ledger, scores and drafts live in a local SQLite database: `%LOCALAPPDATA%\YuvaSangrakshanYojana\data\` on Windows, `~/Library/Application Support/YuvaSangrakshanYojana` on macOS.
- **No YSY account, server or telemetry.** Anonymous feedback is sent only if you choose to send it.
- **Your AI provider does see your resume and job text.** That's how scoring and drafting work: the text goes directly from your computer to the provider you picked, under their terms. Use a local Ollama / LM Studio model if you want it to stay on your machine.
- **Keys are encrypted** with Windows DPAPI or the macOS Keychain, never stored as plain text.

## Install

### Windows 10 / 11 (64-bit)

1. Download **`YuvaSangrakshanYojana-Setup-v7.0.1.exe`** from the [website](https://yuva-sangrakshan-yojana.vercel.app) or [GitHub Releases](https://github.com/jyotiprakash2003/yuva-sangrakshan-yojana/releases/latest). A portable ZIP is also available.
2. Run it. It installs for your user only, with no admin password. If SmartScreen says *"Windows protected your PC"*, click **More info → Run anyway** (the installer isn't code-signed yet; compare the SHA-256 on the release page with `Get-FileHash`).
3. Follow the 3-step setup: your resume, your roles and cities, and an AI provider. Your ATS Readiness score appears right away.

### macOS 11+ (Beta)

1. Download the DMG for your Mac from [GitHub Releases](https://github.com/jyotiprakash2003/yuva-sangrakshan-yojana/releases/latest):
   - **Apple silicon** (M1 and newer): `YuvaSangrakshanYojana-macOS-arm64-v7.0.1.dmg`
   - **Intel**: `YuvaSangrakshanYojana-macOS-x64-v7.0.1.dmg`<br>
   Not sure? Apple menu → **About This Mac**.
2. Open the DMG and drag **Yuva Sangrakshan Yojana** into **Applications**.
3. Open it once. macOS says it can't verify the developer: click **Done**.
4. Go to **System Settings → Privacy & Security**, scroll down, and click **Open Anyway** next to the message about the app. Confirm with your password. You only do this once per version.

Prefer Terminal? `xattr -dr com.apple.quarantine "/Applications/Yuva Sangrakshan Yojana.app"`

The Mac build is an **unsigned beta**. Please report what works and what doesn't: see the [macOS beta testing guide](docs/MAC_BETA_TESTING.md).

## Use YSY inside Claude (MCP)

YSY ships an MCP server, so Claude can work with your job hunt directly.

**The easy way:** open **Settings → Use YSY inside Claude (MCP)** and click **Connect** for Claude Code or Antigravity. The same card shows a ready-to-copy config for Claude Desktop and Cursor, and lets you **Disconnect**.

**Manually, with Claude Code** (PowerShell):

```powershell
claude mcp add --scope user ysy -- "$env:LOCALAPPDATA\Programs\YuvaSangrakshanYojana\YuvaSangrakshanYojana.exe" --mcp
```

Then ask things like:

> *"Which of today's jobs fit me best? Skip anything the scam shield flagged."*<br>
> *"What's missing from my resume for the Konark Analytics data analyst role?"*<br>
> *"Prep me for my interview at Konark Analytics."*

<details>
<summary><b>Claude Desktop / Cursor config, tools and safety</b></summary>

Add this to your client's MCP config (adjust the path to your user folder):

```json
{
  "mcpServers": {
    "ysy": {
      "command": "C:\\Users\\YOU\\AppData\\Local\\Programs\\YuvaSangrakshanYojana\\YuvaSangrakshanYojana.exe",
      "args": ["--mcp"]
    }
  }
}
```

On macOS the command is the binary inside the app bundle; the Settings card shows the exact path for your install.

**Read tools:** `search_jobs`, `get_job`, `list_applications`, `get_profile`, `get_hunt_status`, `get_ats_readiness`, `get_job_fit`<br>
**Action tools** (off until you turn on **Allow changes** in the same Settings card): `update_application_status`, `record_outcome`, `tailor_resume`, `deep_job_fit`, `paste_job`, `start_hunt`, `stop_hunt`<br>
**Resources:** `ysy://profile`, `ysy://resume`, `ysy://jobs/top` &nbsp;·&nbsp; **Prompts:** interview prep for a company, weekly application summary

- **Read-only by default.** Action tools stay disabled until you turn on **Allow changes**.
- **Local only.** The MCP server talks to the YSY app over stdio and `127.0.0.1`; keep the app running for actions. Anything Claude reads to answer you becomes part of your Claude conversation.
- `tailor_resume` keeps an existing tailored resume (which may have your own edits) unless you explicitly ask to replace it, and backs up the old version first.

</details>

## Build from source

<details>
<summary><b>Windows: build the app, installer and portable ZIP</b></summary>

Requirements: Python 3.11+, Node.js 20+, and optionally [Inno Setup 6](https://jrsoftware.org/isinfo.php) for the installer.

```powershell
# 1. Backend dependencies
python -m venv backend\.venv
backend\.venv\Scripts\pip install -r backend\requirements.txt

# 2. Frontend dependencies
cd frontend; npm ci; cd ..

# 3. Build: Next.js static export -> PyInstaller exe -> portable ZIP -> Setup.exe
.\build-exe.ps1
```

Outputs go to `dist\`. Without Inno Setup, you still get the `.exe` and the portable `.zip`.

**Run from source** without packaging: `.\start-ysy.ps1` (add `-Dev` for the Next.js dev server with hot reload).

</details>

<details>
<summary><b>macOS</b></summary>

Mac builds are produced by GitHub Actions on macOS runners (`.github/workflows/release-macos.yml`) for both Apple silicon and Intel, and attached to each release as DMGs with SHA-256 files. See [docs/MAC_BETA_TESTING.md](docs/MAC_BETA_TESTING.md).

</details>

<details>
<summary><b>Repository layout</b></summary>

```
backend/     FastAPI server: agents, harness (CLI/API adapters), scrapers, pipeline, ATS scorer, MCP server, SQLite
frontend/    Next.js UI, exported as static files and bundled into the app
desktop/     Native window + tray launcher (pywebview, pystray) and PyInstaller specs
installer/   Inno Setup script for the Windows installer
landing/     Website (static) + /api/feedback relay to GitHub Issues
contracts/   SQLite schema and agent JSON schemas
docs/        Screenshots and the macOS beta testing guide
```

</details>

## FAQ

<details>
<summary><b>Is the ATS score what recruiters see?</b></summary>

No tool can promise that: every company's applicant tracking system is different and there's no official score. YSY checks what commonly trips these systems up (unreadable layouts, missing headings, missing contact details) and compares your resume with each job's requirements. Every point shows the check behind it.

</details>

<details>
<summary><b>Do I need to know how to code or install Python?</b></summary>

No. The installer and the Mac app bundle everything. The CLIs (Claude Code, Antigravity) are optional; an API key or a local model works too.

</details>

<details>
<summary><b>Does it apply to jobs for me?</b></summary>

No. YSY finds, scores and prepares; you review and click Apply yourself.

</details>

<details>
<summary><b>Which job sources does it use?</b></summary>

LinkedIn, Indeed, Naukri, Glassdoor and Google Jobs (via JobSpy), Greenhouse / Lever / Ashby company career pages from your watchlist, and Remotive, Arbeitnow and custom RSS feeds. You can also paste any job yourself.

</details>

<details>
<summary><b>How do I uninstall?</b></summary>

Windows: Settings → Apps → Installed apps → Yuva Sangrakshan Yojana → Uninstall. macOS: drag the app to the Bin. Your data folder is kept unless you delete it yourself.

</details>

## Contributing

Bug reports, ideas and pull requests are welcome.

- **Found a bug or have an idea?** [Open an issue](https://github.com/jyotiprakash2003/yuva-sangrakshan-yojana/issues/new/choose), or use **Anonymous Feedback** in the app's Settings or on the website.
- **Mac users:** the beta needs testers. The [testing guide](docs/MAC_BETA_TESTING.md) has a checklist.
- **Pull requests:** keep changes focused, and test against a throwaway data folder (`YSY_DATA_DIR`) so your real data stays untouched.

## License

[MIT](LICENSE). Free to use, change and share.

<div align="center">
<sub>Made in Odisha for every <i>yuva</i> looking for their first break.</sub><br>
<sub>An independent open-source project. Not a government scheme and not affiliated with any government body.</sub><br>
<sub>Skill vocabulary uses information from the O*NET 31.0 Database by the U.S. Department of Labor, Employment and Training Administration (USDOL/ETA), used under the CC BY 4.0 license (O*NET is a trademark of USDOL/ETA). This service uses the ESCO classification of the European Commission.</sub>
</div>
