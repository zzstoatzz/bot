from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, Mock
from zoneinfo import ZoneInfo

import pytest

from bot.agent import PhiAgent
from bot.services import notification_poller as poller
from bot.services.message_handler import MessageHandler
from bot.tools import friction

EVENING = datetime(2026, 11, 1, 21, tzinfo=ZoneInfo("America/Chicago"))
INDEX = (
    "issue | traces | last_seen | latest_trace\nreader.missing | 2 | 2026-11-01 | abc"
)


@pytest.fixture
def cycle(monkeypatch):
    phi = PhiAgent.__new__(PhiAgent)
    phi.memory = None
    phi._run_agent = AsyncMock(return_value="done")
    phi._recent_conversations_block = AsyncMock(return_value="")
    monkeypatch.setattr(
        "bot.agent.get_workflow_state_block", AsyncMock(return_value="")
    )
    monkeypatch.setattr(
        "bot.agent.get_recent_flow_mentions_block", AsyncMock(return_value="")
    )
    handler = MessageHandler.__new__(MessageHandler)
    handler.agent = phi
    clock = poller.NotificationPoller.__new__(poller.NotificationPoller)
    clock.handler = handler
    monkeypatch.setattr(poller, "bot_status", Mock())
    monkeypatch.setattr(poller, "_now_local", lambda: EVENING)
    read = AsyncMock(return_value=INDEX)
    monkeypatch.setattr(friction, "read_traces", read)
    return clock, phi, read


async def test_evening_slot_supplies_evidence_and_keeps_regular_cycle(cycle):
    clock, phi, read = cycle
    await clock._maybe_run_cycle()
    prompt = phi._run_agent.call_args.kwargs["prompt"]
    assert "active goal" in prompt
    assert INDEX in prompt
    assert "report_operator" in prompt
    sql, start, end = read.call_args.args
    assert "count(DISTINCT trace_id)" in sql
    assert "span_name = 'phi.friction'" in sql
    assert end == EVENING.astimezone(UTC)
    assert end - start == timedelta(days=7)


@pytest.mark.parametrize("hour", [3, 9, 13, None])
async def test_other_cycles_do_not_review(cycle, monkeypatch, hour):
    clock, phi, read = cycle
    if hour is None:
        await clock.handler.cycle()
    else:
        monkeypatch.setattr(poller, "_now_local", lambda: EVENING.replace(hour=hour))
        await clock._maybe_run_cycle()
    read.assert_not_awaited()
    assert "FRICTION REVIEW" not in phi._run_agent.call_args.kwargs["prompt"]


async def test_empty_and_failed_reads_are_distinct(monkeypatch):
    read = AsyncMock(side_effect=["no rows", "query failed (500): internal details"])
    monkeypatch.setattr(friction, "read_traces", read)
    assert await friction.evening_review(EVENING) == ""
    fallback = await friction.evening_review(EVENING)
    assert "unavailable" in fallback
    assert "internal details" not in fallback
