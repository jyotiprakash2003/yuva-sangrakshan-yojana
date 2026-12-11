# YSY flagship roadmap: Jawab Index, the Daftar UI, and a sustainable YSY

Written 2026-12-11, against v6.1.0 (live on Windows and macOS, with the in-app updater).
This is the plan for everything after v6.1.x. Features are **ranked in execution order**. Each one lists why it exists, the design, how to build it in this codebase, how to test and ship it, and what success looks like.

Do them in order. Later features depend on earlier ones: Jawab needs the Applications register, and Plus needs analytics to price it.

---

## Status (2026-12-11): v7.0.0 shipped

**In v7.0.0:** A2 notice (app About, installer, website), B1 web scam checker (`/check`, stores nothing, no counters), B2 share cards, C1 Applications register ("File Movement"), C2 ghost-job signals, C3 Daftar UI (Morning Gazette, Triage mode, stamps, File Movement board), D1b Lokpal, `features` kill switches in `latest.json`, MCP `record_outcome`, Hinglish/Hindi fee patterns in the scam shield.

**Changed from the plan while building:**
- Check-ins are **not** stored as Ask Me items. Resolving an Ask Me item changes the job's status to saved/dismissed, which is wrong for a check-in. They live in `application_meta.next_checkin_at` and appear as their own section in the Inbox and on File Movement.
- Share-card PNGs are saved through `POST /api/share/stage` + `GET /api/share/{id}` (attachment), the same download path resume export uses, instead of relying on blob-URL downloads in pywebview.
- The web checker has no Redis counters or firewall rate limit (both need Vercel set-up by the founder).
- The 30-day auto-ghost only files an application after its check-in was ignored for 5 days, so applications migrated from v6 are asked about once before being filed.

**Moved to v7.1 (needs the founder):** Vercel storage (Neon/Upstash/Blob) for Jawab Index, community scam registry and install counts; Vercel Web Analytics; lawyer review before company-level Jawab results; a firewall rate limit on `/api/check`.
**Later / skipped for now:** code signing, YSY Plus and payments, Campus edition, Fit calibration, Jawab Verified, data reports.

---

## Contents

