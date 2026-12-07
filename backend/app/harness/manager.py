"""HarnessManager: routes agent invocations to configured CLI providers with telemetry & SSE."""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.db.database import get_agent, get_connection, get_setting, update_agent_status
from app.events.bus import event_bus
from app.harness.antigravity_adapter import AntigravityAdapter
from app.harness.api_adapter import DirectAPIAdapter
from app.harness.base import BaseCLIAdapter, CLIInvocationResult
from app.harness.claude_adapter import ClaudeCodeAdapter

logger = logging.getLogger(__name__)


def _local_midnight_utc_str() -> str:
    local_midnight = datetime.now().astimezone().replace(hour=0, minute=0, second=0, microsecond=0)
    return local_midnight.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


class HarnessManager:
    """Singleton orchestrator for CLI-based LLM invocations across agents."""

    def __init__(self) -> None:
        self._adapters: dict[str, BaseCLIAdapter] = {
            "antigravity": AntigravityAdapter(),
            "claude_code": ClaudeCodeAdapter(),
            "gemini_api": DirectAPIAdapter("gemini_api"),
            "openai_api": DirectAPIAdapter("openai_api"),
            "anthropic_api": DirectAPIAdapter("anthropic_api"),
        }
        self._active_counts: dict[str, int] = {}

    def get_adapter(self, cli_provider: str) -> BaseCLIAdapter:
        adapter = self._adapters.get(cli_provider)
        if adapter is None:
            raise ValueError(f"Unsupported cli_provider: {cli_provider}")
        return adapter

    def get_status(self, refresh: bool = False) -> dict[str, Any]:
        return {
            "antigravity": self._adapters["antigravity"].get_status(refresh=refresh),
            "claude_code": self._adapters["claude_code"].get_status(refresh=refresh),
            "gemini_api": self._adapters["gemini_api"].get_status(refresh=refresh),
            "openai_api": self._adapters["openai_api"].get_status(refresh=refresh),
            "anthropic_api": self._adapters["anthropic_api"].get_status(refresh=refresh),
        }

    def _today_tokens_for_all(self) -> int:
        today_start = _local_midnight_utc_str()
        conn = get_connection()
        try:
            row = conn.execute(
                "SELECT COALESCE(SUM(total_tokens), 0) AS s FROM agent_runs WHERE created_at >= ?",
                (today_start,),
            ).fetchone()
            return int(row["s"]) if row else 0
        finally:
            conn.close()

    def _record_agent_run(
        self,
        *,
        agent_id: str,
        cli_provider: str,
        model_id: str,
        task_label: str,
        result: CLIInvocationResult,
    ) -> None:
        status = "success" if result.ok else ("timeout" if "timed out" in result.error.lower() else "error")
        conn = get_connection()
        try:
            conn.execute(
                """
                INSERT INTO agent_runs (
                    id, agent_id, cli_provider, model_id, task_label, status,
                    input_tokens, output_tokens, total_tokens, estimated,
                    duration_ms, error_message, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now'))
                """,
                (
                    str(uuid.uuid4()),
                    agent_id,
                    cli_provider,
                    model_id,
                    task_label,
                    status,
                    int(result.input_tokens),
                    int(result.output_tokens),
                    int(result.total_tokens),
                    1 if result.estimated else 0,
                    int(result.duration_ms),
                    result.error or "",
                ),
            )
            conn.commit()
        finally:
            conn.close()

    async def _recover_from_model_error(
        self,
        agent_id: str,
        cli_provider: str,
        model_id: str,
        adapter: BaseCLIAdapter,
        prompt: str,
        json_schema_path: Path | None,
        timeout_sec: int,
        result: CLIInvocationResult,
    ) -> tuple[CLIInvocationResult, str]:
        """Model not on the user's plan -> switch once and retry. Quota used up -> explain plainly."""
        import asyncio

        from app.harness import model_selection as ms

        error = f"{result.error or ''}\n{result.text or ''}"
        if ms.is_model_unavailable_error(error):
            fallback = await asyncio.to_thread(ms.fallback_model_after_error, agent_id, cli_provider, model_id)
            if fallback:
                logger.warning("Model %s unavailable for %s; switching to %s", model_id, agent_id, fallback)
                ms._write_agent_model(agent_id, fallback)
                ms.set_model_pinned(agent_id, False)
                retry = await adapter.invoke(
                    prompt=prompt,
                    model_id=fallback,
                    json_schema_path=json_schema_path,
                    timeout_sec=timeout_sec,
                )
                return retry, fallback
        elif ms.is_quota_error(error):
            friendly = await asyncio.to_thread(ms.describe_quota_error_cached, cli_provider, result.error or "")
            result = result.model_copy(update={"error": friendly})
        return result, model_id

    async def invoke_agent(
        self,
        agent_id: str,
        prompt: str,
        task_label: str,
        json_schema_path: Path | None = None,
        timeout_sec: int | None = None,
    ) -> CLIInvocationResult:
        """Invoke an agent's configured CLI + model with guaranteed status lifecycle & telemetry."""
        agent = get_agent(agent_id)
        cli_provider = str(agent["cli_provider"])
        model_id = str(agent["model_id"])

        if timeout_sec is None:
            try:
                timeout_sec = int(get_setting("cli_timeout_sec", "180"))
            except ValueError:
                timeout_sec = 180

        self._active_counts[agent_id] = self._active_counts.get(agent_id, 0) + 1

        # Transition: sleeping -> working
        update_agent_status(
            agent_id,
            status="working",
            current_task=task_label,
            last_error="",
            touch_active=True,
        )
        await event_bus.publish(
            "agent_status",
            {
                "agent_id": agent_id,
                "status": "working",
                "current_task": task_label,
                "last_error": "",
                "cli_provider": cli_provider,
                "model_id": model_id,
            },
        )

        result = CLIInvocationResult(ok=False, text="", error="Invocation did not complete.")
        try:
            adapter = self.get_adapter(cli_provider)
            result = await adapter.invoke(
                prompt=prompt,
                model_id=model_id,
                json_schema_path=json_schema_path,
                timeout_sec=timeout_sec,
            )
            if not result.ok:
                result, model_id = await self._recover_from_model_error(
                    agent_id, cli_provider, model_id, adapter, prompt, json_schema_path, timeout_sec, result
                )
            return result
        except Exception as exc:
            result = CLIInvocationResult(
                ok=False,
                text="",
                error=f"Unexpected harness error: {exc}",
            )
            return result
        finally:
            remaining = max(0, self._active_counts.get(agent_id, 1) - 1)
            self._active_counts[agent_id] = remaining

            still_working = remaining > 0
            final_status = "working" if still_working else ("sleeping" if result.ok else "error")
            final_error = "" if result.ok else (result.error or "Unknown CLI error")

            try:
                update_agent_status(
                    agent_id,
                    status=final_status,
                    current_task=None if still_working else "",
                    last_error=final_error,
                    touch_active=True,
                )
            except Exception:
                logger.exception("Failed to update agent status in DB for %s", agent_id)

            try:
                self._record_agent_run(
                    agent_id=agent_id,
                    cli_provider=cli_provider,
                    model_id=model_id,
                    task_label=task_label,
                    result=result,
                )
            except Exception:
                logger.exception("Failed to record agent_run in DB for %s", agent_id)

            today_tokens = 0
            try:
                today_tokens = self._today_tokens_for_all()
            except Exception:
                logger.exception("Failed to compute today_tokens in DB for %s", agent_id)

            await event_bus.publish(
                "agent_status",
                {
                    "agent_id": agent_id,
                    "status": final_status,
                    "current_task": task_label if still_working else "",
                    "last_error": final_error,
                    "cli_provider": cli_provider,
                    "model_id": model_id,
                },
            )
            await event_bus.publish(
                "tokens_updated",
                {
                    "agent_id": agent_id,
                    "total_tokens": int(result.total_tokens),
                    "today_tokens": today_tokens,
                },
            )


harness_manager = HarnessManager()
