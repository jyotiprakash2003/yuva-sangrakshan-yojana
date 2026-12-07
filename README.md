# Yuva Sangrakshan Yojana — Desktop Office

> **Local-first AI career & internship hunting assistant for Windows.**  
> **Download:** https://yuva-sangrakshan-yojana.vercel.app · **Releases:** https://github.com/jyotiprakash2003/yuva-sangrakshan-yojana/releases · **Issues:** https://github.com/jyotiprakash2003/yuva-sangrakshan-yojana/issues

Yuva Sangrakshan Yojana runs an organized 3-agent office directly on your PC (`100% local SQLite + Windows DPAPI vault`) to gather, rank, and draft applications for **full-time jobs and internships** automatically every day at a time you choose.

---

## Key Features

- **3-Layer Scraping Engine (Jobs + Internships):**
  - **Layer 1 (`python-jobspy`):** Sweeps LinkedIn, Indeed, Naukri, Glassdoor, and Google Jobs for both `fulltime` and `internship` roles.
  - **Layer 2 (Company ATS):** Directly fetches Greenhouse, Lever, and Ashby watchlists.
  - **Layer 3 (Remote Feeds):** Parses RSS, Remotive, and Arbeitnow feeds.
- **No. of Applicants Tracking:** Enriches LinkedIn postings with disclosed applicant counts, lets you check on demand inside any job drawer, and supports **Low competition (< 50)** filtering + sorting.
- **3 Specialized Office Agents:**
  - **Collector Sahab:** Expands search queries and deduplicates across boards/ATS/feeds.
  - **Vidhayak Ji:** Scores roles `0–100` honestly against your real resume, handles internships fairly, and escalates borderline roles to your **Ask Me Inbox**.
  - **PA Sir:** Drafts cover letters, cold emails, and LinkedIn DMs grounded strictly in your real experience, and tailors your resume to any Job Description with `.docx` / `.pdf` export.
- **Zero-Login Local Onboarding & Virtual Office Walkthrough:** Starts straight into the 3-step guide with resume-derived role/skill chips, Indian & global city alias autocomplete (e.g., `BBSR` → `Bhubaneswar`), and a live multi-page interactive walkthrough of the whole office.
- **Silent Background Tray & Windows Auto-Startup:** Closing the window hides it quietly to the system tray so the daily hunt runs at **your chosen time**, with Task Manager-controllable Windows boot startup and no terminal pop-ups. The tray app and the optional Windows Task share one daily claim, so the hunt never runs twice.
- **Flexible AI Engine (BYOK or Local CLIs):**
  - Start immediately with a **Gemini**, **OpenAI / OpenRouter / Ollama**, or **Anthropic** API key (encrypted with **Windows DPAPI**).
  - Install **Antigravity CLI (`agy`)** or **Claude Code (`claude`)** anytime using the built-in guide, and **Switch All 3 Agents** in one click inside Settings. Runs silently with zero terminal pop-ups.
  - **Plan-aware models:** the app reads your Antigravity model list (`agy models`) or your Claude Code plan tier and gives each agent the best model it allows; unavailable models are swapped automatically, and quota exhaustion is reported with its reset date.
- **Resizable PA Sir chat** (drag the top edge, or maximize).
- **Warm Parchment Light & Warm Charcoal Dark Mode.**

---

## Repository Structure

```
.
├── backend/       # FastAPI server, SQLite WAL DB, scrapers, agents, DPAPI vault, CLI/API adapters
├── frontend/      # Next.js static export bundled cleanly inside the desktop app (zero Node runtime needed)
├── desktop/       # PyInstaller native Edge WebView2 GUI + system tray launcher (--run-morning-hunt)
├── installer/     # Inno Setup 6 script (YuvaSangrakshanYojana-Setup-v5.0.exe)
├── landing/       # Static Vercel landing page + Serverless /api/feedback -> GitHub Issues relay
├── contracts/     # SQLite schema & agent JSON schemas
├── build-exe.ps1  # Full build pipeline (Next.js export -> PyInstaller EXE -> Portable ZIP -> Setup.exe)
├── MACOS_PLAN.md  # Architectural & CI plan for macOS (.dmg) support
└── LICENSE        # MIT License
```

---

## Quick Start (End Users)

1. Download **`YuvaSangrakshanYojana-Setup-v5.0.exe`** from the [Landing Page](https://yuva-sangrakshan-yojana.vercel.app) or [GitHub Releases](https://github.com/jyotiprakash2003/yuva-sangrakshan-yojana/releases).
2. Double-click to install per-user (no Admin password required; click **More info → Run anyway** if SmartScreen prompts for the unsigned beta build).
3. Complete the 3-step Guided Setup (Name, Resume, Roles/Skills, and API Key or Local CLI).

---

## Building From Source (Windows 10/11 64-bit)

```powershell
# 1. Create Python 3.11+ venv in backend\.venv & install dependencies
python -m venv backend\.venv
backend\.venv\Scripts\pip install -r backend\requirements.txt

# 2. Build Next.js static export + PyInstaller EXE + ZIP + Inno Setup Setup.exe
.\build-exe.ps1
```

*(Note: Installing **Inno Setup 6** compiles `dist\YuvaSangrakshanYojana-Setup-v5.0.exe`; without it, `build-exe.ps1` still builds the standalone `.exe` and portable `.zip`.)*

---

## Roadmap & Feedback

- **macOS Support (`.dmg`):** See [MACOS_PLAN.md](MACOS_PLAN.md) for the planned macOS Keychain, LaunchAgent, and GitHub Actions build plan.
- **Report a Bug / Suggest a Feature:** Open a [GitHub Issue](https://github.com/jyotiprakash2003/yuva-sangrakshan-yojana/issues/new/choose) or use the built-in **Anonymous Feedback** form in Settings (or on the landing page).

---

## License

Released under the [MIT License](LICENSE).
