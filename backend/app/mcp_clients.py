"""v6 MCP: connect/disconnect the YSY MCP server in Claude Code, Antigravity and Claude Desktop.

Safety rules:
- Never touch an entry we didn't create. An entry is "ours" only if it launches YSY's MCP
  server (``<YSY exe> --mcp`` or ``python -m app.mcp_server``). Anything else under our name
  is left alone and reported as a conflict.
- JSON config files are merged, never rewritten from scratch: other keys/servers are kept,
  a backup (``<file>.ysy-backup``) is written before each change, and writes are atomic.
- A config file that exists but isn't valid JSON is never overwritten.
- All paths can be redirected with environment variables so tests never see real configs.
"""

from __future__ import annotations

import json
import logging
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from app.config import BACKEND_DIR, DATA_DIR, IS_FROZEN

logger = logging.getLogger(__name__)

SERVER_NAME = "ysy"
BACKUP_SUFFIX = ".ysy-backup"

ENV_CLAUDE_CODE_CONFIG = "YSY_MCP_CLAUDE_CODE_CONFIG"  # ~/.claude.json
ENV_ANTIGRAVITY_CONFIG = "YSY_MCP_ANTIGRAVITY_CONFIG"  # ~/.gemini/config/mcp_config.json
ENV_CLAUDE_DESKTOP_CONFIG = "YSY_MCP_CLAUDE_DESKTOP_CONFIG"


class McpConfigError(Exception):
    """User-facing failure while changing an MCP client's configuration."""


# ---------------------------------------------------------------------------
# How to launch the YSY MCP server
# ---------------------------------------------------------------------------


def _default_data_dir_for_frozen() -> Path:
    local = os.environ.get("LOCALAPPDATA", "").strip()
    base = Path(local) if local else (Path.home() / "AppData" / "Local")
    return base / "YuvaSangrakshanYojana" / "data"


def server_launch_spec() -> dict[str, Any]:
    """The {command, args, env} an MCP client should run to start YSY's MCP server."""
    if IS_FROZEN:
        env: dict[str, str] = {}
        if sys.platform == "win32" and os.path.normcase(str(DATA_DIR)) != os.path.normcase(
            str(_default_data_dir_for_frozen())
        ):
            env["YSY_DATA_DIR"] = str(DATA_DIR)
        elif sys.platform != "win32" and os.environ.get("YSY_DATA_DIR", "").strip():
            env["YSY_DATA_DIR"] = str(DATA_DIR)
        return {"command": sys.executable, "args": ["--mcp"], "env": env}
    # From source: the venv interpreter + PYTHONPATH, so no cwd is needed (several clients
    # don't support one). Pin the data dir so the MCP process reads the same database.
    return {
        "command": sys.executable,
        "args": ["-m", "app.mcp_server"],
        "env": {"PYTHONPATH": str(BACKEND_DIR), "YSY_DATA_DIR": str(DATA_DIR), "PYTHONUTF8": "1"},
    }


def _entry_from_spec(spec: dict[str, Any]) -> dict[str, Any]:
    entry: dict[str, Any] = {"command": spec["command"], "args": list(spec["args"])}
    if spec.get("env"):
        entry["env"] = dict(spec["env"])
    return entry


def is_ysy_entry(entry: Any) -> bool:
    """True if a config entry launches the YSY MCP server (from any install location)."""
    if not isinstance(entry, dict):
        return False
    command = str(entry.get("command") or "")
    args = [str(a) for a in (entry.get("args") or [])]
    exe_name = Path(command.replace("\\", "/")).name.lower()
    if exe_name.startswith("yuvasangrakshanyojana") and "--mcp" in args:
        return True
    return len(args) >= 2 and args[0] == "-m" and args[1] == "app.mcp_server"


def _same_launch(entry: Any, spec: dict[str, Any]) -> bool:
    if not isinstance(entry, dict):
        return False
    return (
        os.path.normcase(str(entry.get("command") or "")) == os.path.normcase(spec["command"])
        and [str(a) for a in entry.get("args") or []] == list(spec["args"])
        and dict(entry.get("env") or {}) == dict(spec.get("env") or {})
    )


def desktop_snippet(spec: dict[str, Any] | None = None) -> str:
    """JSON to paste into Claude Desktop / Cursor / any MCP client config."""
    return json.dumps({"mcpServers": {SERVER_NAME: _entry_from_spec(spec or server_launch_spec())}}, indent=2)


def _quote_arg(a: str) -> str:
    return f'"{a}"' if (" " in a or not a) else a


def claude_code_manual_command(spec: dict[str, Any] | None = None) -> str:
    spec = spec or server_launch_spec()
    parts = ["claude", "mcp", "add", "--scope", "user"]
    for k, v in (spec.get("env") or {}).items():
        parts += ["-e", _quote_arg(f"{k}={v}")]
    parts += [SERVER_NAME, "--", _quote_arg(spec["command"]), *[_quote_arg(a) for a in spec["args"]]]
    return " ".join(parts)


# ---------------------------------------------------------------------------
# Config file locations
# ---------------------------------------------------------------------------


