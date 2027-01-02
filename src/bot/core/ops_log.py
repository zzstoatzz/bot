"""Durable log of phi's own repo operations, tailed from jetstream.

[RECENT OPERATIONS] used to be built from ``listRecords`` — a snapshot of
surviving state. A snapshot cannot show a delete (the record is simply
absent) and shows an edit only as its final text, indistinguishable from a
fresh create. Awareness of what happened to the repo needs the repo's
event log, so this module tails jetstream (server-side filtered to phi's
DID — bandwidth is only her own events) and appends every commit op to a
JSONL file on the fly volume.

Two consumers:
- ``read_ops`` — the [RECENT OPERATIONS] block renders from this window.
- post creates are forwarded to the own-posts index (prior-coverage
  recall) via the ``on_post`` callback, so the semantic index of phi's
  own output stays live rather than daily-stale.

Ops arriving here were made by *anyone* holding credentials — this
process, phi's hosted MCP tools, or an external service. Ops performed by
this process register themselves via ``record_local_write`` so the block
can distinguish "you did this here" from "this happened to your repo";
the unattributed remainder is exactly the signal that caught nothing
before (e.g. a backend rewriting cosmik collections with no phi-side
call).
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any, TypedDict

from bot.config import settings
from bot.core.research import index_publication

logger = logging.getLogger("bot.ops_log")

RETENTION_DAYS = 14
_RECONNECT_MAX_SECONDS = 60
_SILENCE_RECONNECT_SECONDS = 600
_MAX_SILENCE_SECONDS = 3600
# collections whose record body we keep (for summaries); everything else
# logs op/nsid/rkey only, so likes on huge embeds don't bloat the file.
RECORD_KEPT_NSIDS: frozenset[str] = frozenset(
    {
        "app.bsky.feed.post",
        "io.zzstoatzz.phi.goal",
        "network.cosmik.collection",
        "network.cosmik.collectionLink",
        "network.cosmik.card",
        "network.cosmik.connection",
        "app.greengale.document",
    }
)

# (nsid, rkey) pairs written by THIS process — see record_local_write.
_local_writes: set[tuple[str, str]] = set()


class OpRow(TypedDict):
    """One repo operation as stored in the JSONL log."""

    time_us: int
    at: str  # iso timestamp derived from time_us
    op: str  # create | update | delete
    nsid: str
    rkey: str
    local: bool  # written by this process (best-effort attribution)
    record: dict[str, Any] | None
    rev: str  # the PDS commit revision; stable across jetstream instances


def record_local_write(uri: str) -> None:
    """Mark an AT-URI as written by this process, for attribution.

    Best-effort: covers writes made through BotClient (posts, likes,
    reposts, follows). Writes phi makes through hosted MCP tools arrive
    unattributed — the block renders those neutrally rather than claiming
    an actor it can't know.
    """
    parts = uri.split("/")
    if len(parts) >= 2:
        _local_writes.add((parts[-2], parts[-1]))
    else:
        logger.debug(f"could not parse uri for attribution: {uri}")


def _log_path() -> Path:
    return Path(settings.ops_log_path)


def _iso_from_us(time_us: int) -> str:
    from datetime import UTC, datetime

    return datetime.fromtimestamp(time_us / 1_000_000, tz=UTC).isoformat()


library_revision = 0

# Library writes the guard already counted when it made them. Their jetstream
# echo arrives a moment later; counting it again made the rest of a batch of
# Phi's own writes look stale and refused them (9 of 28 on 2027-01-01).
_accounted_library_writes: set[tuple[str, str]] = set()


def library_changed() -> None:
    """Invalidate local library snapshots after an observed or possible write."""
    global library_revision
    library_revision += 1


def account_library_write(nsid: str, rkey: str) -> None:
    """Note a library write whose revision bump already happened at write time."""
    if nsid and rkey:
        _accounted_library_writes.add((nsid, rkey))


def append_op(row: OpRow) -> None:
    if row["nsid"].startswith("network.cosmik."):
        key = (row["nsid"], row["rkey"])
        if key in _accounted_library_writes:
            _accounted_library_writes.discard(key)
        else:
            library_changed()
    path = _log_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, separators=(",", ":")) + "\n")


def _dedupe_key(row: dict[str, Any]) -> tuple:
    """Identity of a repo operation, independent of which jetstream
    instance delivered it. ``time_us`` is the instance's emission clock,
    so the same commit replayed after a rotation or a cursor rewind lands
    with a fresh stamp; the commit ``rev`` does not move. Rows written
    before ``rev`` was logged fall back to the record body (an identical
    body is the same write) and, for bodiless ops, to the second."""
    rev = row.get("rev")
    if rev:
        return (row.get("nsid"), row.get("rkey"), row.get("op"), rev)
    record = row.get("record")
    if record:
        return (
            row.get("nsid"),
            row.get("rkey"),
            row.get("op"),
            json.dumps(record, sort_keys=True, separators=(",", ":")),
        )
    return (
        row.get("nsid"),
        row.get("rkey"),
        row.get("op"),
        row.get("time_us", 0) // 1_000_000,
    )


def read_ops(window_hours: float = 48.0) -> list[OpRow]:
    """Ops within the wall-clock window, oldest first. Tolerates a missing
    or partially-corrupt file (a torn tail write loses one row, not the log).

    Replays are collapsed here: every reconnect rewinds the cursor, and a
    rotation to another jetstream instance re-emits the same commits under
    that instance's clock, so one write can be appended many times."""
    path = _log_path()
    if not path.exists():
        return []
    cutoff_us = int((time.time() - window_hours * 3600) * 1_000_000)
    rows: list[OpRow] = []
    seen: set[tuple] = set()
    with path.open(encoding="utf-8") as f:
        for line in f:
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            if row.get("time_us", 0) < cutoff_us:
                continue
            key = _dedupe_key(row)
            if key in seen:
                continue
            seen.add(key)
            rows.append(row)
    rows.sort(key=lambda r: r["time_us"])
    return rows


