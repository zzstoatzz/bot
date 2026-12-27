"""Phi's own timing for a typeahead episode."""

import time
from typing import Annotated

from pydantic import Field
from pydantic_ai import RunContext
from pydantic_ai.tools import ToolDefinition

from bot.core import typeahead_health
from bot.tools._helpers import PhiDeps


def _prepare(
    ctx: RunContext[PhiDeps], tool_def: ToolDefinition
) -> ToolDefinition | None:
    woken_by_it = ctx.deps.event_material.startswith(typeahead_health.TITLE)
    return tool_def if woken_by_it else None


def register(agent):
    @agent.tool_plain(prepare=_prepare)
    async def look_again(
        minutes: Annotated[int, Field(ge=5, le=720, description="From now")],
    ) -> str:
        """Wake yourself once more about typeahead's searches. You are woken
        anyway when the label changes, failures double or the share that works
        halves, but failures can drag on or stop without any of those. A new time replaces the last one."""
        at = time.time() + minutes * 60
        if not typeahead_health.set_look(at):
            return "No typeahead episode is on record; nothing was set."
        return f"You'll be woken in {minutes} minutes."
