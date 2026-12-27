"""Observe typeahead's searches and wake Phi when it changes or when she asked.

It records what it reads and says nothing to anyone. Phi reads the record in
[TYPEAHEAD SEARCH] and decides whether the operator hears about it.
"""

import asyncio
import logging
import time

import logfire

from bot.core import typeahead_health as health
from bot.services.recovery_events import available

POLL_SECONDS = 60
MISSES = 5
"""One failed read is the network; five minutes of them is an observation."""
RETRY_SECONDS = 300
logger = logging.getLogger("bot.typeahead-watch")


class Watch:
    def __init__(self, agent) -> None:
        self.agent = agent
        self.misses = 0
        self.server_due = 0.0
        self.wake_due = 0.0
        self.run: asyncio.Task | None = None

    async def step(self, now: float) -> None:
        reading = await health.read_health()
        self.misses = 0 if reading else self.misses + 1
        if reading is None and self.misses < MISSES:
            return
        state = reading.state if reading else "no answer"
        if now >= self.server_due or (state != "ok" and now >= self.server_due - 3000):
            health.record_server(await health.read_server(), now)
            self.server_due = now + 3600
        health.record(state, reading, now)
        change = health.unseen(now)
        if (
            change
            and now >= self.wake_due
            and (self.run is None or self.run.done())
            and await available()
        ):
            self.wake_due = now + RETRY_SECONDS
            self.run = asyncio.create_task(
                self.wake(now, *change), name="typeahead-wake"
            )

    async def wake(self, now: float, opened: int, before: str, after: str) -> None:
        """Only a run that finished has seen the change; a failed one is retried."""
        with logfire.span("typeahead search changed"):
            if await self.agent.process_typeahead(before, after):
                health.mark_seen(opened, after, now)


async def watch(agent) -> None:
    state = Watch(agent)
    while True:
        try:
            await state.step(time.time())
        except Exception as exc:
            logger.warning("Typeahead watch failed (%s)", type(exc).__name__)
        await asyncio.sleep(POLL_SECONDS)