0. [Where we are and the rules for a live app](#0-where-we-are-and-the-rules-for-a-live-app)
1. [Ranked execution order (summary)](#1-ranked-execution-order)
2. [Phase A: measure and earn trust (website + 6.1.x)](#phase-a-measure-and-earn-trust)
3. [Phase B: growth without an install (website)](#phase-b-growth-without-an-install)
4. [Phase C: v6.2 "Daftar": the Applications register and the new UI](#phase-c-v62-daftar)
5. [Phase D: v6.3 "Jawab": the crowd-sourced reply index and Lokpal](#phase-d-v63-jawab)
6. [Phase E: v6.4 "YSY Plus": hosted AI, cloud hunt, Telegram/email digest](#phase-e-v64-ysy-plus)
7. [Phase F: Campus edition](#phase-f-campus-edition)
8. [Phase G: Jawab Verified employers and data reports](#phase-g-jawab-verified-and-data-reports)
9. [Marketing plan (runs through all phases)](#marketing-plan)
10. [Monetisation summary and pricing experiments](#monetisation-summary)
11. [Risks and how we handle them](#risks)
12. [Open decisions for the founder](#open-decisions)

---

## 0. Where we are and the rules for a live app

**Facts (checked 2026-12-11):**
- GitHub: 1 star, 0 forks. Downloads are in single digits per release (v6.1.0: 1 Setup, 1 ZIP, 0 DMGs). The website has **no analytics**, so we don't know the real install count or funnel.
- Feedback so far comes from non-technical users too (issue #4: a VFX Paint/Prep Artist). Setting up an AI provider is a hurdle for them.
- `jobs.status` stops at `applied` (`contracts/db_schema.sql`). The app never learns whether an employer replied.
- Every install fetches `latest.json` from the website every 12 h (`backend/app/updates/service.py`). That is our only channel to installed apps, so we use it for **kill switches** too (below).
- MIT licence. Anything inside the app can be copied, so **we charge only for things that cost money to run** (hosted AI, servers, people's time) and for data and services. The local core stays free.

**Rules for every feature below (because we are live):**
1. **Schema changes are additive only.** New tables and new nullable columns, with migrations in `init_db` guarded by existence checks, like the v6 migrations. Never rebuild `jobs` or `agents` (both have CHECK constraints that SQLite can't alter). Never change the meaning of an existing column.
2. **Old app versions keep working.** v6.0.x has no updater. Server endpoints are versioned (`/api/v1/...`) and old ones are never removed while installs still call them.
3. **Everything that sends data off the machine is opt-in, off by default,** shown in the Privacy section of the README and website, and can be turned off in Settings. This is the promise in our README ("No YSY account, server or telemetry"). When we add server features, we update that text **in the same release**, honestly.
4. **Kill switches.** Add a `features` block to `latest.json`:
   ```json
   "features": { "jawab_upload": true, "jawab_index": true, "share_cards": true, "cloud_ai": false }
   ```
   The app caches it (`app_settings.remote_features`). Server-dependent features check it. If a server feature misbehaves, we turn it off for every install by redeploying the website. A missing block means "use defaults". `scripts/make_latest_json.py` copies the block forward like it does the `mac` block.
5. **Each release goes through the existing flow** (see the release memory): tests → build → self-test/smoke-test → tag (Mac CI) → `make_latest_json.py` → website deploy. Features ship in **minor** versions (6.2, 6.3...); 6.x.y patches are fixes only.
6. **Test with a throwaway `YSY_DATA_DIR`,** never against the installed app, never by killing processes by name. No real network in unit tests (`httpx.MockTransport`).
7. **Design:** follow `contracts/design_tokens.json`. Warm parchment, accent `#E6A82E`, radius 8–10 px, pixel avatars with `steps()` animation. The forbidden list applies: no neon, no blur, no glow, no mesh gradients, no oversized bubbly cards, no dark-mode default. No new UI libraries.
8. **Respect `prefers-reduced-motion`** for every new animation, and keep every new flow usable by keyboard alone.

---

## 1. Ranked execution order

| # | Feature | Where it ships | Depends on | Effort (one dev) | Why this position |
|---|---|---|---|---|---|
| 1 | Website analytics + anonymous install count | Website + 6.1.1 | none | 2–3 days | Without numbers, nothing else can be judged |
| 2 | "Not a government scheme" notice + trust fixes | Website + 6.1.1 | none | 1 day | The name sounds like a sarkari yojana; scammers use that look, and so could confused users |
| 3 | Windows code signing | Release pipeline | Funding/approval | 1–3 weeks (mostly waiting) | SmartScreen warnings quietly lose installs |
| 4 | **Web Scam Checker** (`/check`) | Website | none | 1 week | Best top-of-funnel: no install, private, gets forwarded in WhatsApp groups |
| 5 | **Share cards** | 6.2 (and the website checker) | none | 1 week | Every share is free marketing |
| 6 | **Applications register** ("File Movement") + outcomes + check-ins + follow-ups | 6.2 | none | 2–3 weeks | Collects the outcome data Jawab needs; keeps users coming back after they apply |
| 7 | **Local ghost-job signals** | 6.2 | none | 1 week | Jawab-style value on day one with zero crowd data |
| 8 | **Daftar UI**: Morning Gazette, Triage mode, rubber stamps | 6.2 | 6 (stamps write statuses) | 2–3 weeks | The UI/UX signature. Makes YSY feel like nothing else |
| 9 | **Jawab Index** (opt-in reports, public index, Fit calibration) + **Lokpal** | 6.3 + server | 1, 6 | 4–5 weeks | The flagship moat |
| 10 | **Community scam registry** | 6.3 + server | 4, 9 | 1–2 weeks | Turns every user into scam defence for everyone |
| 11 | **YSY Plus**: hosted AI, cloud hunt, Telegram/email digest, payments | 6.4 + server | 1 (pricing data) | 5–6 weeks | First revenue; removes the AI-provider setup hurdle |
| 12 | **Campus edition** (TPO dashboard) | Separate web app + 6.5 | 6, 9 | 6–8 weeks + sales | The largest revenue line |
| 13 | **Jawab Verified** employers + data reports | Server | 9 with real data | 3–4 weeks | Only after the data is credible |

Rough calendar if one person works on it full time: Phase A–B in December–January, 6.2 by mid-February, 6.3 by end of March (before the April–June hiring season), Plus by May, Campus pilot to match the July–September placement season.

---

## Phase A: measure and earn trust

### A1. Website analytics + anonymous install count (rank 1)

**Why.** We can't tell whether a Reddit post worked, where people drop off, or how many installs are active.

**Design.**
- **Website:** turn on Vercel Web Analytics for the `ysy-landing` project. It is cookie-less, so no consent banner is needed. Track custom events: `download_click {platform}`, `check_scam_submit`, `feedback_submit`.
- **Installs, with no new telemetry:** installed apps already fetch `latest.json` every 12 h. Serve it through a function instead of a static file and count requests **by version and platform only**. Store no IP or identifier. That gives "active installs ≈ unique fetches per day / 2" without an install ID.
  - `landing/api/latest.js`: reads the static `latest.json`, increments a counter `latest:{YYYY-MM-DD}:{version}:{platform}` in Upstash Redis (Vercel Marketplace), returns the JSON with the same no-cache headers.
  - `landing/vercel.json`: rewrite `/latest.json` → `/api/latest`. Keep the static file as the fallback: if the function errors, the rewrite must still serve the file (test this), because the updater depends on it.
  - The app's `User-Agent: YSY-Desktop/<version>` already identifies version. Add the platform: `YSY-Desktop/6.1.1 (win32)`.
- **Funnel inside the app, opt-in:** a Settings switch "Share anonymous usage counts" (off by default, asked once in the What's new modal of 6.2). If on, once a day send `{version, platform, onboarding_done, hunts_7d, jobs_applied_7d, provider_type}` with no install ID.

**Privacy text.** Add to the README Privacy section and the website: "Update checks are counted by app version and platform, with no IP address or identifier stored."

**Success.** We can answer: downloads per week, % of downloads that complete onboarding, active installs per version.

### A2. "Not a government scheme" notice and trust fixes (rank 2)

**Why.** "Yuva Sangrakshan Yojana" reads like a government scheme. Job scams in India often imitate government schemes, so a cautious user may distrust us, and a careless one may think it is official. Both hurt.

**Do.**
- Website footer and About: "YSY is an independent open-source project. It is not a government scheme and is not affiliated with any government body." Same line in the app's Settings → About and in the installer's welcome page.
- Never use the national emblem, "Government of India", or tricolour seal graphics in any asset, card or video. The bureaucratic **characters** are satire and are fine; official symbols are not.
- Add a 60-second demo video above the fold on the website (record with demo data, the same data as the screenshots).

### A3. Windows code signing (rank 3)

**Why.** Unsigned installers show "Windows protected your PC". Many users stop there.

**Options, in order to try:**
1. **SignPath Foundation**: free code signing for qualifying open-source projects. Apply with the GitHub repo. The signing happens in CI, so it needs a GitHub Actions Windows build (we build locally today).
2. **Azure Artifact Signing (Trusted Signing)**: cheap monthly fee; check whether individuals in India are eligible at the time of applying.
3. **A commercial OV certificate** (Certum's open-source certificate is the cheapest), funded through GitHub Sponsors.

**Note.** OV certificates still build SmartScreen reputation slowly; signing fixes the worst of it but not instantly. macOS signing and notarisation needs the Apple Developer Program fee. Do it after Windows, and then in-app updates on Mac become possible (Sparkle), as `V6.1.0_PLAN.md` §7 notes.

**Steps when approved:** add a signing step to `build-exe.ps1` (sign the exe before Inno, then sign Setup.exe), update `installer/ysy-setup.iss` `SignTool`, and remove the SmartScreen paragraph from the README install steps.

---

## Phase B: growth without an install

### B1. Web Scam Checker, `yuva-sangrakshan-yojana.vercel.app/check` (rank 4)

**Why.** A fresher gets a WhatsApp forward: "Data Entry job, ₹35,000/month, pay ₹1,499 registration". They won't install an app to check it. They will paste it into a web page. The result is shareable, and every result page invites them to download YSY.

**Design (page).**
```
┌──────────────────────────────────────────────────────────┐
│  Is this job offer a scam?                                │
│  Paste the job message, email or link text. Nothing you   │
│  paste is stored.                                         │
│  ┌──────────────────────────────────────────────────────┐ │
│  │ (textarea, 8 rows)                                    │ │
│  └──────────────────────────────────────────────────────┘ │
│  [ Check this job ]                                       │
│                                                           │
│  ── Result ─────────────────────────────────────────────  │
│  [HIGH RISK stamp, red, slight rotation]                  │
│  Why:                                                     │
│   • Asks you to pay a registration fee (₹1,499)           │
│   • Contact is WhatsApp only                              │
│  Never pay to get a job. Real employers don't charge...   │
│  [ Share this warning ]  [ Check another ]                │
│                                                           │
│  YSY checks every job like this automatically, every      │
│  morning. [ Download free for Windows / Mac ]             │
└──────────────────────────────────────────────────────────┘
```
- Results: **High risk** (red stamp), **Be careful** (amber), **No warning signs found** (green, with the line "This doesn't prove a job is real. Never pay to apply.").
- Languages: English first; Hindi and Odia UI strings in the next iteration. The scam rules already match English text; add common Hindi/Hinglish fee phrases ("registration shulk", "fees jama") to `scam_shield.py` with tests.

**Build.**
- **One source of truth:** the rules stay in `backend/app/scrapers/scam_shield.py`. It is pure Python with no network and no dependencies, so it can run as a Vercel Python function unchanged.
  - Add `landing/api/check.py` (Vercel Python runtime) that imports a copy at `landing/api/_lib/scam_shield.py`.
  - Add `scripts/sync_web_rules.py` that copies the file and writes its SHA-256 into `landing/api/_lib/VERSION`. Add a test `backend/tests/test_web_rules_in_sync.py` that fails if the copy differs from the source, so the website can't drift from the app.
  - Add the sync to the release steps.
- `POST /api/check` body `{text}` (max 8,000 characters) → `{risk, reasons, never_pay_note, rules_version}`. Build the job dict as `{title:"", company:"", description_raw:text}`; check what `assess()` needs and adapt in the function, not in the shared module.
- **Store nothing** except counters `check:{date}:{risk}` in Redis. Rate-limit by IP at the edge with a Vercel Firewall rule (for example 30 requests/min).
- **Page:** `landing/check.html` + `landing/check.js` in the existing landing style (`styles.css`). `cleanUrls` already gives `/check`.
- **Share:** "Share this warning" builds a share card (B2/C-share module) and uses the Web Share API on phones, falling back to downloading the PNG. The share text: "This job offer asked for a fee. Checked with YSY: yuva-sangrakshan-yojana.vercel.app/check". **Never put the pasted text in the URL or card** (it can contain phone numbers and names).
- **SEO:** title "Is this job offer fake? Free job scam checker for India", an FAQ section with real patterns ("Is a registration fee for a job legal?", "Telegram job offers"), and `FAQPage` structured data.

**Tests.** Reuse the cases in `backend/tests/test_scam_shield.py` as golden cases and call the function handler locally against them. Add 20 real-world (anonymised) scam messages collected from users as cases.

**Success.** Checks per week, share-button rate, click-through from result to download.

### B2. Share cards (rank 5; ships in the app with 6.2, reused by B1)

**Why.** People share wins and warnings. A card with the YSY name and link travels further than any post we write.

**Cards (1080×1350 for feeds and WhatsApp; 1080×1920 for stories):**
1. **ATS Readiness**: score ring, the 4 category bars, "Checked with YSY, free and open source".
2. **Fit glow-up**: "Job Fit 58 → 84 after tailoring" for a job role (the company name only if the user ticks a box).
3. **Scam blocked**: "YSY flagged this offer: asked for a ₹1,499 fee". No pasted text.
4. **Morning Gazette**: today's hunt headline (see C3).
5. **Offer card** (after Jawab/C1): "Got an offer! 47 applications, 6 replies, 1 offer", a fresher milestone people love to post.

**Build.**
- `frontend/src/components/share/ShareCard.tsx`: renders the card as **SVG** using design tokens (no new libraries), converts SVG → `<canvas>` → PNG blob.
- Save: the app already relies on browser downloads to get the pywebview native Save dialog (`desktop/desktop_launcher.py:557`). **Check that blob-URL downloads work in pywebview on both Windows and macOS** before building the rest; if not, add `POST /api/share/save` that takes the PNG bytes and opens the existing save dialog.
- Fonts: embed the app font as a data URL in the SVG, otherwise canvas renders fallback fonts.
- Privacy: cards never contain the resume text, the email or the phone number. Show a preview before saving.
- Entry points: a "Share" button on the ATS Readiness card, in JobFitPanel after tailoring, on a scam-flagged job, and on the Gazette.

---

## Phase C: v6.2 "Daftar"

The theme of v6.2: **YSY becomes a working government office ("daftar") for your job hunt.** Jobs are files, decisions are stamps, applications move between desks, and every morning a gazette tells you what happened. It is playful but it solves real problems: fast triage, tracking what happens after Apply, and following up.

### C1. Applications register ("File Movement Register") (rank 6)

**Why.** After "Applied" the app goes silent. Freshers lose track of 50+ applications, never follow up, and can't tell which channels work. This register is also how we collect the outcomes that Jawab (D1) needs.

**Data model (additive).**
```sql
-- v6.2 applications register
CREATE TABLE IF NOT EXISTS application_events (
    id TEXT PRIMARY KEY,
    job_id TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    stage TEXT NOT NULL CHECK (stage IN (
        'applied','replied','assessment','interview','offer','accepted',
        'rejected','ghosted','withdrawn','scam')),
    occurred_at TEXT NOT NULL DEFAULT (datetime('now')),
    source TEXT NOT NULL DEFAULT 'user' CHECK (source IN ('user','auto','mcp')),
    note TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_app_events_job ON application_events(job_id, occurred_at);

CREATE TABLE IF NOT EXISTS application_meta (
    job_id TEXT PRIMARY KEY REFERENCES jobs(id) ON DELETE CASCADE,
    applied_via TEXT NOT NULL DEFAULT '',          -- 'company_site' | 'linkedin_easy' | 'naukri' | 'referral' | 'email' | 'other'
    resume_version_id TEXT,                        -- tailored_resumes.id that was sent, NULL = base resume
    fit_score_at_apply INTEGER,                    -- frozen at apply time (for calibration later)
    next_checkin_at TEXT,
    follow_up_sent_at TEXT,
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);
```
- `jobs.status` is **not** changed. When a stage is recorded, keep `jobs.status = 'applied'` for any stage from `applied` on, so existing filters, the MCP and the dashboard keep working. The **current stage** is the latest event (a view or a helper `current_stage(job_id)`).
- **Migration of existing data:** on first start of 6.2, for every job with `status='applied'` and no events, insert one `applied` event with `occurred_at = jobs.classified_at or scraped_at`, `source='auto'`. Mark the migration done in `app_settings` so it runs once.

**Behaviour.**
- When a user marks a job Applied (any existing path: drawer, table, MCP `update_application_status`), the app writes the event and opens a small **"How did you apply?"** popover: channel (one tap) and which resume (base or the tailored version, preselected if one exists). It freezes `fit_score_at_apply`. Skippable.
- **Check-ins through the Ask Me inbox** (reuse, don't build a new inbox):
  - Day 7 after applying with no event: "Did **Konark Analytics** reply about **Junior Data Analyst**?" with one-tap answers: *Yes, they replied* · *Interview/test* · *Rejected* · *Not yet*.
  - "Not yet" moves the next check-in to day 14, then day 30. At day 30 with no reply, the app records `ghosted` (`source='auto'`), and the user can undo it.
  - `ask_me_items` requires a `job_id` and has a fixed status CHECK. Add a nullable column `kind TEXT NOT NULL DEFAULT 'triage'` (`'triage' | 'checkin'`) and store the answer as an application event, resolving the item with the existing `approved/dismissed` statuses. The inbox page renders `checkin` items with the outcome buttons.
- **Follow-up drafts:** at the day-7 check-in, if the user says "Not yet", PA Sir offers a short polite follow-up email or LinkedIn message, drafted from the job and the resume version that was sent (reuse `generate_job_draft` with a `follow_up` instruction; store it in `job_drafts` as a new field `follow_up_body`, an additive column). Never sent automatically; copy button only.
- **Morning digest** (`backend/app/platform/digest.py`) adds one line when relevant: "2 applications waiting for replies · 1 check-in".
- **Interview prep, tied to what was sent:** when a stage becomes `interview`, PA Sir prepares a prep sheet from the exact resume version sent (`resume_version_id`) and the job: likely questions about each claim, the Job Fit gaps they may probe, and the company basics from the description. Reuses the MCP prompt "interview prep for a company" logic.

**API** (new router `backend/app/api/application_routes.py`, included with one line in `main.py`):
- `GET /api/applications?stage=&q=` → list with current stage, days in stage, next check-in.
- `POST /api/applications/{job_id}/events` body `{stage, occurred_at?, note?}`.
- `DELETE /api/applications/events/{event_id}` (undo).
- `PATCH /api/applications/{job_id}/meta` body `{applied_via?, resume_version_id?}`.
- `GET /api/applications/stats` → counts by stage, reply rate, median days to first reply, by channel. This feeds "your own Jawab" before the crowd version exists: "Company career sites: 4 replies from 20. LinkedIn Easy Apply: 0 from 25."

**MCP:** read tool `list_applications` returns the stage too; new action tool `record_outcome(job_id, stage, note?)`, behind **Allow changes**. Update the tool list in the README.

**UI:** see C3 for the File Movement board design.

**Tests** (`backend/tests/test_applications.py`): migration creates one event per applied job and runs once; stage helper; check-in schedule 7/14/30 and auto-ghost with undo; Ask Me `kind` migration on an old database; stats maths; MCP tool respects Allow changes; deleting a job cascades.

**Success.** 30%+ of users who apply to at least one job record at least one outcome within 30 days. Check-in answer rate above 40%.

### C2. Local ghost-job signals (rank 7)

**Why.** Many postings are never filled ("ghost jobs") or are reposted constantly. We can spot some of them with data already on the machine, before any crowd data exists.

**Signals (deterministic, explainable, like the scam shield):**
| Signal | Rule (starting values, tune with data) | Weight |
|---|---|---|
| Reposted | The same company + normalised title + city seen in 3+ separate hunts over 45+ days (compare a URL-free key; `compute_dedupe_hash` includes the URL, so it can't be used for this) | strong |
| Old posting | `posted_at` older than 30 days and still listed | medium |
| Flooded | LinkedIn `applicants_count` > 500 | weak (also shown as "high competition") |
| "Fresher" that isn't | title or description says fresher, but `experience_min` ≥ 2 (already detected in `india_prefilter`) | medium |
| Evergreen wording | "always hiring", "talent pool", "future opportunities", "general application" | medium |

- Result: `jobs.ghost_risk TEXT NOT NULL DEFAULT 'none'` (`none|maybe|likely`) and `jobs.ghost_flags_json TEXT NOT NULL DEFAULT '[]'`, added by migration, computed when jobs are saved and back-filled in batches like `backfill_scam_risk`.
- New module `backend/app/scrapers/ghost_signals.py` with `assess(job, history) -> (risk, reasons)`. `history` comes from one query over the posting key, so it stays fast.
- Needs a stored posting key: add `jobs.posting_key TEXT` (sha256 of normalised company | normalised title | normalised city), computed in `normalizer.py`, back-filled on upgrade. **D1 reuses this key.**
- UI: a grey "Maybe ghost" / amber "Likely ghost" chip next to the scam chip, with reasons in the drawer. Filter "Hide likely ghost jobs" next to "Hide high-risk".
- It never hides jobs automatically and never changes `match_score`.

**Tests:** each signal; key normalisation (case, punctuation, "Pvt. Ltd." vs "Private Limited", "Bengaluru" vs "Bangalore"); back-fill is idempotent.

### C3. The Daftar UI: Morning Gazette, Triage mode, rubber stamps (rank 8): the UI/UX flagship

**The idea in one line:** *your job hunt, run like a well-managed sarkari office, without the queues.* We already have the cast (Collector Sahab, Vidhayak Ji, PA Sir, pixel avatars that sleep and bounce). v6.2 builds the office around them. Three pieces, each solving a real UX problem:

#### C3.1 The Morning Gazette (Home): "what happened while you slept" in 10 seconds

**Problem.** Today Home shows cards and counts. The user has to piece the story together.

**Design.** The top of Home becomes a one-page gazette printed on parchment (our canvas colour), dated, with a masthead:
```
┌───────────────────────────────────────────────────────────────┐
│  THE YSY GAZETTE           Thursday, 11 December 2026 · No. 42 │
│ ───────────────────────────────────────────────────────────── │
│  COLLECTOR SAHAB BRINGS 42 FILES FROM 9 SOURCES               │
│  6 marked PRIORITY by Vidhayak Ji · 2 scams stopped at the gate│
│ ───────────────────────────────────────────────────────────── │
│  TOP STORY                         │  FILES PENDING           │
│  Junior Data Analyst               │  Konark Analytics · d12  │
│  Kalinga Analytics · BBSR · Hybrid │  "Usually replies in 9d" │
│  Fit 84 · 38 applicants · new      │  [Draft follow-up]       │
│  [Open file]  [Stamp: Prepare]     │  Odisha Tech · d3        │
│ ───────────────────────────────────┤                          │
│  ALSO TODAY                        │  LOKPAL'S NOTICE         │
│  • Python Intern, Remote India  81 │  "Pay ₹1,499 to join"    │
│  • Associate SE, Pune  77          │  offer hidden. [Why?]    │
│  • ... [Review all 6 in Triage →]  │                          │
└───────────────────────────────────────────────────────────────┘
```
- Headlines are generated **deterministically from data** (templates), not by an LLM, so it costs no tokens and is never wrong about counts. Example templates: "{agent} BRINGS {n} FILES FROM {k} SOURCES", "QUIET DAY: {n} NEW FILES, NONE URGENT", "{n} REPLIES ARRIVED: CHECK YOUR FILES".
- Typography: a serif display face for the masthead and headlines only (bundle one OFL font, for example a Noto Serif weight; it also covers Devanagari and Odia for later localisation), Inter for everything else. Thin rules (`divider` colour) between sections, no shadows.
- "Files pending" shows the applications register (C1) with days in stage. "Lokpal's notice" shows scam and ghost flags (C2, then D2).
- **Share:** "Share today's gazette" makes a share card (B2) with counts only, never company names unless the user ticks a box.
- The old dashboard cards (pipeline, agents, tokens) move below the gazette, unchanged.

**Build:** `frontend/src/components/dashboard/MorningGazette.tsx`; extend `/api/dashboard/summary` with the fields it needs (pending applications, check-ins due, scams and ghosts stopped today); headline templates in `frontend/src/lib/gazette.ts` with unit-tested selection rules.

#### C3.2 Triage mode: clear today's files in two minutes, keyboard first

**Problem.** Reviewing 40 jobs in a table is slow; people skim the top 5 and stop.

**Design.** A focused full-window view, one job "file" at a time, opened from the gazette ("Review all 6") or the Jobs Ledger (`T`).
```
┌─────────────────────────────── File 3 of 12 ────────────────┐
│ ┌─────────────────────────────────────────────────────────┐ │
│ │ FILE NO. YSY/2026/1211/003                     Fit 81   │ │
│ │ Python Developer Intern · Remote India · ₹15k stipend   │ │
│ │ Why it fits: Python, SQL, Flask match · 1 gap: Docker   │ │
│ │ Lokpal: no warnings · Ghost: none · 27 applicants       │ │
│ │ [ read full description ▾ ]                             │ │
│ └─────────────────────────────────────────────────────────┘ │
│   [A] Prepare application   [S] Save   [D] Dismiss   [→] Skip│
└──────────────────────────────────────────────────────────────┘
```
- Keys: `A` prepare (the existing Ask Me "Prepare application" path: save + queue PA Sir kit), `S` save, `D` dismiss, `→`/`J` next, `←`/`K` previous, `Z` undo, `Esc` exit. All also as buttons.
- Order: today's new jobs by `match_score`, scam-high and ghost-likely filtered out by default.
- End screen: "12 files cleared. 3 applications being prepared by PA Sir." with a link to the register.
- **Stamp animation** on each decision (C3.3), then the next file slides in (200 ms, `steps()` easing to match the pixel style; instant with reduced motion).

**Build:** `frontend/src/app/triage/page.tsx` (static export works with a client page), `components/triage/FileCard.tsx`. Uses existing endpoints for status changes and Ask Me resolve. Undo keeps a local stack and calls the inverse endpoint.

#### C3.3 Rubber stamps: the signature interaction

Every decision lands as a stamp on the file: **PRIORITY** (amber), **PREPARE** (green), **SAVED** (ink), **FILED** (dismissed, grey), **FRAUD** (Lokpal, red), **SANCTIONED** (offer!, green, with a pixel confetti burst of 12 squares, no glow).
- SVG stamps with a rough edge and a −6° to 6° rotation, 2-frame `steps()` press animation (scale 1.15 → 1), matching `ysy-pixel-bounce`.
- Stamps persist on the file in the Jobs Ledger and drawer as a small badge, so the history reads like a real file.
- **Sound:** off by default; a Settings toggle for a soft thud (tiny bundled WAV).
- **Accessibility:** stamps are decorative; the status change is announced through an `aria-live` region ("Job dismissed. Undo with Z.").

#### C3.4 File Movement board (UI for C1)

A new sidebar item **"File Movement"** (between Jobs Ledger and Inbox) at `/applications`:
- Columns as desks: **Applied → Replied → Test/Interview → Offer**, plus a collapsed tray for **Closed** (rejected, ghosted, withdrawn).
- Each card: company, role, "with employer for 12 days" (days in stage), the channel icon, and, once Jawab exists, "freshers usually hear back in 9 days".
- Drag a card to the next desk, or use its menu (drag and drop must have a keyboard alternative).
- Header strip from `/api/applications/stats`: "47 applied · 6 replies (13%) · median 11 days · best channel: company sites".
- Empty state: Collector Sahab asleep at an empty desk: "No files moving yet. Mark a job Applied and I'll follow it up."

**UI test plan for all of C3:** `npm run typecheck` and `npm run build`; manual pass with demo data in a throwaway `YSY_DATA_DIR` in light and dark; keyboard-only pass; reduced-motion pass (Windows: Settings → Accessibility → Visual effects → Animation effects off); new screenshots for README and the website.

**Ship v6.2** = C1 + C2 + C3 + B2 share cards, with the 6.2 What's new modal showing: the File Movement register, Triage mode, the Gazette, and the opt-in usage counts question (A1).

---

## Phase D: v6.3 "Jawab"

### D1. Jawab Index: which employers actually reply to freshers (rank 9: the flagship)

**What it is.** A crowd-sourced, privacy-preserving index of **reply rates and reply times per employer and per posting**, built from YSY users' opt-in application outcomes. Plus a public calibration of Job Fit against real callbacks.

**What users see.**
- In the Jobs Ledger: a "Jawab" column: `4/37 · 9d` (4 of 37 freshers heard back, median 9 days), or `–` when there's not enough data.
- In the drawer, a Jawab panel next to Job Fit:
  > **Jawab:** 4 of 37 freshers who applied heard back · median 9 days · last report 3 days ago.
  > This posting has been reposted 6 times. No one reported a reply. **Likely ghost job.**
- On the File Movement board: "freshers usually hear back from this company in 9 days. You're on day 12. Follow up?"
- In the Job Fit panel, once there is enough data: "At Fit 80+, freshers got replies **3×** more often than at Fit 50 or below." (Numbers come from the real calibration, never hard-coded.)
- A public page `yuva-sangrakshan-yojana.vercel.app/jawab`: top-replying employers for freshers by city and role family, worst ghosters (only above the threshold, phrased as statistics), and the monthly "State of fresher hiring" numbers.

**Privacy design (non-negotiable).**
1. **Opt-in.** Settings → "Contribute to Jawab" (off by default). Asked once with a clear explanation and an example of the exact payload. Showing the index needs no opt-in.
2. **What leaves the machine, per outcome:**
   ```json
   {
     "v": 1,
     "company_key": "konark analytics|konarkanalytics.com",
     "posting_key": "<sha256 from C2>",
     "role_family": "data",
     "city_tier": "tier2",
     "stage": "replied",
     "days_to_stage": 9,
     "week": "2026-W50",
     "fit_bucket": "70-79",
     "exp_bucket": "0-1",
     "channel": "company_site"
   }
   ```
   No resume, no name, no email, no job text, no exact dates, no install ID. Company names are public information; the user's details are what we protect.
3. **The index is downloaded whole** (a static gzip file, refreshed daily) and looked up locally. The server never learns which jobs a user is looking at.
4. **k-anonymity threshold:** a company or posting appears only with **≥ 5 reports from distinct submitters in a 180-day window**. Small cells are hidden or merged into "role family + city tier".
5. **Deletion:** the app keeps a local list of report receipts (random per-report IDs). "Withdraw my reports" sends those IDs for deletion. This works without accounts.
6. Follow India's **DPDP Act 2023** standards for consent text, purpose limitation and deletion, even though the payload is designed to be non-personal. Get one review from a lawyer before launch.

**Fighting fake reports.**
- Only send a report when the install itself saw the job and recorded `applied` at least 2 days before the outcome (the `applied` event is local evidence).
- One report per posting per stage per install (enforced locally, and on the server with a rotating per-install token, see below).
- **Per-install token without identity:** on opt-in, the app gets a random token from `/api/v1/jawab/enroll` (rate-limited per IP per day at the edge). Reports carry the token; the server keeps it only to cap reports per token per day (for example 20) and to delete everything from a token flagged for abuse. The token is never linked to anything else. Rotate it every 90 days.
- Outlier checks in the nightly aggregation: a burst of identical reports for one company in one day is held for review.
- Employer manipulation is the bigger risk later (D1 gives them a reason). The threshold, caps and burst review cover the basics; add more when there is a real attempt.

**Build: app side (`backend/app/jawab/`).**
- `report.py`: builds payloads from `application_events` + `application_meta` + `jobs`; queue table `jawab_outbox(id, payload_json, receipt_id, created_at, sent_at)`; sends in a batch once a day (piggyback on the scheduler loop), never during a hunt, with retries. Respects the `jawab_upload` kill switch.
- `index.py`: downloads `jawab-index.json.gz` (website first, GitHub release asset as fallback, the same pattern as `updates/service.py`), checks its SHA-256 from a small `jawab-index.meta.json`, loads it into `jawab_index(posting_key, company_key, reports, replies, median_days, ghost_rate, updated_at)` in one transaction. Daily, and never more than once in 20 h.
- `company_key()`: normalised name (lowercase, strip "pvt ltd", "private limited", "llp", "technologies", punctuation) + registrable domain of the apply URL when it is the company's own site (not linkedin.com, naukri.com, greenhouse.io and so on). Unit-test it heavily; most Jawab quality depends on this.
- Join into the jobs list and detail APIs: `jawab: {reports, replies, median_days, ghost_rate} | null`.
- Ghost-job signal C2 gains a crowd signal: posting key with ≥ 10 reports and 0 replies → `likely`.
- MCP: read tool `get_reply_rate(job_id | company)`.

**Build: server side (`landing/api/`, same Vercel project).**
- Storage: Neon Postgres from the Vercel Marketplace. Tables: `jawab_reports` (payload columns + token hash + received_at), `jawab_tokens` (token hash, created_at, flagged), `jawab_deletions`.
- `POST /api/v1/jawab/enroll` → `{token}`.
- `POST /api/v1/jawab/report` → validates the schema strictly (reject unknown fields, so the app can never accidentally send more), checks caps, stores, returns `{ok, receipt_ids}`.
- `POST /api/v1/jawab/withdraw` body `{receipt_ids:[...]}`.
- A nightly scheduled job (Vercel cron/schedules): aggregates with the threshold, writes `jawab-index.json.gz` + meta to Vercel Blob, and writes the public page data (`jawab-public.json`).
- Firewall rate limits on all three endpoints.
- Public page `landing/jawab.html` + `jawab.js` reads `jawab-public.json`.

**Fit calibration (the claim nobody else can make).**
- The nightly job also computes reply rate by `fit_bucket` (and by role family when there's enough data), with confidence intervals. It publishes the curve on `/jawab` and in the index file.
- The app shows the calibration line in JobFitPanel only when the bucket has ≥ 200 reports.
- If the data shows the score **doesn't** predict replies, we say so and fix the scorer. That honesty is part of the brand.

**Cold start.** The index is useless until reports arrive, so:
1. Ship C1 + C2 in 6.2 first so outcomes are already being recorded locally when 6.3 asks for opt-in. On opt-in, the app offers to contribute **past** outcomes from the register (with the same 2-day evidence rule), so the index starts with history, not from zero.
2. Seed the campus pilot (F) and ambassadors (marketing) with a goal of ~300 contributing users before the public page launches.
3. Until thresholds are met, the public page shows only aggregate numbers ("freshers reported N applications this month; X% got any reply").

**Tests.** Payload builder never includes any field outside the schema (property test with random profiles and resumes containing emails and phone numbers); evidence rule; caps; withdraw; index download with bad SHA is rejected and the old index kept; company key normalisation table; the kill switch stops uploads; server schema validation rejects extra fields; aggregation honours k=5.

**Success.** 25% of active installs opt in; 1,000 reports and 50 companies above the threshold within 60 days of launch.

### D1b. Lokpal, the fourth agent

**Role:** the ombudsman who watches employers. He owns the scam shield, ghost signals, Jawab warnings and the community scam registry. He is **deterministic**: no LLM calls, no tokens. That keeps him cheap and his verdicts repeatable, the same as the scam shield today.

- Avatar: a new pixel avatar in the same style (`frontend/public/avatars/lokpal.png`), with a magnifying glass. Statuses: sleeping, working (during the hunt's assess step), attention (a high-risk job found today).
- The `agents` table has a CHECK on `cli_provider` and seeds LLM agents. **Don't insert Lokpal there.** Add him to the frontend agent list (`office-context.tsx` `DEFAULT_AGENTS`, `AgentAvatar` maps) as a non-LLM agent with no model switcher, and give him the "Lokpal's notice" box on the Gazette.
- Copy voice: short, formal, protective. "Objection: this offer asks for a ₹1,499 fee. Real employers don't charge to hire."

### D2. Community scam registry (rank 10)

**Why.** Scammers reuse the same Telegram handles, WhatsApp numbers and email domains. One user's report should protect everyone.

**Design.**
- "Report scam" on any job (and on the website checker result) sends `{indicators: [{type: 'telegram'|'whatsapp'|'email_domain'|'url_domain', value}], reason, rules_version}`. Indicators are extracted **locally** from the posting text by the same regexes the scam shield uses. The user reviews them before sending. No other text is sent.
- Server: same token and cap scheme as Jawab. An indicator becomes **published** after ≥ 3 independent reports, or 1 report plus a high-risk score from the rules.
- Published indicators ship in a signed `scam-registry.json` (downloaded with the Jawab index). `scam_shield.assess()` gets an optional `registry` argument: a match is a strong signal ("This WhatsApp number was reported as a scam by 7 YSY users").
- **Appeals:** an email address on the website for "my number was wrongly listed"; we remove on review. Phone numbers are stored hashed in the public file (the app hashes what it finds in a posting and compares), so the public file is not a phone list.
- The website checker uses the registry too.

---

## Phase E: v6.4 YSY Plus

**Principle:** everything that works today stays free. Plus sells **convenience that costs us money to run**: hosted AI, a server that hunts while the PC is off, and messages to the phone. Because the code is MIT, the paid parts live on our servers, not behind a check in the app.

### E1. Hosted AI ("YSY Cloud AI"): no API key, no CLI

**Why.** Picking and setting up an AI provider is the hardest onboarding step for non-technical users.

**Build with no schema change:** the app already supports an OpenAI-compatible provider with a custom base URL (`harness/api_adapter.py`, `openai_base_url`, used for Ollama). YSY Cloud AI is just another such endpoint:
- Server `landing/api/v1/ai/chat/completions` (OpenAI-compatible), authenticated with the user's Plus licence key as the API key. It checks the licence, enforces a monthly quota per key (Upstash Redis counters), and forwards to a cheap, capable model through Vercel AI Gateway with a hard budget.
- Onboarding gets a 4th option: **"YSY Cloud AI (easiest)"**: paste the licence key, done. It sets `openai_api` + base URL `https://yuva-sangrakshan-yojana.vercel.app/api/v1/ai` + the key, using the existing secret store (DPAPI/Keychain).
- **Free trial** to get people through onboarding: 7 days or a small fixed quota per new install (enroll token, rate-limited per IP), enough for one hunt's scoring and two tailored resumes.
- **Price it from real costs:** `agent_runs` already records tokens per call. Before setting prices, measure the tokens of a typical week (hunts, drafts, tailoring) from a few real users who opt in to share their usage counts, multiply by the model's current price, and charge at least 3× that.
- Privacy text: "With YSY Cloud AI, your resume and job text pass through our server to the AI provider. We don't store them." Make sure the function logs no request bodies.

### E2. Cloud hunt + phone digest

**Why.** The morning hunt needs the PC on. Many freshers use a shared or family PC, or a laptop that is off at 8 AM.

**Design.**
- Opt-in "Cloud profile": roles, skills, cities, experience, excluded keywords. **No resume text** (it is not needed for discovery; quick fit can use the skills list).
- The server hunts **only public, permitted sources**: Greenhouse/Lever/Ashby public board APIs, Remotive, Arbeitnow, RSS. **We do not scrape LinkedIn, Naukri or Indeed from our servers**: it gets blocked quickly and carries legal risk for a paid service. Those stay in the local hunt on the user's PC.
- Results are pushed as a digest to **Telegram** (a free bot; the user links it with a one-time code) and **email** (a transactional email provider). WhatsApp has per-message costs and needs approved templates; add it later if Plus revenue supports it.
- When the PC comes on, the app pulls the cloud results into the Jobs Ledger (`source='ysy_cloud'`), deduplicated with the posting key.
- Server: a scheduled function per time slot, a `cloud_profiles` table, delete-on-request.

### E3. Payments and licences

- **Razorpay** for UPI, cards and netbanking. You'll need KYC; ask a CA about sole proprietorship and GST before turning payments on.
- Licence key = a signed token (Ed25519) with plan, expiry and quota; the server checks it, and the app only stores and sends it. Plans are managed by a Razorpay webhook → `licences` table.
- **Plans to test (prices are hypotheses until tested):**
  - **Hunt Pass:** ₹49 for 7 days (one-time UPI). Matches how students pay and fits placement-season peaks.
  - **Monthly:** ₹99/month.
  - **Season:** ₹399 for 6 months.
  - **Free forever:** everything local, plus the free Jawab index and the web scam checker.
- Settings → "YSY Plus" card: status, quota left, manage, restore with email. Never nag; at most a small mention in the onboarding provider step and the What's new modal.

**Tests:** licence verification (expired, tampered, wrong plan); quota counting; the AI proxy never logs bodies; the cloud hunt never calls blocked sources; Razorpay webhook signature check.

**Success.** 2–4% of active installs pay within 60 days; gross margin above 60% after AI and server costs.

---

## Phase F: Campus edition

**Why.** Tier-2/3 colleges are judged on placements (they matter for rankings and admissions) and have Training & Placement (T&P) cells with small budgets but real needs. They can pay where students can't.

**What the college gets:**
- A **TPO dashboard** (separate Next.js app on Vercel, `campus.` subdomain or `/campus`): how many students joined, average ATS Readiness and how it changed after workshops, applications and replies by stage (from Jawab-style reports with the same anonymisation, aggregated per college with k ≥ 10), the most common missing skills across the batch (so they can plan training).
- A **verified campus-drive feed**: the TPO posts drives; they arrive in students' Jobs Ledgers as `source='campus'` with a "Verified by your college" badge, skipping the scam shield's freemail rule for those.
- **ATS clinics:** we run workshops (a deck, a demo, live resume fixes). This is also our main acquisition channel.
- Bulk YSY Plus for students (hosted AI at the college's cost).

**How students join:** Settings → "Join my college" → enter a join code. The app then sends the college **only aggregates and opt-in fields** (ATS score, outcome stages, missing-skill keywords). Never the resume. Students can leave any time.

**Pricing to test:** free pilot for 2–3 colleges for one placement season → then per student per year (start around ₹100–200/student/year and adjust from the pilot). Annual invoice, which needs the business set-up from E3.

**Sequence:** pilot with 2 Odisha colleges in July–September (placement season), collect testimonials and before/after numbers, then sell to 10 colleges for the next season.

---

## Phase G: Jawab Verified and data reports

Only once Jawab has 6+ months of credible data.

- **Jawab Verified (earned):** employers whose Jawab reply rate and reply time beat a published bar get a badge in the app and on `/jawab`. It can't be bought.
- **Verified listings (paid):** employers (startups and SMEs hiring freshers) can pay to post jobs in a separate, clearly labelled "Verified employers" section, **if** they commit to replying to every applicant within 14 days, which Jawab then checks. If their Jawab data shows they don't reply, the listing is removed. **Paid listings never change Fit, match or Jawab scores, and never appear in the main ranked list as if organic.** Write this in a public policy page.
- **Data reports:** an annual "State of Fresher Hiring in India" (free, for press and reach) and custom aggregate reports for researchers, state skill-development missions and CSR programmes. Only aggregates above the threshold, never raw reports.

---

## Marketing plan

Our biggest problem is reach, so marketing runs in parallel with every phase.

**Positioning (one line):** *"The free job finder for Indian freshers that tells you which jobs fit, which are scams, and which companies actually reply."*

**1. Data posts (monthly, start in Phase A).** We can publish before Jawab exists, from what the app already computes. Write `scripts/research_hunt.py` (local, uses the existing scrapers with a research profile per city and role family, never sends anything) and publish monthly:
- "We scanned N 'fresher' jobs in 10 cities. X% asked for 2+ years of experience." (from `india_prefilter`)
- "Y% of fresher postings in Tier-2 cities had scam warning signs." (scam shield)
- "Z% of postings were reposts older than 30 days." (ghost signals, after C2)
- Post on LinkedIn (the founder's account, personal story + chart), r/developersIndia, r/Indian_Academia, r/btechtards, r/odisha, r/bhubaneswar. Pitch to Indian tech and education reporters with the chart. Once Jawab is live, these posts become unique: "Only 1 in 9 fresher applications gets any reply."

**2. The cast is the brand.** Short vertical videos (Reels, Shorts) in Odia, Hindi and English:
- "Collector Sahab visited 10 job boards before you woke up."
- "Lokpal caught a ₹1,499 'registration fee' offer."
- "Vidhayak Ji stamped 6 files PRIORITY."
- "PA Sir wrote my follow-up email."
Use the pixel avatars and the stamp animation (record from the app). Satire of sarkari style, never official symbols (A2).

**3. Campus ambassadors (Odisha first).** OUTR, VSSUT, NIT Rourkela, KIIT, SOA (ITER), Silicon, GIET, CET and others.
- One ambassador per college: final-year student, gets YSY Plus free, a certificate and a LinkedIn recommendation.
- Their job: a 45-minute "ATS clinic" in the T&P cell, a WhatsApp group drop of the scam checker, and introducing us to the TPO (feeds Phase F).

**4. The scam checker in WhatsApp and Telegram groups.** Fresher job groups are where scams spread. Post a helpful message, not an ad: "Before paying any 'registration fee', paste the message here: …/check". Ask ambassadors and admins to pin it.

**5. Launches.**
- **Show HN** with the technical angle: local-first desktop app, deterministic and explainable scoring, MCP server, Jawab's privacy design (whole-index download, k-anonymity). Do this at the 6.3 launch.
- **Product Hunt** at the 6.3 launch, with the Gazette and stamps as the visuals.
- Submit to "awesome MCP servers" lists after any MCP improvement.

**6. The website.** A demo video above the fold (A2), the scam checker in the main nav, the Jawab public page, the "Not a government scheme" line, testimonials from beta users (with permission), Hindi and Odia versions of the main page.

**7. Build in public.** A weekly short post (X/LinkedIn) with real numbers from A1: downloads, scams caught, and later replies tracked. Honest numbers, including bad weeks.

**30-day starter calendar (Phase A–B):**
| Week | Ship | Post |
|---|---|---|
| 1 | A1 analytics, A2 notice | Founder story on LinkedIn ("why I built this in Odisha") |
| 2 | B1 scam checker | "Before you pay a job 'registration fee', check it here" in r/developersIndia, r/odisha + 10 WhatsApp/Telegram groups |
| 3 | Research hunt script, first data post | "X% of fresher jobs want 2+ years" chart post; pitch 3 reporters |
| 4 | Ambassador sign-ups (5 colleges) | First Reel with the agents; first ATS clinic |

**Metrics to watch weekly:** website visitors → download clicks → installs (latest.json counts) → onboarding completed (opt-in counts) → weekly active → applications recorded → Jawab opt-ins → paid.

---

## Monetisation summary

| Stream | Phase | Who pays | Risk to trust | Notes |
|---|---|---|---|---|
| GitHub Sponsors | Now | Supporters | None | Earmark for code signing |
| YSY Plus (hosted AI, cloud hunt, digest) | E | Freshers via UPI | Low, if the free core stays complete | Price at ≥3× measured cost |
| Campus edition | F | Colleges | Low, with student consent | Likely the largest line |
| Verified listings (with reply commitment) | G | Employers | **Medium**: needs strict separation from scores | Public policy page |
| Data reports | G | Institutions / CSR | Low, aggregates only | Also PR |
| Grants (open-source, CSR, state skill missions) | Any | Institutions | None | Apply once Jawab has data |

**Never:** sell or share individual data, show ads, let anyone pay for ranking, put a paywall on a local feature that works today.

---

## Risks

| Risk | Mitigation |
|---|---|
| Defamation complaints over Jawab or the registry | Statistics, not accusations; k-thresholds; employer response and appeal address; lawyer review before 6.3 |
| Fake or poisoned reports | Local evidence rule, per-token caps, burst review, threshold |
| Privacy mistakes | Strict server schema (reject extra fields), payload property tests, opt-in, whole-index download, no logging of bodies |
| JobSpy / LinkedIn / Naukri breakage | Keep scraping local; widen ATS and feed sources; campus feeds and paste-a-job as fallbacks |
| Server costs grow with users | Static files on Blob for the index; caps; AI Gateway budgets; kill switches in `latest.json` |
| Updater is the only channel to installs | Test every 6.x release end to end (the open item in `V6.1.0_PLAN.md`) before shipping features that depend on servers |
| Users confuse YSY with a government scheme | A2 notice everywhere; no official symbols |
| Cloning by a well-funded competitor | They can copy code, not the Jawab dataset, the contributors, the campus relationships or the brand |
| Founder bandwidth | Ship in the ranked order; don't start Phase E before Jawab has users |

---

## Open decisions

1. **Jawab naming:** "Jawab Index" + "Lokpal" (recommended), or something else.
2. **Where server code lives:** in `landing/` in the same repo (simplest, recommended until it grows) or a new `ysy-server` repo.
3. **Opt-in usage counts (A1):** ask in the 6.2 What's new modal (recommended) or only in Settings.
4. **Code-signing route:** apply to SignPath Foundation first (recommended).
5. **Business set-up for payments** (sole proprietorship, GST): needed before Phase E. Talk to a CA in Phase C.
6. **Plus prices:** confirm after measuring token costs and a small price test with early users.
