"""In-process publish and subscribe for server-sent events."""
from __future__ import annotations

from contextlib import contextmanager
from typing import TYPE_CHECKING, Any
import asyncio
import logging

if TYPE_CHECKING:
    from collections.abc import Generator

__all__ = ('Broadcaster',)

log = logging.getLogger(__name__)


class Broadcaster:
    """Fan out messages to every subscribed queue."""
    def __init__(self, max_queue_size: int = 256) -> None:
        """
        Initialise the broadcaster.

        Parameters
        ----------
        max_queue_size : int
            Messages buffered per subscriber before new ones are discarded for it.
        """
        # ponytail: single-process fan-out, use PostgreSQL LISTEN/NOTIFY or Redis for workers > 1.
        self._max_queue_size = max_queue_size
        self._queues: set[asyncio.Queue[tuple[str, Any]]] = set()

    @property
    def subscriber_count(self) -> int:
        """Number of active subscribers."""
        return len(self._queues)

    def publish(self, event: str, data: Any) -> None:
        """
        Send a message to every subscriber.

        Parameters
        ----------
        event : str
            Event name.
        data : Any
            JSON-serialisable payload.
        """
        for queue in self._queues:
            try:
                queue.put_nowait((event, data))
            except asyncio.QueueFull:
                log.warning('Subscriber queue is full. Discarding `%s`.', event)

    @contextmanager
    def subscribe(self) -> Generator[asyncio.Queue[tuple[str, Any]], None, None]:
        """
        Register a queue for the duration of the context.

        Yields
        ------
        asyncio.Queue[tuple[str, Any]]
            Queue receiving ``(event, data)`` tuples.
        """
        queue: asyncio.Queue[tuple[str, Any]] = asyncio.Queue(self._max_queue_size)
        self._queues.add(queue)
        try:
            yield queue
        finally:
            self._queues.discard(queue)