def last_cursor_us() -> int | None:
    """time_us of the newest logged op, for jetstream resume."""
    path = _log_path()
    if not path.exists():
        return None
    newest: int | None = None
    with path.open(encoding="utf-8") as f:
        for line in f:
            try:
                t = json.loads(line).get("time_us")
            except json.JSONDecodeError:
                continue
            if t and (newest is None or t > newest):
                newest = t
    return newest


def prune_log() -> None:
    """Rewrite the file keeping RETENTION_DAYS of history."""
    path = _log_path()
    if not path.exists():
        return
    cutoff_us = int((time.time() - RETENTION_DAYS * 86400) * 1_000_000)
    kept: list[str] = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            try:
                if json.loads(line).get("time_us", 0) >= cutoff_us:
                    kept.append(line)
            except json.JSONDecodeError:
                continue
    path.write_text("".join(kept), encoding="utf-8")


def event_to_row(event: dict[str, Any]) -> OpRow | None:
    """Convert one jetstream message to an OpRow. Non-commit events → None."""
    if event.get("kind") != "commit":
        return None
    commit = event.get("commit") or {}
    op = commit.get("operation", "")
    nsid = commit.get("collection", "")
    rkey = commit.get("rkey", "")
    if not (op and nsid and rkey):
        return None
    time_us = int(event.get("time_us") or 0)
    record = commit.get("record") if nsid in RECORD_KEPT_NSIDS else None
    return OpRow(
        time_us=time_us,
        at=_iso_from_us(time_us),
        op=op,
        nsid=nsid,
        rkey=rkey,
        local=(nsid, rkey) in _local_writes,
        record=record,
        rev=str(commit.get("rev") or ""),
    )


STREAM_CURSOR_FILE = Path("/data/jetstream_cursor.json")
_FIRST_RUN_REWIND_US = 60 * 60 * 1_000_000
_CURSOR_WRITE_INTERVAL_US = 2_000_000


def _stream_cursor() -> int:
    try:
        return int(json.loads(STREAM_CURSOR_FILE.read_text())["time_us"])
    except Exception:
        return 0


