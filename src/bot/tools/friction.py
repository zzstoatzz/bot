"""Record workarounds alongside the calls that prompted them."""

import logging
from datetime import UTC, datetime, timedelta
from typing import Annotated

import logfire
from pydantic import Field
from pydantic_ai import RunContext
from pydantic_ai.tools import ToolDefinition

from bot.core.override import get_override, refusal_text
from bot.tools._helpers import PhiDeps
from bot.tools.traces import read_traces

logger = logging.getLogger(__name__)

_REVIEW_SQL = """
SELECT attributes->>'friction_key' AS issue, count(DISTINCT trace_id) AS traces,
       max(start_timestamp) AS last_seen,
       (array_agg(trace_id ORDER BY start_timestamp DESC))[1] AS latest_trace
FROM records WHERE service_name = 'phi' AND span_name = 'phi.friction'
GROUP BY attributes->>'friction_key'
HAVING max(start_timestamp) >= now() - interval '26 hours'
ORDER BY traces DESC, last_seen DESC LIMIT 30
"""


async def evening_review(slot: datetime) -> str:
    end = slot.astimezone(UTC)
    rows = await read_traces(_REVIEW_SQL, end - timedelta(days=7), end)
    if rows == "no rows":
        return ""
    if not rows.startswith("issue | traces | last_seen | latest_trace\n"):
        logger.warning("Evening friction review unavailable")
        rows = (
            "Index unavailable. Try reading phi.friction events directly. "
            "Missing data alone does not justify a DM."
        )
    return (
        "[FRICTION REVIEW] Private maintenance evidence. Up to 30 keys seen in "
        "26h with distinct trace counts over 7 days. Review even if you won't post. "
        "Use self-traces and query_traces to verify impact against the original "
        "calls and results. Reports are hypotheses. Check for fixes and prior delivery. "
        "Only for a significant unresolved blocker, risk or costly recurring detour "
        "that needs Nate's decision or intervention, use report_operator privately "
        "with a stable note:friction-<issue> key. Otherwise stay quiet about friction. "
        "Keep this out of public posts and shared memory, including your summary.\n"
        + rows
    )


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
