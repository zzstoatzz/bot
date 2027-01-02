from datetime import UTC, datetime
from types import SimpleNamespace
from typing import cast
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from fastmcp import Client
from fastmcp_events.models import EventOccurrence, PollEventsResult

from bot.core import operator_reports
from bot.services import recovery_events, signals

ENDPOINT = "http://100.96.216.23:9012/phi/mcp"


class StubClient:
    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        return None


@pytest.fixture
def event(tmp_path, monkeypatch):
    monkeypatch.setattr(operator_reports, "JOURNAL", tmp_path / "report.sqlite3")
    monkeypatch.setattr(recovery_events, "available", AsyncMock(return_value=True))
    monkeypatch.setattr(signals, "available", AsyncMock(return_value=True))
    return EventOccurrence(
        name=recovery_events.EVENT_NAME,
        eventId=str(uuid4()),
        timestamp=datetime.now(UTC).isoformat(),
        data={
            "machine": "abc123",
            "attempts": 10,
            "oom_killed": False,
            "exit_code": 1,
            "failed_at": datetime.now(UTC).isoformat(),
        },
    )


def test_requires_private_transport_and_scoped_path():
    assert recovery_events.allowed_endpoint(ENDPOINT)
    assert recovery_events.allowed_endpoint("https://example.com/phi/mcp")
    assert not recovery_events.allowed_endpoint("http://example.com/phi/mcp")
    assert not recovery_events.allowed_endpoint("http://100.96.216.23:9012/mcp")
    assert not recovery_events.allowed_endpoint(
        "https://example.com/phi/mcp?token=secret"
    )


async def test_bootstrap_and_replay_give_phi_one_signal(event, monkeypatch):
    probe = AsyncMock(return_value=503)
    monkeypatch.setattr(recovery_events, "current_health", probe)
    send = AsyncMock()
    monkeypatch.setattr(operator_reports, "_send_text", send)
    agent = SimpleNamespace(process_signal=AsyncMock(return_value=True))
    key = f"note:recovery-{event.event_id}"

    async def poll(_, name, *, cursor, max_events):
        assert name == recovery_events.EVENT_NAME and max_events == 1
        return PollEventsResult(
            events=[event] if cursor else [],
            cursor="after" if cursor else "start",
            next_poll_ms=15_000,
        )

    monkeypatch.setattr(recovery_events, "poll_events_mcp", poll)
    client = cast(Client, StubClient())
    await recovery_events.poll_once(agent, ENDPOINT, client)
    assert recovery_events.checkpoint(ENDPOINT) == "start"
    await recovery_events.poll_once(agent, ENDPOINT, client)
    await recovery_events.poll_once(agent, ENDPOINT, client)
    assert recovery_events.checkpoint(ENDPOINT) == "after"
    [call] = agent.process_signal.await_args_list
    assert call.kwargs["key"] == key and call.kwargs["source"] == "recovery"
    assert "Pollz still returned HTTP 503" in call.kwargs["material"]
    assert "10 Cellar restart retries" in call.kwargs["material"]
    probe.assert_awaited_once()
    send.assert_not_awaited()


async def test_retains_cursor_until_phi_has_seen_it_and_skips_recovered_incident(
    event, monkeypatch
):
    poll = AsyncMock(
        return_value=PollEventsResult(
            events=[event], cursor="after", next_poll_ms=15_000
        )
    )
    probe = AsyncMock(side_effect=[503, 200])
    monkeypatch.setattr(recovery_events, "poll_events_mcp", poll)
    monkeypatch.setattr(recovery_events, "current_health", probe)
    monkeypatch.setattr(signals, "available", AsyncMock(return_value=True))
    agent = SimpleNamespace(process_signal=AsyncMock(return_value=False))
    recovery_events.checkpoint(ENDPOINT, "start")
    client = cast(Client, StubClient())
    await recovery_events.poll_once(agent, ENDPOINT, client)
    assert recovery_events.checkpoint(ENDPOINT) == "start"
    await recovery_events.poll_once(agent, ENDPOINT, client)
    assert recovery_events.checkpoint(ENDPOINT) == "after"
    agent.process_signal.assert_awaited_once()
