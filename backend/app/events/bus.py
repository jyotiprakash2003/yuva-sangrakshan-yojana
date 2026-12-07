"""In-process async pub/sub event bus for Server-Sent Events (SSE)."""

from __future__ import annotations

import asyncio
import json
from datetime import datetime, timezone
from typing import Any, AsyncIterator, Awaitable, Callable

MAX_SUBSCRIBERS = 64


class TooManySubscribersError(RuntimeError):
    """Raised when the maximum concurrent SSE subscriber limit is reached."""


class EventBus:
    """Thread-safe async pub/sub event bus for broadcasting live SSE updates."""

    def __init__(self, max_subscribers: int = MAX_SUBSCRIBERS) -> None:
        self._subscribers: set[asyncio.Queue[dict[str, Any] | None]] = set()
        self._loop: asyncio.AbstractEventLoop | None = None
        self._max_subscribers = max_subscribers
        self._shutting_down = False

    def set_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        """Register the main FastAPI/uvicorn event loop for thread-safe publish_sync calls."""
        self._loop = loop
        self._shutting_down = False

    def _dispatch(self, payload: dict[str, Any] | None) -> None:
        """Synchronously enqueue a payload onto all subscriber queues (must run on loop thread)."""
        dead: list[asyncio.Queue[dict[str, Any] | None]] = []
        for queue in list(self._subscribers):
            try:
                queue.put_nowait(payload)
            except asyncio.QueueFull:
                try:
                    queue.get_nowait()
                    queue.put_nowait(payload)
                except Exception:
                    dead.append(queue)
            except Exception:
                dead.append(queue)
        for q in dead:
            self._subscribers.discard(q)

    def _build_payload(self, event_type: str, data: dict[str, Any]) -> dict[str, Any]:
        return {
            "event": event_type,
            "data": json.dumps(data, ensure_ascii=False, default=str),
        }

    async def publish(self, event_type: str, data: dict[str, Any]) -> None:
        """Publish an event to all connected SSE subscribers."""
        if self._shutting_down:
            return
        if self._loop is None:
            try:
                self._loop = asyncio.get_running_loop()
            except RuntimeError:
                pass
        self._dispatch(self._build_payload(event_type, data))

    def publish_sync(self, event_type: str, data: dict[str, Any]) -> None:
        """Publish from sync threads or standalone scripts safely (no-op if no loop/subscribers)."""
        if self._shutting_down or not self._subscribers:
            return
        loop = self._loop
        if loop is None or loop.is_closed():
            return
        payload = self._build_payload(event_type, data)
        try:
            running = asyncio.get_running_loop()
            if running is loop:
                self._dispatch(payload)
                return
        except RuntimeError:
            pass
        try:
            loop.call_soon_threadsafe(self._dispatch, payload)
        except RuntimeError:
            pass

    def shutdown(self) -> None:
        """Signal all active SSE subscribers to terminate cleanly."""
        self._shutting_down = True
        loop = self._loop
        if loop is not None and not loop.is_closed():
            try:
                running = asyncio.get_running_loop()
                if running is loop:
                    self._dispatch(None)
                    return
            except RuntimeError:
                pass
            try:
                loop.call_soon_threadsafe(self._dispatch, None)
                return
            except RuntimeError:
                pass
        self._dispatch(None)

    def can_subscribe(self) -> bool:
        return not self._shutting_down and len(self._subscribers) < self._max_subscribers

    async def subscribe(
        self,
        heartbeat_interval_sec: float = 20.0,
        is_disconnected: Callable[[], Awaitable[bool]] | None = None,
    ) -> AsyncIterator[dict[str, Any]]:
        """Yield SSE event dicts for a client connection, including initial & periodic heartbeats."""
        if self._shutting_down:
            return
        if len(self._subscribers) >= self._max_subscribers:
            raise TooManySubscribersError("Maximum concurrent SSE subscribers reached.")

        try:
            self._loop = asyncio.get_running_loop()
        except RuntimeError:
            pass

        queue: asyncio.Queue[dict[str, Any] | None] = asyncio.Queue(maxsize=256)
        self._subscribers.add(queue)
        try:
            yield {
                "event": "heartbeat",
                "data": json.dumps(
                    {
                        "ts": datetime.now(timezone.utc).isoformat(),
                        "connected": True,
                    }
                ),
            }
            while not self._shutting_down:
                if is_disconnected is not None and await is_disconnected():
                    break
                try:
                    item = await asyncio.wait_for(queue.get(), timeout=heartbeat_interval_sec)
                    if item is None:
                        break
                    yield item
                except asyncio.TimeoutError:
                    if self._shutting_down:
                        break
                    if is_disconnected is not None and await is_disconnected():
                        break
                    yield {
                        "event": "heartbeat",
                        "data": json.dumps({"ts": datetime.now(timezone.utc).isoformat()}),
                    }
        finally:
            self._subscribers.discard(queue)


event_bus = EventBus()
