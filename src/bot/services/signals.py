"""Hand a watcher's observation to Phi. Nothing here writes to anyone.

Watchers notice things: a Fly incident, a failed recovery, a notification,
someone citing one of the operator's projects. What the operator hears about
it, if anything, is Phi's call, in her words, through report_operator. A
watcher that formats its own message to the operator is the shape this module
exists to prevent (see docs/patterns.md, "signals are perception").
"""

import asyncio
import logging
import time

import logfire

from bot.config import settings
from bot.core import operator_reports
from bot.core.override import get_override
from bot.status import bot_status

logger = logging.getLogger("bot.signals")
_running: dict[str, asyncio.Task] = {}


async def available() -> bool:
    return not (
        bot_status.paused or settings.voice_reset or (await get_override())["active"]
    )


_TABLE = (
    "CREATE TABLE IF NOT EXISTS signals "
    "(key TEXT PRIMARY KEY, source TEXT NOT NULL, seen REAL NOT NULL)"
)


def seen(key: str) -> bool:
    with operator_reports.connect() as db:
        db.execute(_TABLE)
        return bool(db.execute("SELECT 1 FROM signals WHERE key=?", (key,)).fetchone())


def mark_seen(key: str, source: str) -> None:
    with operator_reports.connect() as db:
        db.execute(_TABLE)
        db.execute(
            "INSERT OR IGNORE INTO signals VALUES (?,?,?)", (key, source, time.time())
        )


async def deliver(agent, *, key: str, source: str, material: str) -> bool:
    """Wake Phi once per key. True once a run has finished with this signal.

    A failed run leaves the key unseen so the watcher can offer it again.
    """
    if seen(key):
        return True
    if not await available():
        return False
    with logfire.span("signal for phi", source=source, key=key):
        if await agent.process_signal(source=source, key=key, material=material):
            mark_seen(key, source)
            return True
    logger.warning("signal run failed; %s stays unseen", key)
    return False


def offer(agent, *, key: str, source: str, material: str) -> str:
    """Start delivery in the background for request handlers. Returns its state."""
    if seen(key):
        return "seen"
    task = _running.get(key)
    if task and not task.done():
        return "running"
    task = asyncio.create_task(
        deliver(agent, key=key, source=source, material=material),
        name=f"signal:{source}",
    )
    _running[key] = task
    task.add_done_callback(lambda _: _running.pop(key, None))
    return "accepted"
