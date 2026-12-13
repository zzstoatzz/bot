"""Operator-started studio session. No inbound events or publishing tools."""

import asyncio
import fcntl
import sys
from contextlib import contextmanager
from functools import wraps
from pathlib import Path

import httpx
from pydantic import BaseModel, Field
from pydantic_ai import Agent, Tool, UsageLimits

from bot.agent import PhiAgent
from bot.core.atproto_client import bot_client, get_identity_block
from bot.core.personality import read_personality
from bot.core.self_record import get_self_block
from bot.music import studio
from bot.services.recovery_events import available

DID = "did:plc:65sucjiel52gefhcdcypynsr"


class Shelve(BaseModel):
    """Neither take works. Leave the scores private for later."""

    reason: str = Field(min_length=1, max_length=800)


class Selection(BaseModel):
    take: str = Field(pattern="^[0-9a-f]{16}$")
    alternative: str = Field(pattern="^[0-9a-f]{16}$")
    reasoning: str = Field(max_length=1500)
    description: str = Field(max_length=500)


@contextmanager
def exclusive():
    studio.ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (studio.ROOT / "session.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


async def ready():
    async with httpx.AsyncClient(timeout=5) as http:
        status = (
            (await http.get("http://127.0.0.1:8801/health")).raise_for_status().json()
        )
    if status.get("paused") is not False or not await available():
        raise RuntimeError("Studio suspended")
    await bot_client.authenticate()
    if not bot_client.client.me or bot_client.client.me.did != DID:
        raise RuntimeError("Not Phi")


def instrument(fn):
    @wraps(fn)
    def invoke(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except (ValueError, KeyError) as error:
            return {"edit_error": str(error)[:500]}

    return Tool(invoke, sequential=True, strict=False)


async def identity(phi: PhiAgent) -> str:
    return "\n\n".join(
        [
            await read_personality(bot_client, phi.base_personality),
            await get_identity_block(),
            await get_self_block(bot_client),
        ]
    )


async def compose(request: str):
    phi = PhiAgent()
    await ready()
    guide = Path(__file__).with_name("composing.md").read_text()
    composer = Agent(
        phi.agent.model,
        name="phi-soundings",
        output_type=[Selection, Shelve],
        instructions=await identity(phi)
        + "\n"
        + guide
        + "\nWork in the private studio. Compose original material. Revise at least once. "
        "Check spacing across every section. Evaluate the whole idea before fine edits. "
        "You may shelve both if neither works. Otherwise compare the pair and propose one for human listening, "
        "an alternative, the musical reason and a short public track description. "
        "Measurements are not hearing. Do not claim listening or feedback you did not receive.",
        tools=[
            instrument(fn)
            for fn in (
                studio.sketch,
                studio.revise,
                studio.inspect_take,
                studio.inspect_spacing,
                studio.voice_lead,
                studio.probe,
                studio.compare,
            )
        ],
        retries=4,
    )
    result = await composer.run(
        studio.listener_context() + "\n\nStudio brief:\n" + request,
        usage_limits=UsageLimits(request_limit=30, tool_calls_limit=50),
    )
    selection = result.output
    await ready()
    if isinstance(selection, Shelve):
        print(selection.model_dump_json())
        return
    pair = await asyncio.to_thread(
        studio.compare, selection.alternative, selection.take
    )
    with studio.connect() as db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS selections(take TEXT PRIMARY KEY, selection TEXT)"
        )
        db.execute(
            "INSERT OR REPLACE INTO selections VALUES (?,?)",
            (selection.take, selection.model_dump_json()),
        )
    print(selection.model_dump_json())
    print(pair["local_file"])


if __name__ == "__main__":
    with exclusive():
        if sys.argv[1] == "feedback":
            studio.feedback(sys.argv[2], sys.argv[3], sys.stdin.read(1001))
        else:
            asyncio.run(compose(sys.argv[1]))
