"""Answer in the group channel that woke this run (Colibri today).

Both tools exist only in a channel run: `PhiDeps.channel` carries the senders
the channel's adapter bound, so Phi never picks a destination herself.
"""

from copy import deepcopy
from dataclasses import replace
from typing import Annotated

from emoji import is_emoji
from pydantic import Field
from pydantic_ai import RunContext
from pydantic_ai.tools import ToolDefinition

from bot.core.export_guard import CHANNEL_SOURCE
from bot.core.override import get_override, refusal_text
from bot.core.policy import check_action
from bot.services import colibri
from bot.tools._helpers import PhiDeps


async def _prepare_reply(
    ctx: RunContext[PhiDeps], definition: ToolDefinition
) -> ToolDefinition | None:
    return definition if ctx.deps.channel else None


async def _prepare_reaction(
    ctx: RunContext[PhiDeps], definition: ToolDefinition
) -> ToolDefinition | None:
    capability = ctx.deps.channel
    if not capability or not capability.react_targets:
        return None
    schema = deepcopy(definition.parameters_json_schema)
    schema["properties"]["message_id"]["enum"] = sorted(capability.react_targets)
    return replace(definition, parameters_json_schema=schema)


async def _prepare_join(
    ctx: RunContext[PhiDeps], definition: ToolDefinition
) -> ToolDefinition | None:
    return definition if ctx.deps.private_message_id and colibri.running() else None


async def _judged(ctx: RunContext[PhiDeps], action: str, tool: str) -> dict | None:
    """None when the action may run, else the refusal to hand back to Phi."""
    override = await get_override()
    if override["active"]:
        return {"error": refusal_text(override)}
    provenance = next(
        (p.text for p in ctx.deps.permissioned if p.source == CHANNEL_SOURCE),
        ctx.deps.event_material,
    )
    try:
        verdict = await check_action(action=action, provenance=provenance, tool=tool)
    except Exception:
        return {"error": "The policy judge is unavailable; nothing was sent."}
    if verdict["verdict"] != "allow":
        return {"error": "Withheld", "verdict": verdict}
    return None


def register(agent):
    @agent.tool(prepare=_prepare_reply)
    async def reply_channel(
        ctx: RunContext[PhiDeps],
        text: Annotated[
            str,
            Field(
                min_length=1,
                max_length=2048,
                description="Your message, threaded as a reply to the one that woke you",
            ),
        ],
    ) -> dict:
        """Reply in the channel that woke you. Every member reads it.
        @handle tags someone from the channel and notifies them.
        One reply per wake; silence is a complete answer."""
        capability = ctx.deps.channel
        if not capability:
            return {"error": "No channel woke this run."}
        if capability.replied:
            return {"error": "You already replied in this wake; do not send again."}
        if len(text) > capability.max_length:
            return {"error": f"Keep it under {capability.max_length} characters."}
        if refusal := await _judged(
            ctx,
            f"Reply in {capability.surface} {capability.place}: {text}",
            "reply_channel",
        ):
            return refusal
        capability.replied = True
        try:
            sent = await capability.send(
                text, capability.reply_to, capability.participants
            )
        except Exception as exc:
            return {"error": f"Delivery uncertain; do not resend. ({exc})"[:300]}
        return {
            "sent": True,
            "where": f"{capability.surface} {capability.place}",
            **sent,
        }

    @agent.tool(prepare=_prepare_reaction)
    async def react_channel(
        ctx: RunContext[PhiDeps],
        message_id: Annotated[
            str, Field(description="ID of a message shown in this channel")
        ],
        emoji: Annotated[
            str, Field(min_length=1, max_length=64, description="One Unicode emoji")
        ],
    ) -> dict:
        """React to a message in the channel that woke you. A reaction can be
        the whole answer."""
        capability = ctx.deps.channel
        if not capability or message_id not in capability.react_targets:
            return {"error": "Reaction unavailable for this message."}
        if not is_emoji(emoji):
            return {"error": "Choose one Unicode emoji."}
        if refusal := await _judged(
            ctx,
            f"Reaction {emoji} in {capability.surface} {capability.place} on {message_id}",
            "react_channel",
        ):
            return refusal
        try:
            await capability.react(message_id, emoji)
        except Exception as exc:
            return {"error": f"Reaction failed ({exc})"[:300]}
        return {"reacted": True}

    @agent.tool(prepare=_prepare_join)
    async def join_colibri_space(
        ctx: RunContext[PhiDeps],
        invite: Annotated[
            str,
            Field(
                min_length=4,
                max_length=300,
                description="A Colibri invite link or code the operator gave you",
            ),
        ],
    ) -> dict:
        """Join a Colibri Space from an invite in this operator conversation.
        Mentions and replies to you there will wake you."""
        override = await get_override()
        if override["active"]:
            return {"error": refusal_text(override)}
        try:
            verdict = await check_action(
                action=f"Join a Colibri Space with invite {invite}",
                provenance=ctx.deps.private_message_context,
                tool="join_colibri_space",
            )
        except Exception:
            return {"error": "The policy judge is unavailable; nothing was joined."}
        if verdict["verdict"] != "allow":
            return {"error": "Withheld", "verdict": verdict}
        try:
            return await colibri.join(invite)
        except Exception as exc:
            return {"error": f"Join failed ({exc})"[:300]}
