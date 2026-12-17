"""Record workarounds alongside the calls that prompted them."""

from typing import Annotated

import logfire
from pydantic import Field
from pydantic_ai import RunContext
from pydantic_ai.tools import ToolDefinition

from bot.core.override import get_override, refusal_text
from bot.tools._helpers import PhiDeps


def _available(deps: PhiDeps) -> bool:
    return not (
        deps.private_message_context or deps.private_message_id or deps.permissioned
    )


def _prepare(
    ctx: RunContext[PhiDeps], tool_def: ToolDefinition
) -> ToolDefinition | None:
    return tool_def if _available(ctx.deps) else None


def register(agent):
    @agent.tool(prepare=_prepare)
    async def report_friction(
        ctx: RunContext[PhiDeps],
        key: Annotated[
            str,
            Field(
                description="Reusable tool and symptom, e.g. read_posts.missing_image",
                pattern=r"^[a-z][a-z0-9_.-]{0,79}$",
            ),
        ],
        obstacle: Annotated[
            str,
            Field(
                description="What you tried and what got in the way",
                max_length=400,
                pattern=r"\S",
            ),
        ],
        workaround: Annotated[
            str,
            Field(
                description="Extra steps you took and whether they worked",
                max_length=400,
                pattern=r"\S",
            ),
        ],
    ) -> str:
        """Whenever you had to work around a tool, missing context or confusing
        instructions, report it once per obstacle this run, even if you succeeded.
        Skip routine retries. Omit secrets, private details and raw payloads.
        This only annotates the trace. Use report_operator for needed intervention."""
        override = await get_override()
        if override["active"]:
            return refusal_text(override)
        if not _available(ctx.deps):
            return "No friction event in a private or permissioned run."
        logfire.info(
            "phi.friction", friction_key=key, obstacle=obstacle, workaround=workaround
        )
        return "Emitted friction event. Nobody was notified."
