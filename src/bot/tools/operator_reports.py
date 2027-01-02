"""Report actionable incidents privately to the configured operator."""

import time
from copy import deepcopy
from dataclasses import replace
from typing import Annotated

from emoji import is_emoji
from pydantic import Field
from pydantic_ai import RunContext
from pydantic_ai.tools import ToolDefinition

from bot.core import operator_reports
from bot.core.override import get_override, refusal_text
from bot.core.policy import check_action
from bot.core.typeahead_health import KEY_PREFIX, typeahead_block
from bot.status import bot_status
from bot.tools._helpers import PhiDeps


async def _prepare_reaction(
    ctx: RunContext[PhiDeps], definition: ToolDefinition
) -> ToolDefinition | None:
    capability = ctx.deps.dm_reactions
    if not ctx.deps.private_message_id or not capability or not capability.targets:
        return None
    schema = deepcopy(definition.parameters_json_schema)
    schema["properties"]["message_id"]["enum"] = sorted(capability.targets)
    return replace(definition, parameters_json_schema=schema)


def register(agent):
    @agent.tool
    async def report_operator(
        ctx: RunContext[PhiDeps],
        incident_key: Annotated[
            str,
            Field(
                description=(
                    "Exact incident key from ALERT WATCH, or note:<slug> for "
                    "anything that has no alert (a stale doc, a blocked route)"
                )
            ),
        ],
        text: Annotated[
            str,
            Field(
                max_length=1000,
                description=(
                    "Two or three sentences: what you observed and when, and what "
                    "you need; omit to check delivery"
                ),
            ),
        ] = "",
    ) -> dict:
        """Private operator DM for a decision or intervention. One key per issue.
        Empty text → delivery state. Uncertain delivery → reconcile before retry.
        Acknowledgement does not resolve an incident or authorize action."""
        if incident_key.startswith("note:"):
            incident = {"note": incident_key}
            key = incident_key
        else:
            incident = bot_status.alert_incidents.get(incident_key)
            if not incident or incident.get("closed_ts"):
                return {
                    "error": "Incident is absent or closed; no message sent. "
                    "For something without an alert, use a note:<slug> key."
                }
            key = f"{incident_key}:{incident['opened_ts']}"
        try:
            report = await operator_reports.report_state(key)
            evidence = (
                {
                    "alert": incident.get("name"),
                    "latest_observation": incident.get("observation"),
                    "evaluated_at": incident.get("evaluation_at"),
                    "last_no_match_at": incident.get("last_no_match_at"),
                    "last_match_detail": incident.get("detail"),
                    "last_match_detail_at": incident.get("detail_at"),
                }
                if "note" not in incident
                else {"typeahead_searches": await typeahead_block()}
                if key.startswith(KEY_PREFIX)
                else {"watcher_signal": ctx.deps.event_material}
                if ctx.deps.event_material
                else {}
            )
            if text.strip() and report["state"] == "not-sent":
                override = await get_override()
                if override["active"]:
                    return {"error": refusal_text(override)}
                history = await operator_reports.recent_conversation()
                verdict = await check_action(
                    action=f"Private Bluesky DM to operator: {text}",
                    provenance=(
                        f"Operator authorized private-first incident reporting. Key: {key}. "
                        f"Alert evaluation and workload evidence: {evidence}. "
                        "No prior receipt for this key; the same work may already have been reported. "
                        f"Recent private conversation: {history}"
                    ),
                    tool="report_operator",
                )
                if verdict["verdict"] != "allow":
                    return {
                        "error": "Private report withheld",
                        "verdict": verdict,
                        **({"alert_evidence": evidence} if evidence else {}),
                    }
                report = await operator_reports.send_report(key, text)
            return {
                **report,
                **({"alert_evidence": evidence} if evidence else {}),
                "public_escalation_eligible": operator_reports.public_eligible(
                    report, time.time(), open_incident="note" not in incident
                ),
            }
        except Exception:
            return {
                "error": "Private report status unavailable or delivery uncertain. Do not resend or escalate publicly until reconciled."
            }

    @agent.tool
    async def reply_operator_dm(
        ctx: RunContext[PhiDeps],
        text: Annotated[
            str,
            Field(
                min_length=1,
                max_length=1000,
                description="Private reply to the current operator DM",
            ),
        ],
    ) -> dict:
        """Private operator conversation only. One delivery per incoming batch.
        Silence is valid. Uncertain sends are held for inspection."""
        if not ctx.deps.private_message_id:
            return {
                "error": "This tool only answers an operator DM. To reach the "
                "operator from here, use report_operator with a note:<slug> key."
            }
        override = await get_override()
        if override["active"]:
            return {"error": refusal_text(override)}
        verdict = await check_action(
            action=f"Private Bluesky reply to operator: {text}",
            provenance=ctx.deps.private_message_context,
            tool="reply_operator_dm",
        )
        if verdict["verdict"] != "allow":
            return {"error": "Private reply withheld", "verdict": verdict}
        try:
            return await operator_reports.respond(
                ctx.deps.private_message_id, text=text
            )
        except Exception:
            return {"error": "Delivery uncertain; do not resend."}

    @agent.tool(prepare=_prepare_reaction)
    async def react_operator_dm(
        ctx: RunContext[PhiDeps],
        message_id: Annotated[
            str,
            Field(description="ID of a visible operator message in this conversation"),
        ],
        emoji: Annotated[
            str, Field(min_length=1, max_length=64, description="One Unicode emoji")
        ],
    ) -> dict:
        """React privately instead of replying in text. One response per batch.
        Choose silence if a reaction could imply unwanted agreement."""
        capability = ctx.deps.dm_reactions
        if (
            not ctx.deps.private_message_id
            or not capability
            or message_id not in capability.targets
        ):
            return {"error": "Reaction unavailable for this message."}
        if not is_emoji(emoji):
            return {"error": "Choose one Unicode emoji."}
        override = await get_override()
        if override["active"]:
            return {"error": refusal_text(override)}
        verdict = await check_action(
            action=f"Private reaction {emoji} to operator message ID {message_id}",
            provenance=ctx.deps.private_message_context,
            tool="react_operator_dm",
        )
        if verdict["verdict"] != "allow":
            return {"error": "Private reaction withheld", "verdict": verdict}
        try:
            return await operator_reports.respond(
                ctx.deps.private_message_id,
                reaction=capability,
                target=message_id,
                emoji=emoji,
            )
        except Exception:
            return {"error": "Delivery uncertain; do not resend or follow with text."}
