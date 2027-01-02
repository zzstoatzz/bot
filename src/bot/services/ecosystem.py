"""Ecosystem signals from the Blood watcher: someone cited one of the operator's
projects. Phi reads each one and decides whether he hears about it."""

import hashlib
import re
from typing import Literal

from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from bot.services import signals

LINK = (
    r"^https://(discourse\.atmosphere\.community/t/[0-9]+/[0-9]+"
    r"|bsky\.app/profile/did:plc:[a-z2-7]{24}/post/[a-z0-9]+"
    r"|github\.com/[\w.-]+/[\w.-]+/(issues|pull)/[0-9]+"
    r"|tangled\.org/[\w.-]+/[\w.-]+/(issues|pulls)/[0-9]+)$"
)
WHY = {
    "mention": "The linked page references the project directly.",
    "proposal": "The linked page is a shared schema proposal that could affect interoperability.",
    "both": "The linked page is a schema discussion that cites the project.",
}


class Signal(BaseModel):
    model_config = ConfigDict(extra="forbid")
    project: str = Field(pattern=r"^[a-z0-9][a-z0-9.-]{0,48}$")
    link: str = Field(max_length=200)
    reason: Literal["mention", "proposal", "both"]


def material(s: Signal) -> str:
    return (
        f"Project: {s.project}\nLink: {s.link}\nWatcher's match: {WHY[s.reason]}\n"
        "The watcher matched text; it has not read the page for intent. "
        "Read it before deciding what it is."
    )


async def receive(data: object, agent) -> JSONResponse:
    try:
        s = Signal.model_validate(data)
    except ValidationError:
        return JSONResponse({"error": "bad signal"}, 422)
    if (
        not re.fullmatch(LINK, s.link, re.ASCII)
        or "/." in s.link
        or not (s.project == "plyr.fm" or s.project.endswith(".waow.tech"))
    ):
        return JSONResponse({"error": "unsupported project or link"}, 422)
    if not await signals.available():
        return JSONResponse({"state": "paused"}, 503)
    digest = hashlib.sha256(f"{s.project}:{s.link}".encode()).hexdigest()[:16]
    state = signals.offer(
        agent, key=f"note:ecosystem-{digest}", source="ecosystem", material=material(s)
    )
    return JSONResponse({"state": state}, 200 if state == "seen" else 202)
