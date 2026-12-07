"""Antigravity CLI (agy) adapter."""

from __future__ import annotations

import asyncio
import json
import subprocess
import time
from pathlib import Path
from typing import Any

from app.config import DATA_DIR
from app.db.database import get_setting, set_setting
from app.harness.hunt_control import run_tracked
from app.platform.cli_paths import find_cli
from app.harness.base import (
    BaseCLIAdapter,
    CLIInvocationResult,
    build_utf8_env,
    estimate_tokens,
    extract_json_object,
    extract_usage_tokens,
    hidden_subprocess_kwargs,
)

AGY_FALLBACK_MODELS: list[dict[str, str]] = [
    {"id": "gemini-4-neon-medium", "display_name": "Gemini 4 Neon (Medium)"},
    {"id": "gemini-4-carbon-high", "display_name": "Gemini 4 Carbon (High)"},
    {"id": "gemini-4-carbon-low", "display_name": "Gemini 4 Carbon (Low)"},
    {"id": "claude-sonnet-5-5-medium", "display_name": "Claude Sonnet 5.5 (Medium)"},
    {"id": "claude-opus-5-5-medium", "display_name": "Claude Opus 5.5 (Medium)"},
]

AGY_WINDOWS_FALLBACK_PATHS = [
    Path.home() / "AppData" / "Local" / "agy" / "bin" / "agy.exe",
]

MAX_WINDOWS_CMDLINE_CHARS = 28_000


def _fit_prompt_to_cmdline(base_cmd: list[str], prompt: str) -> list[str]:
    """Build final argv with -p=<prompt> guaranteed to stay below Windows CreateProcessW limits."""
    candidate = [*base_cmd, f"-p={prompt}"]
    if len(subprocess.list2cmdline(candidate)) < MAX_WINDOWS_CMDLINE_CHARS:
        return candidate

    marker = "\n...[truncated]...\n"
    # Binary search for the largest prefix+suffix budget that fits safely under the limit
    low = 200
    high = len(prompt)
    best_prompt = prompt[:200] + marker
    while low <= high:
        mid = (low + high) // 2
        head_len = int(mid * 0.7)
        tail_len = mid - head_len
        if tail_len > 0:
            truncated = f"{prompt[:head_len]}{marker}{prompt[-tail_len:]}"
        else:
            truncated = f"{prompt[:head_len]}{marker}"
        test_cmd = [*base_cmd, f"-p={truncated}"]
        if len(subprocess.list2cmdline(test_cmd)) < MAX_WINDOWS_CMDLINE_CHARS:
            best_prompt = truncated
            low = mid + 1
        else:
            high = mid - 1
    return [*base_cmd, f"-p={best_prompt}"]


def _extract_error_from_obj(obj: dict[str, Any]) -> str | None:
    """Return an error string if an agy JSON envelope indicates an error."""
    status_val = str(obj.get("status") or "").strip().upper()
    if obj.get("is_error") or status_val == "ERROR":
        err = obj.get("error") or obj.get("message") or obj.get("result") or "Antigravity CLI returned an error."
        if isinstance(err, dict):
            err = err.get("message") or json.dumps(err, ensure_ascii=False)
        return str(err)[:500]
    err_field = obj.get("error")
    if err_field:
        if isinstance(err_field, dict):
            msg = err_field.get("message") or json.dumps(err_field, ensure_ascii=False)
        else:
            msg = str(err_field)
        if msg.strip():
            return msg.strip()[:500]
    return None