def _set_stream_cursor(time_us: int) -> None:
    try:
        STREAM_CURSOR_FILE.parent.mkdir(parents=True, exist_ok=True)
        STREAM_CURSOR_FILE.write_text(json.dumps({"time_us": time_us}))
    except Exception as e:
        logger.warning(f"failed to persist jetstream cursor: {e}")


def resume_cursor_us() -> int | None:
    """Resume from the saved read position without skipping unlogged operations."""
    stream = _stream_cursor()
    own = last_cursor_us()
    if stream:
        return min(stream, own) if own else stream
    if own:
        return own - _FIRST_RUN_REWIND_US
    return None


class OpsLogConsumer:
    """Follow Phi's own repository operations on Jetstream."""

    def __init__(
        self,
        did: str,
        on_post: Callable[[OpRow], Awaitable[None]] | None = None,
    ):
        self.did = did
        self.on_post = on_post
        self._task: asyncio.Task | None = None
        self._attempt = 0
        self._silence_seconds = _SILENCE_RECONNECT_SECONDS
        self._latest_rev = ""

    async def start(self) -> None:
        prune_log()
        self._task = asyncio.create_task(self._run(), name="ops-log-jetstream")

    async def stop(self) -> None:
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None

    def _endpoint(self) -> str:
        urls = settings.jetstream_urls
        return urls[self._attempt % len(urls)]

    def _url(self) -> str:
        url = f"{self._endpoint()}?wantedDids={self.did}"
        cursor = resume_cursor_us()
        if cursor:
            # rewind 5s so a crash between receive and append can't skip ops;
            # the replayed appends are collapsed by read_ops on commit rev.
            url += f"&cursor={cursor - 5_000_000}"
        return url

    async def _run(self) -> None:
        import websockets

        backoff = 1.0
        while True:
            try:
                async with websockets.connect(self._url(), max_size=2**22) as ws:
                    logger.info(
                        f"jetstream connected for {self.did} via {self._endpoint()}"
                    )
                    backoff = 1.0
                    while True:
                        try:
                            message = await asyncio.wait_for(
                                ws.recv(), timeout=self._silence_seconds
                            )
                        except TimeoutError:
                            logger.info(
                                f"jetstream silent for {self._silence_seconds}s "
                                f"on {self._endpoint()}; rotating"
                            )
                            self._silence_seconds = min(
                                self._silence_seconds * 2, _MAX_SILENCE_SECONDS
                            )
                            break
                        await self._handle(message)
            except asyncio.CancelledError:
                raise
            except Exception as e:
                logger.warning(
                    f"jetstream connection lost: {e}; retry in {backoff:.0f}s"
                )
                await asyncio.sleep(backoff)
                backoff = min(backoff * 2, _RECONNECT_MAX_SECONDS)
            self._attempt += 1

    async def _handle(self, message: str | bytes) -> None:
        try:
            event = json.loads(message)
        except json.JSONDecodeError:
            return
        if event.get("did") not in (None, self.did):
            return
        row = event_to_row(event)
        if row is None:
            self._advance_cursor(int(event.get("time_us") or 0))
            return
        append_op(row)
        index_publication(self.did, row["nsid"], row["rkey"], row["rev"], row["record"])
        self._advance_cursor(int(event.get("time_us") or 0))
        # Rotating rewinds the cursor. Replayed commits can carry new stream
        # timestamps on another instance, but retain their original repo rev.
        if row["rev"] > self._latest_rev:
            self._latest_rev = row["rev"]
            self._silence_seconds = _SILENCE_RECONNECT_SECONDS
        if (
            self.on_post is not None
            and row["nsid"] == "app.bsky.feed.post"
            and row["op"] in ("create", "update")
            and row["record"] is not None
        ):
            try:
                await self.on_post(row)
            except Exception as e:
                logger.warning(f"own-post index hook failed for {row['rkey']}: {e}")

    _last_cursor_write_us: int = 0

    def _advance_cursor(self, time_us: int) -> None:
        """Throttle writes of the saved read position."""
        if not time_us:
            return
        if time_us - self._last_cursor_write_us >= _CURSOR_WRITE_INTERVAL_US:
            _set_stream_cursor(time_us)
            self._last_cursor_write_us = time_us