def _env_path(var: str) -> Path | None:
    raw = os.environ.get(var, "").strip()
    return Path(raw) if raw else None


def claude_code_config_path() -> Path:
    override = _env_path(ENV_CLAUDE_CODE_CONFIG)
    if override:
        return override
    cfg_dir = os.environ.get("CLAUDE_CONFIG_DIR", "").strip()
    if cfg_dir:
        return Path(cfg_dir) / ".claude.json"
    return Path.home() / ".claude.json"


def antigravity_config_paths() -> list[Path]:
    """Primary path first. The agy CLI reads ~/.gemini/config/mcp_config.json; older
    Antigravity IDE builds used ~/.gemini/antigravity/mcp_config.json (only touched if present)."""
    override = _env_path(ENV_ANTIGRAVITY_CONFIG)
    if override:
        return [override]
    gemini = Path.home() / ".gemini"
    paths = [gemini / "config" / "mcp_config.json"]
    legacy = gemini / "antigravity" / "mcp_config.json"
    if legacy.is_file():
        paths.append(legacy)
    return paths


def claude_desktop_config_path() -> Path:
    override = _env_path(ENV_CLAUDE_DESKTOP_CONFIG)
    if override:
        return override
    if sys.platform == "win32":
        appdata = os.environ.get("APPDATA", "").strip()
        base = Path(appdata) if appdata else Path.home() / "AppData" / "Roaming"
        return base / "Claude" / "claude_desktop_config.json"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "Claude" / "claude_desktop_config.json"
    return Path.home() / ".config" / "Claude" / "claude_desktop_config.json"


# ---------------------------------------------------------------------------
# Safe JSON merge
# ---------------------------------------------------------------------------


def read_json_config(path: Path) -> dict[str, Any]:
    """Missing or empty file -> {}. Invalid JSON or a non-object -> McpConfigError (never clobber)."""
    try:
        raw = path.read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        return {}
    except OSError as exc:
        raise McpConfigError(f"Could not read {path}: {exc}") from exc
    if not raw.strip():
        return {}
    try:
        data = json.loads(raw)
    except ValueError as exc:
        raise McpConfigError(
            f"{path} isn't valid JSON, so YSY won't change it. Fix or remove it, then try again."
        ) from exc
    if not isinstance(data, dict):
        raise McpConfigError(f"{path} doesn't contain a JSON object, so YSY won't change it.")
    return data


