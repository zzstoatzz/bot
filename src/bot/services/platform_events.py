"""Read private alert categories through the local Zeldi tenant."""

import asyncio
import logging
from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

import logfire
from fastmcp import Client
from fastmcp.client.transports import StreamableHttpTransport
from fastmcp_events import EventsClientExtension, list_events, poll_events_mcp
from pydantic import BaseModel

from bot.agent import PhiAgent
from bot.config import settings
from bot.core import operator_reports
from bot.services.recovery_events import available

NAME = "alert.fired"


class Signal(BaseModel, extra="forbid", strict=True):
    category: Literal[
        "delivery_check",
        "fleet_unhealthy",
        "flow_failure",
        "monitor_error",
        "resource_pressure",
        "service_health",
    ]


def client(token: str):
    if not settings.platform_mcp_url or len(token) < 32:
        raise ValueError("Missing subscription credential")
    return Client(
        StreamableHttpTransport(
            str(settings.platform_mcp_url),
            headers={"Host": settings.platform_mcp_host}
            if settings.platform_mcp_host
            else None,
            auth=token,
        ),
        mode="auto",
        extensions=[EventsClientExtension()],
        timeout=10,
    )


def checkpoint() -> str | None:
    with operator_reports.connect() as db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS platform_cursor(id INTEGER PRIMARY KEY CHECK(id=1),cursor TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS platform_alerts(id TEXT PRIMARY KEY,category TEXT NOT NULL,outcome TEXT NOT NULL);
        """)
        row = db.execute("SELECT cursor FROM platform_cursor").fetchone()
        return row[0] if row else None


async def consume(phi: PhiAgent, page, cursor: str | None) -> str:
    if page.truncated or len(page.events) > 1 or not page.cursor:
        raise ValueError("Invalid Cellar page")
    if not page.events:
        if cursor is not None:
            if cursor != page.cursor:
                raise ValueError("Missing firing")
            return "empty"
        with operator_reports.connect() as db:
            db.execute(
                "INSERT OR IGNORE INTO platform_cursor VALUES(1,?)", (page.cursor,)
            )
        return "seeded"
    event = page.events[0]
    if (
        cursor is None
        or event.name != NAME
        or str(UUID(event.event_id)) != event.event_id
    ):
        raise ValueError("Unexpected firing")
    if int(page.cursor) != int(cursor) + 1:
        raise ValueError("Unexpected sequence")
    signal = Signal.model_validate(event.data)
    age = (datetime.now(UTC) - datetime.fromisoformat(event.timestamp)).total_seconds()
    if age < -30:
        raise ValueError("Future firing")
    if not await available():
        return "paused"
    with operator_reports.connect() as db:
        if not db.execute(
            "UPDATE platform_cursor SET cursor=? WHERE id=1 AND cursor=?",
            (page.cursor, cursor),
        ).rowcount:
            return "duplicate"
        if not db.execute(
            "INSERT OR IGNORE INTO platform_alerts VALUES(?,?,'reserved')",
            (event.event_id, signal.category),
        ).rowcount:
            return "duplicate"
    if age > 12 * 3600:
        result = "stale"
    else:
        try:
            async with asyncio.timeout(150):
                result = await phi.process_alerts(signal.category, private_check=True)
        except Exception:
            with operator_reports.connect() as db:
                db.execute(
                    "UPDATE platform_alerts SET outcome='failed' WHERE id=?",
                    (event.event_id,),
                )
            raise
    with operator_reports.connect() as db:
        db.execute(
            "UPDATE platform_alerts SET outcome=? WHERE id=?", (result, event.event_id)
        )
    return result


async def listen(phi: PhiAgent, token: str) -> str:
    with logfire.suppress_instrumentation():
        async with client(token) as c:
            if [(e.name, e.delivery) for e in await list_events(c)] != [
                (NAME, ["poll"])
            ]:
                raise ValueError("Unexpected Cellar feed")
            while await available():
                before = checkpoint()
                page = await poll_events_mcp(c, NAME, cursor=before, max_events=1)
                result = await consume(phi, page, before)
                if result not in {"empty", "seeded", "duplicate"}:
                    return result
                await asyncio.sleep(max(1, min(60, page.next_poll_ms / 1000)))
    return "paused"


async def watch(handler):
    if not settings.platform_mcp_enabled or not settings.platform_mcp_token:
        return
    while True:
        try:
            outcome = await listen(
                handler.agent, settings.platform_mcp_token.get_secret_value()
            )
        except Exception:
            with logfire.suppress_instrumentation():
                logging.getLogger("bot.platform").warning(
                    "Private Platform subscription unavailable"
                )
            await asyncio.sleep(30)
        else:
            if outcome == "paused":
                await asyncio.sleep(30)
