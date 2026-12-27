"""Typeahead outages, straight to the operator's DMs.

Typeahead decides when searches are failing and publishes it at one URL. This
polls that URL and sends fixed sentences with its numbers. No model writes,
judges or delays them: an outage must reach the operator when a model provider
is down too. Pause and operator override still hold everything back.
"""

import asyncio
import logging
import time
from typing import Literal

import httpx
from pydantic import BaseModel, Field

from bot.core import operator_reports
from bot.services.recovery_events import available

URL = "https://typeahead.waow.tech/health/search"
POLL_SECONDS = 60
SILENT_SECONDS = 300
logger = logging.getLogger("bot.typeahead-watch")


class Counts(BaseModel):
    answered: int = Field(ge=0)
    failed: int = Field(ge=0)


class SearchHealth(BaseModel):
    state: Literal["ok", "failing", "down"]
    since: int | None
    last_10_minutes: Counts
    last_hour: Counts


async def read() -> SearchHealth | None:
    """None when typeahead gave no usable answer. A 503 with a body is an answer."""
    try:
        async with httpx.AsyncClient(timeout=15) as http:
            response = await http.get(URL)
        return SearchHealth.model_validate_json(response.content)
    except (httpx.HTTPError, ValueError):
        return None


def report(health: SearchHealth) -> str:
    recent, hour = health.last_10_minutes, health.last_hour
    lead = (
        "typeahead search is down for a lot of people."
        if health.state == "down"
        else "typeahead searches are failing."
    )
    return (
        f"{lead} {recent.failed} of {recent.answered} failed in the last 10 minutes, "
        f"{hour.failed} of {hour.answered} in the last hour. {URL}"
    )


class Watch:
    def __init__(self) -> None:
        self.told: int | None = None
        self.silent_since: float | None = None
        self.told_silent = False

    async def step(self, health: SearchHealth | None, now: float) -> None:
        if health is None:
            self.silent_since = self.silent_since or now
            if self.told_silent or now - self.silent_since < SILENT_SECONDS:
                return
            if await self.send(
                f"unreachable-{int(self.silent_since)}",
                "typeahead hasn't answered its health check for 5 minutes, "
                f"so search is probably down. {URL}",
            ):
                self.told_silent = True
            return
        if self.told_silent and not await self.send(
            f"reachable-{int(now)}", "typeahead answers its health check again."
        ):
            return
        self.silent_since, self.told_silent = None, False
        if health.state != "ok" and health.since is not None:
            # the receipt ledger sends each state of an incident once
            if await self.send(f"{health.since}-{health.state}", report(health)):
                self.told = health.since
        elif self.told is not None and await self.send(
            f"{self.told}-ok", "typeahead searches work again."
        ):
            self.told = None

    async def send(self, key: str, text: str) -> bool:
        """Whether this message needs no further attempt."""
        if not await available():
            return False
        receipt = await operator_reports.send_report(f"note:typeahead-{key}", text)
        return receipt["state"] != "not-sent"


async def watch() -> None:
    state = Watch()
    while True:
        try:
            await state.step(await read(), time.time())
        except Exception as exc:
            logger.warning("Typeahead watch failed (%s)", type(exc).__name__)
        await asyncio.sleep(POLL_SECONDS)
