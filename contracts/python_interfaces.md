# Python Cross-Module Interface Contract

Shared between **Session 1 (`ysy-backend-harness`)** and **Session 2 (`ysy-scrapers-agents`)**.
Both sessions MUST honor these exact module paths, function names, and signatures.

## 1. Provided by Session 1 (`ysy-backend-harness`) for Session 2

### `app/config.py`
- `ROOT_DIR: Path` (`yuva-sangrakshan-yojana/`)
- `BACKEND_DIR: Path` (`yuva-sangrakshan-yojana/backend/`)
- `CONTRACTS_DIR: Path` (`yuva-sangrakshan-yojana/contracts/`)
- `SCHEMAS_DIR: Path` (`yuva-sangrakshan-yojana/contracts/schemas/`)
- `DATA_DIR: Path` (`yuva-sangrakshan-yojana/backend/data/`)
- `DB_PATH: Path` (`yuva-sangrakshan-yojana/backend/data/ysy.db`)
- `SCRIPTS_DIR: Path` (`yuva-sangrakshan-yojana/scripts/`)

### `app/db/database.py`
- `init_db() -> None`: Creates `DB_PATH` parent dir and runs `contracts/db_schema.sql` cleanly.
- `get_connection() -> sqlite3.Connection`: Context-managed or returned SQLite connection with `row_factory = sqlite3.Row`, `PRAGMA journal_mode=WAL`, `PRAGMA foreign_keys=ON`.
- `get_setting(key: str, default: str = "") -> str`
- `get_agent(agent_id: str) -> dict`
- `get_profile_dict() -> dict` (plain `industry` string since v6.0.1; JSON fields decoded to Python lists: `target_roles`, `core_skills`, `preferred_locations`, `work_modes`, `excluded_keywords`)

### `app/events/bus.py`
- `event_bus`: singleton async pub/sub instance
  - `await event_bus.publish(event_type: str, data: dict) -> None`
  - `publish_sync(event_type: str, data: dict) -> None` (safe to call from sync threads or standalone scripts without an active event loop — no-op if no loop subscribers)

### `app/harness/manager.py`
- `class CLIInvocationResult(BaseModel)`:
  - `ok: bool`
  - `text: str`
  - `structured: dict | None = None`
  - `input_tokens: int = 0`
  - `output_tokens: int = 0`
  - `total_tokens: int = 0`
  - `estimated: bool = False`
  - `duration_ms: int = 0`
  - `error: str = ""`
- `harness_manager`: singleton instance of `HarnessManager`
  - `async def invoke_agent(self, agent_id: str, prompt: str, task_label: str, json_schema_path: Path | None = None, timeout_sec: int | None = None) -> CLIInvocationResult`
    - Handles DB status `sleeping -> working -> sleeping/error` in `finally`
    - Broadcasts `agent_status` and `tokens_updated` SSE events
    - Records row in `agent_runs`

## 2. Provided by Session 2 (`ysy-scrapers-agents`) for Session 1

### `app/pipeline/morning_hunt.py`
- `async def run_morning_hunt(run_id: str, trigger_type: str = "manual", hours_old: int = 24, skip_jobspy: bool = False, skip_llm: bool = False, max_jobs_per_source: int = 30) -> dict`:
  - Orchestrates Collector Sahab -> Deduplicator -> Vidhayak Ji -> `ask_me_items`.
  - Updates `hunt_runs` row `id = run_id` and emits `hunt_progress` and `ask_me_created` SSE events.
  - Returns the final `hunt_runs` row dict.

### `app/agents/pa_sir.py`
- `async def generate_job_draft(job_id: str, custom_instruction: str = "") -> dict`:
  - Reads job + `user_profile` from SQLite, calls `harness_manager.invoke_agent("pa_sir", ..., json_schema_path=SCHEMAS_DIR / "pa_sir_draft.schema.json")`.
  - Upserts into `job_drafts` and returns `JobDraftOut` dict.
- `async def handle_chat_message(target_agent_id: str, message: str, job_id: str | None = None) -> dict`:
  - Loads recent chat history, user profile, and relevant top jobs from SQLite.
  - Calls `harness_manager.invoke_agent(target_agent_id, ...)` (for `pa_sir` or `vidhayak_ji`).
  - Saves both user & agent messages to `chat_messages` and returns `{"user_message": ..., "agent_message": ..., "cited_jobs": [...]}`.
