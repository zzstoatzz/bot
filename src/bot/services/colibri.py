"""Colibri group chat: messages addressed to Phi wake her in that channel.

Colibri channels live in permissioned atproto spaces, so only the Space's
members can read them. The official SDK is TypeScript; `colibri/bridge.ts`
runs it as a child process and speaks JSON lines over stdio. This module owns
that process, decides which messages wake Phi, and hands her the channel as
`InboundMessage`s with a `ChannelCapability` bound to it. It never writes to
the channel itself: every send is a tool call Phi made.

A message wakes her when it mentions her or replies to one of her messages.
Other agents post in these channels too, so wakes from bot authors are paced
per channel (see `Pace`) to keep two agents from answering each other forever.
"""

import asyncio
import contextlib
import itertools
import json
import logging
import os
import time
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path

import logfire

from bot.config import settings
from bot.core.inbound import (
    ChannelCapability,
    colibri_mention_facets,
    from_colibri,
    participant_names,
)
from bot.services import signals

logger = logging.getLogger("bot.colibri")

# The repository checkout, then the container image (see Dockerfile).
BRIDGES = (
    Path(__file__).resolve().parents[3] / "colibri" / "bridge.ts",
    Path("/app/colibri/bridge.ts"),
)
HISTORY = 20
MAX_LENGTH = 2048
HOUR = 3600.0


@dataclass
class Pace:
    """Per-channel wake budget. Bot authors get a much smaller one.

    Two agents that each answer every reply would loop until someone's credit
    runs out. A budget, not a ban: agents can still talk to Phi a few times an
    hour in each channel, and people get far more room.
    """

    bot_per_hour: int = 3
    any_per_hour: int = 12
    _wakes: dict[str, deque[tuple[float, bool]]] = field(default_factory=dict)

    def allow(self, channel: str, *, bot: bool, now: float | None = None) -> bool:
        now = time.time() if now is None else now
        wakes = self._wakes.setdefault(channel, deque())
        while wakes and now - wakes[0][0] > HOUR:
            wakes.popleft()
        if len(wakes) >= self.any_per_hour:
            return False
        if bot and sum(1 for _, was_bot in wakes if was_bot) >= self.bot_per_hour:
            return False
        wakes.append((now, bot))
        return True


def bridge_path() -> Path | None:
    return next((p for p in BRIDGES if p.exists()), None)


def addressed(event: dict, did: str) -> bool:
    """She was mentioned, or someone replied to her."""
    return did in (event.get("mentions") or []) or event.get("parent_author_did") == did


def render(messages: list[dict], trigger: str, did: str) -> str:
    """The channel as Phi reads it, oldest first, with the waking message marked."""
    lines = []
    for event in messages:
        inbound = from_colibri(event)
        if inbound is None:
            continue
        material = inbound.as_material()
        material.pop("channel", None)
        who = event.get("author_handle") or inbound.author
        if inbound.author == did:
            who += " (you)"
        elif inbound.author == settings.owner_did:
            who += " (the operator)"
        elif event.get("author_is_bot"):
            who += " (agent)"
        material["author"] = who
        if inbound.id == trigger:
            material["woke_you"] = True
        lines.append(json.dumps(material, ensure_ascii=False))
    return "\n".join(lines)


class ColibriBridge:
    """The SDK child process and the request/response pairing over its pipe."""

    def __init__(self, on_message):
        self._on_message = on_message
        self._proc: asyncio.subprocess.Process | None = None
        self._pending: dict[str, asyncio.Future] = {}
        self._ids = itertools.count(1)
        self.did = ""
        self.ready = asyncio.Event()

    async def run(self) -> None:
        """Keep the bridge running, restarting it with backoff when it exits."""
        delay = 5.0
        while True:
            started = time.monotonic()
            try:
                await self._run_once()
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("colibri bridge failed")
            self.ready.clear()
            for future in self._pending.values():
                future.cancel()
            self._pending.clear()
            if time.monotonic() - started > 300:
                delay = 5.0
            logger.warning("colibri bridge exited; restarting in %.0fs", delay)
            await asyncio.sleep(delay)
            delay = min(delay * 2, 600.0)

    async def _run_once(self) -> None:
        env = {
            **os.environ,
            "COLIBRI_IDENTIFIER": settings.bluesky_handle,
            "COLIBRI_PASSWORD": settings.bluesky_password,
            "COLIBRI_STATE": settings.colibri_state_path,
        }
        self._proc = await asyncio.create_subprocess_exec(
            "bun",
            str(bridge_path()),
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            env=env,
            limit=4 * 1024 * 1024,
        )
        stderr = asyncio.create_task(self._drain_stderr(self._proc))
        try:
            assert self._proc.stdout is not None
            async for raw in self._proc.stdout:
                try:
                    line = json.loads(raw)
                except json.JSONDecodeError:
                    continue
                self._dispatch(line)
        finally:
            stderr.cancel()
            with contextlib.suppress(ProcessLookupError):
                self._proc.kill()
            await self._proc.wait()

    async def _drain_stderr(self, proc) -> None:
        async for raw in proc.stderr:
            logger.info("bridge: %s", raw.decode("utf-8", "replace").rstrip()[:500])

    def _dispatch(self, line: dict) -> None:
        kind = line.get("type")
        if kind == "ready":
            self.did = line.get("did") or ""
            self.ready.set()
            logger.info("colibri bridge ready as %s", self.did)
        elif kind == "result":
            future = self._pending.pop(str(line.get("req")), None)
            if future and not future.done():
                future.set_result(line)
        elif kind == "message":
            self._on_message(line)

    async def call(self, op: str, timeout: float = 60.0, **params) -> dict:
        """One command; raises RuntimeError with the bridge's message on failure."""
        await asyncio.wait_for(self.ready.wait(), timeout)
        proc = self._proc
        if proc is None or proc.stdin is None:
            raise RuntimeError("colibri bridge is not running")
        req = str(next(self._ids))
        future = asyncio.get_running_loop().create_future()
        self._pending[req] = future
        proc.stdin.write((json.dumps({"req": req, "op": op, **params}) + "\n").encode())
        await proc.stdin.drain()
        try:
            result = await asyncio.wait_for(future, timeout)
        finally:
            self._pending.pop(req, None)
        if not result.get("ok"):
            raise RuntimeError(str(result.get("error") or "colibri call failed"))
        return result.get("data") or {}