def _write_json_atomic(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_file():
        shutil.copy2(path, path.with_name(path.name + BACKUP_SUFFIX))
    tmp = path.with_name(path.name + ".ysy-tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def entry_state(path: Path, name: str = SERVER_NAME) -> dict[str, Any]:
    """Describe our entry in a JSON config: connected / conflict / error."""
    try:
        data = read_json_config(path)
    except McpConfigError as exc:
        return {"connected": False, "conflict": False, "error": str(exc), "config_path": str(path)}
    servers = data.get("mcpServers")
    entry = servers.get(name) if isinstance(servers, dict) else None
    return {
        "connected": is_ysy_entry(entry),
        "up_to_date": _same_launch(entry, server_launch_spec()) if entry is not None else False,
        "conflict": entry is not None and not is_ysy_entry(entry),
        "error": None,
        "config_path": str(path),
    }


def merge_server_entry(path: Path, spec: dict[str, Any], name: str = SERVER_NAME) -> str:
    """Add/refresh our server in ``mcpServers`` of a JSON config. Returns 'added'|'updated'|'unchanged'."""
    data = read_json_config(path)
    servers = data.get("mcpServers")
    if servers is None:
        servers = {}
    if not isinstance(servers, dict):
        raise McpConfigError(f"'mcpServers' in {path} isn't an object, so YSY won't change it.")
    existing = servers.get(name)
    if existing is not None and not is_ysy_entry(existing):
        raise McpConfigError(
            f"{path} already has a different MCP server named '{name}'. YSY left it untouched; "
            "rename or remove it yourself if you want to connect YSY."
        )
    if existing is not None and _same_launch(existing, spec):
        return "unchanged"
    new_entry = dict(existing) if isinstance(existing, dict) else {}
    new_entry.update(_entry_from_spec(spec))
    if not spec.get("env"):
        new_entry.pop("env", None)
    servers = dict(servers)
    servers[name] = new_entry
    data = dict(data)
    data["mcpServers"] = servers
    _write_json_atomic(path, data)
    return "updated" if existing is not None else "added"


def remove_server_entry(path: Path, name: str = SERVER_NAME) -> str:
    """Remove our entry only. Returns 'removed'|'absent'. Raises on a foreign entry."""
    if not path.is_file():
        return "absent"
    data = read_json_config(path)
    servers = data.get("mcpServers")
    if not isinstance(servers, dict) or name not in servers:
        return "absent"
    if not is_ysy_entry(servers[name]):
        raise McpConfigError(f"The '{name}' server in {path} wasn't created by YSY, so it was left alone.")
    servers = {k: v for k, v in servers.items() if k != name}
    data = dict(data)
    data["mcpServers"] = servers
    _write_json_atomic(path, data)
    return "removed"


# ---------------------------------------------------------------------------
# Claude Code (via its own CLI, user scope)
# ---------------------------------------------------------------------------


def resolve_claude_binary() -> str | None:
    try:
        from app.harness.claude_adapter import ClaudeCodeAdapter

        return ClaudeCodeAdapter().resolve_binary()
    except Exception:
        return shutil.which("claude")


def claude_code_add_argv(binary: str) -> list[str]:
    """`claude mcp add-json <name> -` reads the entry JSON from stdin: no quoting pitfalls
    with paths containing spaces or npm .cmd shims, and no -e/variadic parsing issues."""
    return [binary, "mcp", "add-json", "--scope", "user", SERVER_NAME, "-"]


def claude_code_add_payload(spec: dict[str, Any]) -> str:
    return json.dumps({"type": "stdio", **_entry_from_spec(spec)})


def claude_code_remove_argv(binary: str) -> list[str]:
    return [binary, "mcp", "remove", "--scope", "user", SERVER_NAME]


def _run_cli(argv: list[str], input_text: str | None = None, timeout: float = 60.0) -> subprocess.CompletedProcess[str]:
    from app.harness.base import build_utf8_env, hidden_subprocess_kwargs

    try:
        return subprocess.run(
            argv,
            input=input_text,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            env=build_utf8_env(),
            cwd=str(Path.home()),
            **hidden_subprocess_kwargs(has_input=input_text is not None),
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise McpConfigError(f"Couldn't run Claude Code: {exc}") from exc


def claude_code_state() -> dict[str, Any]:
    state = entry_state(claude_code_config_path())
    state["cli_found"] = resolve_claude_binary() is not None
    state["manual_command"] = claude_code_manual_command()
    return state


def connect_claude_code(runner: Any = None) -> dict[str, Any]:
    path = claude_code_config_path()
    state = entry_state(path)
    if state["conflict"]:
        raise McpConfigError(
            f"Claude Code already has a different MCP server named '{SERVER_NAME}'. YSY left it untouched."
        )
    binary = resolve_claude_binary()
    if not binary:
        raise McpConfigError(
            "Claude Code (claude) wasn't found on this PC. Install it, or run this yourself in a terminal: "
            + claude_code_manual_command()
        )
    run = runner or _run_cli
    spec = server_launch_spec()
    if state["connected"]:
        if state.get("up_to_date"):
            return {"ok": True, "result": "unchanged", **claude_code_state()}
        # Refresh a stale YSY entry (e.g. the app moved): remove ours, then add again.
        run(claude_code_remove_argv(binary))
    proc = run(claude_code_add_argv(binary), claude_code_add_payload(spec))
    if proc.returncode != 0:
        msg = (proc.stderr or proc.stdout or "").strip()[:400]
        raise McpConfigError(f"Claude Code couldn't add the YSY server: {msg or 'unknown error'}")
    return {"ok": True, "result": "added", **claude_code_state()}


def disconnect_claude_code(runner: Any = None) -> dict[str, Any]:
    state = entry_state(claude_code_config_path())
    if state["conflict"]:
        raise McpConfigError(f"The '{SERVER_NAME}' server in Claude Code wasn't created by YSY, so it was left alone.")
    if not state["connected"]:
        return {"ok": True, "result": "absent", **claude_code_state()}
    binary = resolve_claude_binary()
    if not binary:
        raise McpConfigError(
            f"Claude Code (claude) wasn't found. Run this yourself: claude mcp remove --scope user {SERVER_NAME}"
        )
    proc = (runner or _run_cli)(claude_code_remove_argv(binary))
    if proc.returncode != 0:
        msg = (proc.stderr or proc.stdout or "").strip()[:400]
        raise McpConfigError(f"Claude Code couldn't remove the YSY server: {msg or 'unknown error'}")
    return {"ok": True, "result": "removed", **claude_code_state()}


# ---------------------------------------------------------------------------
# JSON-config clients (Antigravity; Claude Desktop is detect + snippet)
# ---------------------------------------------------------------------------


def antigravity_state() -> dict[str, Any]:
    paths = antigravity_config_paths()
    states = [entry_state(p) for p in paths]
    primary = dict(states[0])
    primary["connected"] = any(s["connected"] for s in states)
    primary["up_to_date"] = all(s.get("up_to_date") for s in states if s["connected"]) if primary["connected"] else False
    primary["conflict"] = any(s["conflict"] for s in states)
    primary["config_paths"] = [str(p) for p in paths]
    return primary


def connect_antigravity() -> dict[str, Any]:
    spec = server_launch_spec()
    results = {str(p): merge_server_entry(p, spec) for p in antigravity_config_paths()}
    return {"ok": True, "result": results, **antigravity_state()}


def disconnect_antigravity() -> dict[str, Any]:
    results = {str(p): remove_server_entry(p) for p in antigravity_config_paths()}
    return {"ok": True, "result": results, **antigravity_state()}


def claude_desktop_state() -> dict[str, Any]:
    return entry_state(claude_desktop_config_path())


def all_client_states() -> dict[str, Any]:
    return {
        "claude_code": claude_code_state(),
        "antigravity": antigravity_state(),
        "claude_desktop": claude_desktop_state(),
    }
