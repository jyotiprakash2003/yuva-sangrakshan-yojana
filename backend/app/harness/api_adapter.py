"""Direct HTTPS BYOK API adapters (Gemini, OpenAI-compatible, Anthropic) for Desktop Edition."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import httpx

from app.harness.base import BaseCLIAdapter, CLIInvocationResult, estimate_tokens, extract_json_object
from app.harness.secrets_store import get_secret_value

API_PRESET_MODELS: dict[str, list[dict[str, str]]] = {
    "gemini_api": [
        {"id": "gemini-2.5-flash", "display_name": "Gemini 2.5 Flash"},
        {"id": "gemini-2.5-pro", "display_name": "Gemini 2.5 Pro"},
        {"id": "gemini-2.0-flash", "display_name": "Gemini 2.0 Flash"},
    ],
    "openai_api": [
        {"id": "gpt-4o-mini", "display_name": "GPT-4o mini"},
        {"id": "gpt-4o", "display_name": "GPT-4o"},
        {"id": "o4-mini", "display_name": "o4-mini"},
    ],
    "anthropic_api": [
        {"id": "claude-sonnet-4-5", "display_name": "Claude Sonnet 4.5"},
        {"id": "claude-haiku-4-5", "display_name": "Claude Haiku 4.5"},
    ],
}


def _strip_gemini_unsupported_schema_keys(node: Any) -> Any:
    """Recursively clean JSON Schema so Gemini REST responseSchema accepts it."""
    if isinstance(node, list):
        return [_strip_gemini_unsupported_schema_keys(x) for x in node]
    if not isinstance(node, dict):
        return node
    out: dict[str, Any] = {}
    for k, v in node.items():
        if k in ("$schema", "title", "additionalProperties"):
            continue
        if k == "type" and isinstance(v, list):
            non_null = [t for t in v if t != "null"]
            out["type"] = non_null[0] if non_null else "string"
            if "null" in v:
                out["nullable"] = True
            continue
        out[k] = _strip_gemini_unsupported_schema_keys(v)
    return out


def is_local_base_url(url: str | None) -> bool:
    """v6 India: True for loopback / private-LAN / .local hosts (Ollama, LM Studio, llama.cpp server)."""
    import ipaddress
    from urllib.parse import urlparse

    if not url:
        return False
    try:
        host = (urlparse(url.strip()).hostname or "").lower().strip(".")
    except Exception:
        return False
    if not host:
        return False
    if host in ("localhost", "host.docker.internal") or host.endswith(".local") or host.endswith(".localhost"):
        return True
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return False
    return ip.is_loopback or ip.is_private or ip.is_link_local


class DirectAPIAdapter(BaseCLIAdapter):
    """BYOK HTTPS API adapter implementing BaseCLIAdapter."""

    def __init__(self, provider_name: str) -> None:
        if provider_name not in API_PRESET_MODELS:
            raise ValueError(f"Unsupported API provider: {provider_name}")
        self.provider_name = provider_name

    def _secret_key_name(self) -> str:
        return {
            "gemini_api": "gemini_api_key",
            "openai_api": "openai_api_key",
            "anthropic_api": "anthropic_api_key",
        }[self.provider_name]

    def resolve_binary(self) -> str | None:
        key = get_secret_value(self._secret_key_name())
        if key:
            return f"dpapi://{self._secret_key_name()}"
        # v6 India: a local OpenAI-compatible server (Ollama / LM Studio) needs no API key
        if self.provider_name == "openai_api" and is_local_base_url(get_secret_value("openai_base_url")):
            return "local://openai-compatible"
        return None

    def get_version(self) -> str:
        return "HTTPS BYOK" if self.resolve_binary() else ""

    def list_models(self, refresh: bool = False) -> list[dict[str, str]]:
        return list(API_PRESET_MODELS[self.provider_name])

    def get_status(self, refresh: bool = False) -> dict[str, Any]:
        resolved = self.resolve_binary()
        configured = resolved is not None
        is_local = resolved == "local://openai-compatible"  # v6 India: Ollama / LM Studio without a key
        return {
            "provider": self.provider_name,
            "installed": configured,
            "binary_path": ("Local OpenAI-compatible server" if is_local else "Encrypted Windows DPAPI Key") if configured else "",
            "version": ("Local server (no key needed)" if is_local else "BYOK Key Saved") if configured else "",
            "models": self.list_models(refresh=refresh),
            "error": "" if configured else f"Add your {self.provider_name.replace('_', ' ').title()} key in Settings to enable.",
        }

    async def invoke(
        self,
        prompt: str,
        model_id: str,
        json_schema_path: Path | None = None,
        timeout_sec: int = 180,
    ) -> CLIInvocationResult:
        api_key = get_secret_value(self._secret_key_name())
        if not api_key and self.provider_name == "openai_api" and is_local_base_url(get_secret_value("openai_base_url")):
            api_key = "ollama"  # v6 India: local servers ignore the key, but the header must be present
        if not api_key:
            return CLIInvocationResult(
                ok=False,
                text="",
                error=f"No API key saved for {self.provider_name}. Add it under Settings -> AI API Keys.",
            )

        schema_obj: dict[str, Any] | None = None
        if json_schema_path is not None and json_schema_path.is_file():
            schema_obj = json.loads(json_schema_path.read_text(encoding="utf-8"))

        started = time.perf_counter()
        try:
            async with httpx.AsyncClient(timeout=float(timeout_sec)) as client:
                if self.provider_name == "gemini_api":
                    return await self._invoke_gemini(client, api_key, prompt, model_id, schema_obj, started)
                if self.provider_name == "openai_api":
                    return await self._invoke_openai(client, api_key, prompt, model_id, schema_obj, started)
                return await self._invoke_anthropic(client, api_key, prompt, model_id, schema_obj, started)
        except httpx.TimeoutException:
            return CLIInvocationResult(
                ok=False,
                text="",
                duration_ms=int((time.perf_counter() - started) * 1000),
                error=f"{self.provider_name} timed out after {timeout_sec}s.",
            )
        except Exception as exc:
            return CLIInvocationResult(
                ok=False,
                text="",
                duration_ms=int((time.perf_counter() - started) * 1000),
                error=f"{self.provider_name} request failed: {exc}",
            )

    async def _invoke_gemini(
        self,
        client: httpx.AsyncClient,
        api_key: str,
        prompt: str,
        model_id: str,
        schema_obj: dict[str, Any] | None,
        started: float,
    ) -> CLIInvocationResult:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_id}:generateContent"
        gen_cfg: dict[str, Any] = {"temperature": 0.2}
        if schema_obj is not None:
            gen_cfg["responseMimeType"] = "application/json"
            gen_cfg["responseSchema"] = _strip_gemini_unsupported_schema_keys(schema_obj)

        resp = await client.post(
            url,
            headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
            json={
                "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                "generationConfig": gen_cfg,
            },
        )
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        if resp.status_code >= 400:
            return CLIInvocationResult(
                ok=False,
                text="",
                duration_ms=elapsed_ms,
                error=f"Gemini API HTTP {resp.status_code}: {resp.text[:400]}",
            )
        data = resp.json()
        candidates = data.get("candidates") or []
        parts = ((candidates[0].get("content") or {}).get("parts") or []) if candidates else []
        text = "".join(str(p.get("text") or "") for p in parts if isinstance(p, dict)).strip()
        if not text:
            return CLIInvocationResult(
                ok=False,
                text="",
                duration_ms=elapsed_ms,
                error="Gemini API returned an empty response.",
            )
        usage = data.get("usageMetadata") or {}
        inp = int(usage.get("promptTokenCount") or 0)
        out = int(usage.get("candidatesTokenCount") or 0)
        tot = int(usage.get("totalTokenCount") or (inp + out))
        est = tot == 0
        if est:
            inp = estimate_tokens(prompt)
            out = estimate_tokens(text)
            tot = inp + out
        structured = extract_json_object(text) if schema_obj is not None else extract_json_object(text)
        return CLIInvocationResult(
            ok=True,
            text=text,
            structured=structured,
            input_tokens=inp,
            output_tokens=out,
            total_tokens=tot,
            estimated=est,
            duration_ms=elapsed_ms,
        )

    async def _invoke_openai(
        self,
        client: httpx.AsyncClient,
        api_key: str,
        prompt: str,
        model_id: str,
        schema_obj: dict[str, Any] | None,
        started: float,
    ) -> CLIInvocationResult:
        base_url = (get_secret_value("openai_base_url") or "https://api.openai.com/v1").rstrip("/")
        url = f"{base_url}/chat/completions"
        final_prompt = prompt
        body: dict[str, Any] = {
            "model": model_id,
            "messages": [{"role": "user", "content": final_prompt}],
            "temperature": 0.2,
        }
        if schema_obj is not None:
            clean_schema = dict(schema_obj)
            clean_schema.pop("$schema", None)
            body["response_format"] = {
                "type": "json_schema",
                "json_schema": {
                    "name": str(clean_schema.get("title") or "ysy_response"),
                    "strict": False,
                    "schema": clean_schema,
                },
            }

        resp = await client.post(
            url,
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json=body,
        )
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        if resp.status_code >= 400:
            return CLIInvocationResult(
                ok=False,
                text="",
                duration_ms=elapsed_ms,
                error=f"OpenAI-compatible API HTTP {resp.status_code}: {resp.text[:400]}",
            )
        data = resp.json()
        choices = data.get("choices") or []
        text = str(((choices[0].get("message") or {}).get("content") or "") if choices else "").strip()
        if not text:
            return CLIInvocationResult(
                ok=False,
                text="",
                duration_ms=elapsed_ms,
                error="OpenAI-compatible API returned an empty response.",
            )
        usage = data.get("usage") or {}
        inp = int(usage.get("prompt_tokens") or 0)
        out = int(usage.get("completion_tokens") or 0)
        tot = int(usage.get("total_tokens") or (inp + out))
        est = tot == 0
        if est:
            inp = estimate_tokens(prompt)
            out = estimate_tokens(text)
            tot = inp + out
        structured = extract_json_object(text)
        return CLIInvocationResult(
            ok=True,
            text=text,
            structured=structured,
            input_tokens=inp,
            output_tokens=out,
            total_tokens=tot,
            estimated=est,
            duration_ms=elapsed_ms,
        )

    async def _invoke_anthropic(
        self,
        client: httpx.AsyncClient,
        api_key: str,
        prompt: str,
        model_id: str,
        schema_obj: dict[str, Any] | None,
        started: float,
    ) -> CLIInvocationResult:
        url = "https://api.anthropic.com/v1/messages"
        final_prompt = prompt
        if schema_obj is not None:
            compact_schema = json.dumps(schema_obj, separators=(",", ":"))
            final_prompt = (
                f"{prompt}\n\nReturn ONLY raw valid JSON matching this JSON Schema (no markdown fences):\n{compact_schema}"
            )

        resp = await client.post(
            url,
            headers={
                "x-api-key": api_key,
                "anthropic-version": "2023-06-01",
                "Content-Type": "application/json",
            },
            json={
                "model": model_id,
                "max_tokens": 4096,
                "messages": [{"role": "user", "content": final_prompt}],
            },
        )
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        if resp.status_code >= 400:
            return CLIInvocationResult(
                ok=False,
                text="",
                duration_ms=elapsed_ms,
                error=f"Anthropic API HTTP {resp.status_code}: {resp.text[:400]}",
            )
        data = resp.json()
        blocks = data.get("content") or []
        text = "".join(
            str(b.get("text") or "") for b in blocks if isinstance(b, dict) and b.get("type") == "text"
        ).strip()
        if not text:
            return CLIInvocationResult(
                ok=False,
                text="",
                duration_ms=elapsed_ms,
                error="Anthropic API returned an empty response.",
            )
        usage = data.get("usage") or {}
        inp = int(usage.get("input_tokens") or 0)
        out = int(usage.get("output_tokens") or 0)
        tot = inp + out
        est = tot == 0
        if est:
            inp = estimate_tokens(prompt)
            out = estimate_tokens(text)
            tot = inp + out
        structured = extract_json_object(text)
        return CLIInvocationResult(
            ok=True,
            text=text,
            structured=structured,
            input_tokens=inp,
            output_tokens=out,
            total_tokens=tot,
            estimated=est,
            duration_ms=elapsed_ms,
        )
