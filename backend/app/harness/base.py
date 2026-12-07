"""Base types and parsing helpers for CLI model adapters."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

from pydantic import BaseModel


class CLIInvocationResult(BaseModel):
    """Normalized result returned by any CLI adapter invocation."""

    ok: bool
    text: str
    structured: dict[str, Any] | None = None
    input_tokens: int = 0
    output_tokens: int = 0
    total_tokens: int = 0
    estimated: bool = False
    duration_ms: int = 0
    error: str = ""


def build_utf8_env() -> dict[str, str]:
    """Return a copy of os.environ hardened for UTF-8 CLI subprocesses on Windows."""
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    if sys.platform != "win32":
        # v6 mac: GUI apps get launchd's bare PATH; add Homebrew/npm/nvm dirs so `#!/usr/bin/env node` CLIs run
        try:
            from app.platform.cli_paths import augmented_path

            env["PATH"] = augmented_path(env.get("PATH", ""))
        except Exception:
            pass
    return env


def hidden_subprocess_kwargs(*, has_input: bool = False) -> dict[str, Any]:
    """Return Windows subprocess kwargs that suppress console/Terminal pop-ups."""
    kwargs: dict[str, Any] = {}
    if not has_input:
        kwargs["stdin"] = subprocess.DEVNULL
    if sys.platform != "win32":
        return kwargs
    startupinfo = subprocess.STARTUPINFO()
    startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startupinfo.wShowWindow = subprocess.SW_HIDE
    kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
    kwargs["startupinfo"] = startupinfo
    return kwargs


def estimate_tokens(text: str) -> int:
    """Fallback token estimator (~4 chars per token)."""
    if not text:
        return 0
    return max(1, len(text) // 4)


def strip_markdown_fences(text: str) -> str:
    """Remove surrounding ```json ... ``` or ``` ... ``` markdown code fences."""
    cleaned = text.strip()
    fence_match = re.match(r"^```(?:json)?\s*\r?\n?(.*?)\r?\n?```\s*$", cleaned, flags=re.DOTALL | re.IGNORECASE)
    if fence_match:
        return fence_match.group(1).strip()
    return cleaned


def extract_json_object(text: str) -> dict[str, Any] | None:
    """Safely extract a JSON object (dict) from model text output using raw_decode."""
    if not text or not text.strip():
        return None
    cleaned = strip_markdown_fences(text)
    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    decoder = json.JSONDecoder()
    idx = 0
    while True:
        start = cleaned.find("{", idx)
        if start == -1:
            break
        try:
            obj, _end = decoder.raw_decode(cleaned, start)
            if isinstance(obj, dict):
                return obj
        except json.JSONDecodeError:
            pass
        idx = start + 1
    return None


def extract_usage_tokens(payload: Any) -> tuple[int, int, int, bool]:
    """Extract (input_tokens, output_tokens, total_tokens, found) from a CLI JSON payload."""
    if not isinstance(payload, dict):
        return (0, 0, 0, False)

    candidates: list[dict[str, Any]] = [payload]
    for key in ("usage", "token_usage", "tokens", "stats", "metadata"):
        sub = payload.get(key)
        if isinstance(sub, dict):
            candidates.append(sub)
            for nested_key in ("usage", "tokens", "models"):
                nested = sub.get(nested_key)
                if isinstance(nested, dict):
                    candidates.append(nested)

    for obj in candidates:
        inp = (
            obj.get("input_tokens")
            or obj.get("prompt_tokens")
            or obj.get("inputTokens")
            or obj.get("promptTokenCount")
            or 0
        )
        out = (
            obj.get("output_tokens")
            or obj.get("completion_tokens")
            or obj.get("outputTokens")
            or obj.get("candidatesTokenCount")
            or 0
        )
        tot = (
            obj.get("total_tokens")
            or obj.get("totalTokens")
            or obj.get("totalTokenCount")
            or 0
        )
        # Include cache tokens if present (Claude Code often reports cache_read_input_tokens)
        cache_read = obj.get("cache_read_input_tokens") or 0
        cache_create = obj.get("cache_creation_input_tokens") or 0
        try:
            inp_i = int(inp) + int(cache_read) + int(cache_create)
            out_i = int(out)
            tot_i = max(int(tot), inp_i + out_i)
        except (TypeError, ValueError):
            continue
        if tot_i > 0 or inp_i > 0 or out_i > 0:
            return (inp_i, out_i, tot_i, True)

    return (0, 0, 0, False)


class BaseCLIAdapter(ABC):
    """Abstract interface for a local AI CLI provider."""

    provider_name: str = ""

    @abstractmethod
    def resolve_binary(self) -> str | None:
        """Locate the CLI binary on disk."""

    @abstractmethod
    def get_version(self, refresh: bool = False) -> str:
        """Return CLI version string, or empty string if unavailable."""

    @abstractmethod
    def list_models(self, refresh: bool = False) -> list[dict[str, str]]:
        """Return available models as [{'id': ..., 'display_name': ...}]."""

    def get_status(self, refresh: bool = False) -> dict[str, Any]:
        """Return health/status dictionary matching /api/harness/status."""
        binary = self.resolve_binary()
        if not binary:
            return {
                "provider": self.provider_name,
                "installed": False,
                "binary_path": "",
                "version": "",
                "models": self.list_models(refresh=False),
                "error": f"{self.provider_name} CLI binary not found on PATH or in settings.",
            }
        version = self.get_version(refresh=refresh)
        models = self.list_models(refresh=refresh)
        return {
            "provider": self.provider_name,
            "installed": True,
            "binary_path": binary,
            "version": version,
            "models": models,
            "error": "",
        }

    @abstractmethod
    async def invoke(
        self,
        prompt: str,
        model_id: str,
        json_schema_path: Path | None = None,
        timeout_sec: int = 180,
    ) -> CLIInvocationResult:
        """Execute a prompt against the CLI and return a normalized result."""
