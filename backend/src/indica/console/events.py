"""In-process publish/subscribe for pushing state changes to WebSocket clients."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from pydantic import BaseModel

from .models import Event


class EventBus:
    def __init__(self, queue_size: int = 100) -> None:
        self._subscribers: set[asyncio.Queue[Event]] = set()
        self._queue_size = queue_size

    def publish(self, type_: str, data: BaseModel | dict) -> None:
        payload = data.model_dump(mode="json", by_alias=True) if isinstance(data, BaseModel) else data
        event = Event(type=type_, data=payload)
        for queue in list(self._subscribers):
            if queue.full():
                # A slow client loses its oldest event rather than blocking everyone.
                queue.get_nowait()
            queue.put_nowait(event)

    @asynccontextmanager
    async def subscribe(self) -> AsyncIterator[asyncio.Queue[Event]]:
        queue: asyncio.Queue[Event] = asyncio.Queue(self._queue_size)
        self._subscribers.add(queue)
        try:
            yield queue
        finally:
            self._subscribers.discard(queue)