class AntigravityAdapter(BaseCLIAdapter):
    """Adapter for the local Antigravity CLI (`agy`)."""

    provider_name = "antigravity"
    _CACHE_TTL_SEC = 600.0  # 10 minutes

    def __init__(self) -> None:
        self._models_cache: list[dict[str, str]] | None = None
        self._models_cached_at: float = 0.0
        self._models_binary: str | None = None
        self._version_cache: str | None = None
        self._version_binary: str | None = None

    def resolve_binary(self) -> str | None:
        configured = get_setting("agy_binary_path", "").strip()
        if configured and Path(configured).is_file():
            return configured
        found = find_cli("agy")  # v6 mac: also searches Homebrew/npm/nvm dirs off-Windows
        if found:
            return found
        for candidate in AGY_WINDOWS_FALLBACK_PATHS:
            if candidate.is_file():
                return str(candidate)
        return None

    def _read_disk_probe_cache(self, binary: str) -> dict[str, Any] | None:
        # npm/.cmd shims don't change when the real CLI updates, so their stat can't validate a cache
        if not binary.lower().endswith(".exe"):
            return None
        try:
            st = Path(binary).stat()
            raw = get_setting("cli_probe_cache_antigravity", "").strip()
            if not raw:
                return None
            cached = json.loads(raw)
            if (
                isinstance(cached, dict)
                and cached.get("binary") == binary
                and cached.get("size") == int(st.st_size)
                and cached.get("mtime_ns") == int(st.st_mtime_ns)
            ):
                return cached
        except Exception:
            pass
        return None

    def _write_disk_probe_cache(
        self,
        binary: str,
        *,
        version: str | None = None,
        models: list[dict[str, str]] | None = None,
    ) -> None:
        try:
            st = Path(binary).stat()
            cur = self._read_disk_probe_cache(binary) or {}
            payload = {
                "binary": binary,
                "size": int(st.st_size),
                "mtime_ns": int(st.st_mtime_ns),
                "version": version if version is not None else cur.get("version", ""),
                "models": models if models is not None else cur.get("models", []),
            }
            set_setting("cli_probe_cache_antigravity", json.dumps(payload, ensure_ascii=False))
        except Exception:
            pass

    def get_version(self, refresh: bool = False) -> str:
        binary = self.resolve_binary()
        if not binary:
            self._version_cache = None
            self._version_binary = None
            return ""
        if not refresh and self._version_cache is not None and self._version_binary == binary:
            return self._version_cache
        if not refresh:
            disk_cache = self._read_disk_probe_cache(binary)
            if disk_cache and isinstance(disk_cache.get("version"), str) and disk_cache["version"]:
                self._version_cache = disk_cache["version"]
                self._version_binary = binary
                return self._version_cache
        try:
            proc = subprocess.run(
                [binary, "--version"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=10,
                env=build_utf8_env(),
                **hidden_subprocess_kwargs(),
            )
            out = (proc.stdout or proc.stderr or "").strip()
            version = out.splitlines()[0].strip() if out else ""
            self._version_cache = version
            self._version_binary = binary
            if version:
                self._write_disk_probe_cache(binary, version=version)
            return version
        except Exception:
            return ""

    def list_models(self, refresh: bool = False) -> list[dict[str, str]]:
        binary = self.resolve_binary()
        if not binary:
            return list(AGY_FALLBACK_MODELS)

        now = time.monotonic()
        if (
            not refresh
            and self._models_cache is not None
            and self._models_binary == binary
            and (now - self._models_cached_at) < self._CACHE_TTL_SEC
        ):
            return list(self._models_cache)

        if not refresh:
            disk_cache = self._read_disk_probe_cache(binary)
            if disk_cache and isinstance(disk_cache.get("models"), list) and disk_cache["models"]:
                self._models_cache = list(disk_cache["models"])
                self._models_cached_at = now
                self._models_binary = binary
                return list(self._models_cache)

        try:
            proc = subprocess.run(
                [binary, "models"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=20,
                env=build_utf8_env(),
                **hidden_subprocess_kwargs(),
            )
            parsed: list[dict[str, str]] = []
            seen: set[str] = set()
            if proc.returncode == 0 and proc.stdout:
                for raw_line in proc.stdout.splitlines():
                    line = raw_line.strip()
                    if not line or line.startswith("#"):
                        continue
                    if "\t" in line:
                        slug, display = line.split("\t", 1)
                    else:
                        parts = line.split(None, 1)
                        slug = parts[0]
                        display = parts[1] if len(parts) > 1 else slug
                    slug = slug.strip()
                    display = display.strip() or slug
                    if slug and slug not in seen:
                        seen.add(slug)
                        parsed.append({"id": slug, "display_name": display})
            if parsed:
                self._models_cache = parsed
                self._models_cached_at = now
                self._models_binary = binary
                self._write_disk_probe_cache(binary, models=parsed)
                return list(parsed)
        except Exception:
            pass

        return list(AGY_FALLBACK_MODELS)

    def _run_agy(
        self,
        binary: str,
        prompt: str,
        model_id: str,
        output_format: str,
        json_schema_path: Path | None,
        timeout_sec: int,
    ) -> subprocess.CompletedProcess[str]:
        sandbox_cwd = DATA_DIR / "sandbox_cwd"
        sandbox_cwd.mkdir(parents=True, exist_ok=True)

        base_cmd = [
            binary,
            "--model",
            model_id,
            "--output-format",
            output_format,
            "--disable-slash-commands",
        ]
        if json_schema_path is not None:
            base_cmd.extend(["--json-schema", str(json_schema_path)])

        cmd = _fit_prompt_to_cmdline(base_cmd, prompt)

        return run_tracked(
            cmd,
            cwd=str(sandbox_cwd),
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_sec,
            env=build_utf8_env(),
            **hidden_subprocess_kwargs(),
        )

    def _parse_json_stdout(
        self, stdout: str
    ) -> tuple[str, dict[str, Any] | None, tuple[int, int, int, bool], str | None]:
        raw = stdout.strip()
        if not raw:
            return ("", None, (0, 0, 0, False), None)
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError:
            structured = extract_json_object(raw)
            return (raw, structured, (0, 0, 0, False), None)

        if isinstance(payload, dict):
            err_msg = _extract_error_from_obj(payload)
            if err_msg:
                return ("", None, extract_usage_tokens(payload), err_msg)

            usage = extract_usage_tokens(payload)
            text = ""
            for key in ("result", "response", "text", "content", "output", "message"):
                val = payload.get(key)
                if isinstance(val, str) and val.strip():
                    text = val
                    break
                if isinstance(val, dict):
                    for subkey in ("text", "content"):
                        subval = val.get(subkey)
                        if isinstance(subval, str) and subval.strip():
                            text = subval
                            break
                    if text:
                        break
            structured = payload.get("structured_output")
            if not isinstance(structured, dict):
                structured = extract_json_object(text) if text else None
            if structured is None and not text:
                if not any(k in payload for k in ("result", "response", "error", "usage", "type", "status")):
                    structured = payload
                    text = json.dumps(payload, ensure_ascii=False)
            return (text or raw, structured, usage, None)

        return (raw, None, (0, 0, 0, False), None)

    def _parse_stream_json_stdout(
        self, stdout: str
    ) -> tuple[str, dict[str, Any] | None, tuple[int, int, int, bool], str | None]:
        chunks: list[str] = []
        final_text = ""
        usage = (0, 0, 0, False)
        structured: dict[str, Any] | None = None
        stream_error: str | None = None

        for raw_line in stdout.splitlines():
            line = raw_line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not isinstance(obj, dict):
                continue

            u = extract_usage_tokens(obj)
            if u[3]:
                usage = u

            err_msg = _extract_error_from_obj(obj)
            if err_msg:
                stream_error = err_msg

            if isinstance(obj.get("structured_output"), dict):
                structured = obj["structured_output"]

            evt_type = str(obj.get("type") or "").lower()
            if evt_type in ("result", "final", "done"):
                for k in ("result", "text", "content", "response"):
                    if isinstance(obj.get(k), str) and obj[k].strip():
                        final_text = obj[k]
                        break
            elif evt_type in ("assistant", "message", "text", "delta", "content_block_delta"):
                for k in ("text", "delta", "content"):
                    val = obj.get(k)
                    if isinstance(val, str):
                        chunks.append(val)
                    elif isinstance(val, dict) and isinstance(val.get("text"), str):
                        chunks.append(val["text"])
                msg = obj.get("message")
                if isinstance(msg, dict):
                    content = msg.get("content")
                    if isinstance(content, str):
                        chunks.append(content)
                    elif isinstance(content, list):
                        for block in content:
                            if isinstance(block, dict) and isinstance(block.get("text"), str):
                                chunks.append(block["text"])

        if stream_error and not final_text and not chunks and structured is None:
            return ("", None, usage, stream_error)

        text = final_text or "".join(chunks).strip()
        if structured is None and text:
            structured = extract_json_object(text)
        return (text, structured, usage, stream_error if not text and structured is None else None)

    async def invoke(
        self,
        prompt: str,
        model_id: str,
        json_schema_path: Path | None = None,
        timeout_sec: int = 180,
    ) -> CLIInvocationResult:
        binary = self.resolve_binary()
        if not binary:
            return CLIInvocationResult(
                ok=False,
                text="",
                error="Antigravity CLI (agy) binary not found. Set agy_binary_path in Settings.",
            )

        started = time.perf_counter()
        try:
            proc = await asyncio.to_thread(
                self._run_agy,
                binary,
                prompt,
                model_id,
                "json",
                json_schema_path,
                timeout_sec,
            )
            used_stream = False
            if proc.returncode == 0 and not (proc.stdout or "").strip():
                elapsed_sec = time.perf_counter() - started
                remaining_sec = int(timeout_sec - elapsed_sec)
                if remaining_sec >= 5:
                    used_stream = True
                    proc = await asyncio.to_thread(
                        self._run_agy,
                        binary,
                        prompt,
                        model_id,
                        "stream-json",
                        json_schema_path,
                        remaining_sec,
                    )
        except subprocess.TimeoutExpired:
            elapsed_ms = int((time.perf_counter() - started) * 1000)
            return CLIInvocationResult(
                ok=False,
                text="",
                duration_ms=elapsed_ms,
                error=f"Antigravity CLI timed out after {timeout_sec}s.",
            )
        except Exception as exc:
            elapsed_ms = int((time.perf_counter() - started) * 1000)
            return CLIInvocationResult(
                ok=False,
                text="",
                duration_ms=elapsed_ms,
                error=f"Failed to invoke Antigravity CLI: {exc}",
            )

        elapsed_ms = int((time.perf_counter() - started) * 1000)
        if proc.returncode != 0:
            err_detail = (proc.stderr or proc.stdout or f"exit code {proc.returncode}").strip()
            return CLIInvocationResult(
                ok=False,
                text="",
                duration_ms=elapsed_ms,
                error=f"Antigravity CLI failed (exit {proc.returncode}): {err_detail[:500]}",
            )

        if used_stream:
            text, structured, usage, err_msg = self._parse_stream_json_stdout(proc.stdout or "")
        else:
            text, structured, usage, err_msg = self._parse_json_stdout(proc.stdout or "")

        if err_msg:
            return CLIInvocationResult(
                ok=False,
                text="",
                duration_ms=elapsed_ms,
                error=err_msg,
            )

        if not text.strip() and structured is None:
            return CLIInvocationResult(
                ok=False,
                text="",
                duration_ms=elapsed_ms,
                error="Antigravity CLI returned empty output.",
            )

        inp_tok, out_tok, tot_tok, found = usage
        estimated = not found
        if estimated:
            inp_tok = estimate_tokens(prompt)
            out_tok = estimate_tokens(text)
            tot_tok = inp_tok + out_tok

        return CLIInvocationResult(
            ok=True,
            text=text.strip(),
            structured=structured,
            input_tokens=inp_tok,
            output_tokens=out_tok,
            total_tokens=tot_tok,
            estimated=estimated,
            duration_ms=elapsed_ms,
            error="",
        )