class ColibriSource:
    """Decides which channel messages wake Phi and runs those wakes."""

    def __init__(self, agent, pace: Pace | None = None):
        self.agent = agent
        self.pace = pace or Pace()
        self.bridge = ColibriBridge(self._heard)
        self._locks: dict[str, asyncio.Lock] = {}
        self._tasks: set[asyncio.Task] = set()

    def _heard(self, event: dict) -> None:
        did = self.bridge.did
        if not did or event.get("author_did") == did or not addressed(event, did):
            return
        key = f"colibri:{event.get('uri')}"
        if signals.seen(key):
            return
        channel = str(event.get("channel") or "")
        if not self.pace.allow(channel, bot=bool(event.get("author_is_bot"))):
            logfire.info(
                "colibri wake over budget in {channel}",
                channel=event.get("channel_name") or channel,
                bot=bool(event.get("author_is_bot")),
            )
            signals.mark_seen(key, "colibri-paced")
            return
        task = asyncio.create_task(self._wake(event, key), name="colibri-wake")
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def _wake(self, event: dict, key: str) -> None:
        channel = str(event["channel"])
        async with self._locks.setdefault(channel, asyncio.Lock()):
            if signals.seen(key) or not await signals.available():
                return
            try:
                history = await self.bridge.call(
                    "history", channel=channel, limit=HISTORY
                )
            except Exception as exc:
                logger.warning("colibri history unavailable (%s)", exc)
                history = {
                    "channel_name": event.get("channel_name") or "",
                    "messages": [event],
                }
            messages = list(reversed(history.get("messages") or []))
            if not any(m.get("uri") == event["uri"] for m in messages):
                messages.append(event)
            name = (
                history.get("channel_name") or event.get("channel_name") or "a channel"
            )
            capability = ChannelCapability(
                surface="Colibri",
                place=f"#{name}",
                readers=channel,
                reply_to=event["uri"],
                react_targets=frozenset(m["uri"] for m in messages if m.get("uri")),
                send=self._send,
                react=self._react,
                max_length=MAX_LENGTH,
                participants=participant_names(
                    [
                        (
                            m["author_did"],
                            m.get("author_handle") or "",
                            m.get("author_name") or "",
                        )
                        for m in messages
                        if m.get("author_did") and m["author_did"] != self.bridge.did
                    ]
                ),
            )
            trigger = from_colibri(event)
            with logfire.span("colibri wake", channel=name):
                finished = await self.agent.process_channel_message(
                    material=render(messages, event["uri"], self.bridge.did),
                    trigger=trigger,
                    capability=capability,
                )
            if finished:
                signals.mark_seen(key, "colibri")

    async def _send(self, text: str, reply_to: str, participants: dict) -> dict:
        facets = colibri_mention_facets(text, participants)
        sent = await self.bridge.call(
            "send", text=text, reply_to=reply_to, facets=facets
        )
        return {**sent, "tagged": len(facets)}

    async def _react(self, message: str, emoji: str) -> None:
        await self.bridge.call("react", message=message, emoji=emoji)


_running: ColibriSource | None = None


def running() -> bool:
    return _running is not None and _running.bridge.ready.is_set()


async def join(invite: str) -> dict:
    """Accept a Colibri invite as Phi. Her new Space is watched at once."""
    if _running is None:
        raise RuntimeError("Colibri is not running")
    preview = await _running.bridge.call("preview", invite=invite)
    joined = await _running.bridge.call("join", invite=invite)
    community = preview.get("community") or {}
    return {
        "space": community.get("name") or joined.get("space"),
        "status": joined.get("status"),
        "members": community.get("memberCount"),
    }


def start_colibri(agent) -> asyncio.Task | None:
    """Run the Colibri source when enabled and the bridge script is present."""
    if not settings.colibri_enabled:
        return None
    if bridge_path() is None:
        logger.warning("colibri enabled but bridge.ts is missing")
        return None
    global _running
    source = _running = ColibriSource(agent)
    return asyncio.create_task(source.bridge.run(), name="colibri")
