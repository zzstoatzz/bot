"""Shared goals with scheduled retirement of expired outcomes."""

from typing import Annotated, Literal

from pydantic import Field
from pydantic_ai import RunContext

from bot.config import settings
from bot.core import goals
from bot.core.atproto_client import bot_client
from bot.core.override import get_override, refusal_text
from bot.core.self_state import format_goals_block, invalidate_state_cache
from bot.tools._helpers import PhiDeps, _is_owner

FIELD_CAPS = goals.FIELD_CAPS


def register(agent):
    @agent.tool
    async def list_goals(ctx: RunContext[PhiDeps]) -> str:
        """Read full goal records including saved progress for paused work.

        Use the rkey when proposing an update to an existing goal."""
        try:
            items = await goals.list_goals(bot_client)
        except Exception:
            return "Goal records unavailable."
        return format_goals_block(items, include_paused_progress=True) or "no goals set"

    @agent.tool
    async def propose_goal_change(
        ctx: RunContext[PhiDeps],
        title: Annotated[
            str,
            Field(description="Short title for this outcome or practice."),
        ] = "",
        description: Annotated[
            str,
            Field(description=("Describe the work, scope, and completion criteria.")),
        ] = "",
        metabolism: Annotated[
            str,
            Field(
                description=(
                    "Working plan. What triggers the work, what to do, and where "
                    "to check the outcome. Include any recurring steps here."
                )
            ),
        ] = "",
        kind: Annotated[
            Literal["goal", "practice"],
            Field(description=("'goal' has a finish line. 'practice' recurs.")),
        ] = "goal",
        cadence: Annotated[
            Literal["event", "daily", "weekly"],
            Field(
                description="When to revisit the plan. Event means wait for its stated trigger."
            ),
        ] = "event",
        next_review_at: Annotated[
            str,
            Field(
                description="First due time (ISO timestamp with timezone) for daily or weekly reviews. Omit for event."
            ),
        ] = "",
        expires_at: Annotated[
            str,
            Field(
                description="End of a finite goal’s time window (ISO with timezone). Separate from reviews. Omit for no deadline, including on scope replacement."
            ),
        ] = "",
        proposed_by: Annotated[
            Literal["phi", "operator", ""],
            Field(description="Original proposer on creation only. Omit if unknown."),
        ] = "",
        complete: Annotated[
            bool,
            Field(
                description="Close a fulfilled finite goal by key with explicit operator approval."
            ),
        ] = False,
        rkey: Annotated[
            str | None,
            Field(
                description=(
                    "Existing goal's rkey to update in place. Omit to create "
                    "a new goal. Get rkeys from list_goals."
                )
            ),
        ] = None,
        retire: Annotated[
            bool,
            Field(description="Retire an existing goal by rkey, keeping its record."),
        ] = False,
    ) -> str:
        """During a cycle or reflection, retire expired goals yourself after recording the result.
        All other changes require specific operator approval.
        Create or revise scope with title, description, metabolism and kind.
        Closing takes only rkey and either retire=true or complete=true."""
        autonomous = not _is_owner(ctx)
        if autonomous and not (ctx.deps.goal_review and retire and not complete):
            return (
                f"only @{settings.owner_handle} can authorize this change outside scheduled expiry — "
                "ask privately with report_operator (note: key) for this specific change"
            )
        override = await get_override()
        if override["active"]:
            return refusal_text(override)
        try:
            uri = await goals.upsert_goal(
                bot_client,
                rkey,
                title,
                description,
                metabolism,
                kind,
                retire=retire,
                complete=complete,
                cadence=cadence,
                next_review_at=next_review_at,
                proposed_by=proposed_by,
                expires_at=expires_at,
                autonomous=autonomous,
            )
            invalidate_state_cache()
            if complete:
                return f"goal completed ({uri})"
            if retire:
                return f"goal retired ({uri})"
            verb = "updated" if rkey else "added"
            return f"goal {verb}: '{title}' ({uri})"
        except Exception as e:
            verb = "retire" if retire else "update" if rkey else "add"
            return f"failed to {verb} goal: {e}"

    @agent.tool
    async def update_goal_progress(
        ctx: RunContext[PhiDeps],
        rkey: Annotated[
            str,
            Field(
                description=(
                    "rkey of the goal/practice to update — from list_goals or "
                    "the [GOALS] block."
                )
            ),
        ],
        current_state: Annotated[
            str,
            Field(description="where this goal actually stands right now, plainly."),
        ],
        next_step: Annotated[
            str,
            Field(description="the one concrete thing you could do next toward it."),
        ],
        last_step: Annotated[
            str,
            Field(
                description=(
                    "what you most recently did for this. repeat the prior "
                    "value if nothing new happened."
                )
            ),
        ],
        activity_at: Annotated[
            str,
            Field(
                description="Actual time of the last_step work (ISO timestamp with timezone). Omit for bookkeeping so previous work stays dated correctly."
            ),
        ] = "",
        reviewed: Annotated[
            bool,
            Field(
                description="True only after doing the due review, including all recurring steps. Supply activity_at. Advances one schedule past that work."
            ),
        ] = False,
        checked_at: Annotated[
            str,
            Field(
                description="Time of the latest paused return check, including timezone. Supply check_result too. A check alone is not activity."
            ),
        ] = "",
        check_result: Annotated[
            str,
            Field(
                description="Observed result of testing the pause condition at checked_at.",
                max_length=250,
            ),
        ] = "",
        blocked_by: Annotated[
            str | None,
            Field(
                description="Name the stable condition for resuming. Put observations in check_result. Omit to preserve. Send an empty string to resume after verifying the condition."
            ),
        ] = None,
        evidence_uri: Annotated[
            str,
            Field(
                description=(
                    "AT-URI of the source to recheck, e.g. the ticket itself when tracking a pull. Omit to keep the saved reference."
                )
            ),
        ] = "",
        progress_signal: Annotated[
            str | None,
            Field(
                description=(
                    "Optional: revise the progress measure and its current "
                    "value, supported by evidence. No operator approval needed."
                )
            ),
        ] = None,
    ) -> str:
        """Progress within approved scope, including pauses and resumptions.
        Public record. Private reasoning belongs in the notebook."""
        over = [
            f"{name} is {len(value)} chars (max {cap})"
            for name, value, cap in (
                ("current_state", current_state, FIELD_CAPS["current_state"]),
                ("next_step", next_step, FIELD_CAPS["next_step"]),
                ("last_step", last_step, FIELD_CAPS["last_step"]),
                (
                    "progress_signal",
                    progress_signal or "",
                    FIELD_CAPS["progress_signal"],
                ),
            )
            if len(value) > cap
        ]
        if over:
            return (
                "not written — compress first: "
                + "; ".join(over)
                + ". state the conclusion in a sentence or two; put the "
                "reasoning in a greengale report or a memory and point to it."
            )
        override = await get_override()
        if override["active"]:
            return refusal_text(override)
        try:
            evid = [evidence_uri] if evidence_uri else None
            uri = await goals.update_goal_progress(
                bot_client,
                rkey,
                current_state,
                next_step,
                last_step,
                blocked_by=blocked_by,
                evidence_uris=evid,
                progress_signal=progress_signal,
                activity_at=activity_at,
                reviewed=reviewed,
                checked_at=checked_at,
                check_result=check_result,
            )
            if uri is None:
                return f"unchanged — {rkey} already holds this progress."
            invalidate_state_cache()
            return f"progress updated for {rkey} ({uri})"
        except Exception as e:
            return f"failed to update progress: {e}"
