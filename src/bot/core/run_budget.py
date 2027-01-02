"""Tell a run how much of its usage limit is left before it hits the wall.

pydantic-ai ends a run that crosses `request_limit` or `tool_calls_limit` by
raising, which discards the final answer and, for scheduled runs, the closing
summary. Writes already made survive, but nothing records what the run
concluded. Phi cannot see the limit, so a broad pass keeps reading until it
is cut off. This capability sends the remaining allowance with each request
once it runs low, request-scoped so it never accumulates in the history.
"""

from dataclasses import dataclass

from pydantic_ai import RunContext
from pydantic_ai.capabilities import AbstractCapability
from pydantic_ai.messages import (
    InstructionCapabilityPart,
    OperatorSource,
    OperatorText,
)
from pydantic_ai.models import ModelRequestContext

REQUESTS_NOTICE_AT = 8
TOOL_CALLS_NOTICE_AT = 10


@dataclass(kw_only=True)
class RemainingBudget(InstructionCapabilityPart, namespace="budget"):
    pass


def remaining(ctx: RunContext) -> tuple[int | None, int | None]:
    """(model requests, tool calls) still allowed, counting the request about to be sent."""
    limits = ctx.usage_limits
    if limits is None:
        return None, None
    requests = (
        limits.request_limit - ctx.usage.requests
        if limits.request_limit is not None
        else None
    )
    calls = (
        limits.tool_calls_limit - ctx.usage.tool_calls
        if limits.tool_calls_limit is not None
        else None
    )
    return requests, calls


def notice(requests: int | None, calls: int | None) -> str | None:
    low = []
    if requests is not None and requests <= REQUESTS_NOTICE_AT:
        low.append(f"{max(requests, 0)} model requests")
    if calls is not None and calls <= TOOL_CALLS_NOTICE_AT:
        low.append(f"{max(calls, 0)} tool calls")
    if not low:
        return None
    return (
        f"{' and '.join(low)} left in this run, counting this one. A call that "
        "goes past the limit ends the run and loses your final answer. Finish "
        "the work in progress, then give your final answer."
    )


class RunBudget(AbstractCapability):
    async def before_model_request(
        self, ctx: RunContext, request_context: ModelRequestContext
    ) -> ModelRequestContext:
        if text := notice(*remaining(ctx)):
            ctx.enqueue(
                RemainingBudget(
                    content=OperatorText(text),
                    source=OperatorSource(),
                    scope="request",
                )
            )
        return request_context
