import time
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from bot.core import operator_reports
from bot.services import noti_events as n
from bot.services import signals

SENT = AsyncMock()
AGENT = SimpleNamespace(process_signal=AsyncMock(return_value=True))


@pytest.mark.parametrize(
    "extra",
    [
        {"kind": "like"},
        {"kind": "repost"},
        {"actor_did": "phi"},
        {"shown": False},
        {"rule": {"alert": "quiet"}},
    ],
)
async def test_rules(extra):
    assert (await n.decide({"shown": True, **extra}, "phi")).action == "skip"


@pytest.fixture
def feed(tmp_path, monkeypatch):
    monkeypatch.setattr(operator_reports, "JOURNAL", tmp_path / "db")
    monkeypatch.setattr(n.settings, "noti_dm_enabled", True)
    monkeypatch.setattr(n, "available", AsyncMock(return_value=True))
    monkeypatch.setattr(
        n, "decide", AsyncMock(return_value=n.Decision(action="ping", reason="blocked"))
    )
    monkeypatch.setattr(signals, "available", AsyncMock(return_value=True))
    monkeypatch.setattr(operator_reports, "_send_text", SENT)
    send = AsyncMock(return_value=True)
    monkeypatch.setattr(AGENT, "process_signal", send)
    batch = SimpleNamespace(
        events=[], cursor="1", has_more=False, next_poll_ms=10000, truncated=False
    )
    monkeypatch.setattr(n, "poll_events_mcp", AsyncMock(return_value=batch))
    return batch, send


async def start(batch, age):
    assert await n.poll_once(AGENT, AsyncMock(), "phi") == 10
    with operator_reports.connect() as db:
        db.execute("UPDATE noti_watch SET started=?", (time.time() - age,))
    batch.cursor = "2"
    batch.events = [
        SimpleNamespace(
            name=n.EVENT,
            event_id="noti:2",
            data={"sequence": 2},
            timestamp=datetime.now(UTC).isoformat(),
        )
    ]


@pytest.mark.parametrize(
    "age,enabled,expected", [(0, True, 0), (90000, False, 0), (90000, True, 1)]
)
async def test_trial_and_replay(feed, age, enabled, expected, monkeypatch):
    batch, send = feed
    await start(batch, age)
    monkeypatch.setattr(n.settings, "noti_dm_enabled", enabled)
    await n.poll_once(AGENT, AsyncMock(), "phi")
    assert n.state()["cursor"] == "2"
    monkeypatch.setattr(n.settings, "noti_dm_enabled", True)
    await n.poll_once(AGENT, AsyncMock(), "phi")
    assert send.await_count == expected


async def test_pause_and_a_failed_run_keep_the_cursor(feed, monkeypatch):
    batch, send = feed
    await start(batch, 90000)
    monkeypatch.setattr(
        signals, "available", AsyncMock(side_effect=[False, True, True])
    )
    assert await n.poll_once(AGENT, AsyncMock(), "phi") == 30
    assert n.state()["cursor"] == "1"
    send.assert_not_awaited()
    send.return_value = False
    assert await n.poll_once(AGENT, AsyncMock(), "phi") == 30
    assert n.state()["cursor"] == "1"
    send.return_value = True
    await n.poll_once(AGENT, AsyncMock(), "phi")
    assert n.state()["cursor"] == "2"
    SENT.assert_not_awaited()


@pytest.mark.parametrize(
    "category,direct,action",
    [
        ("blocked_user", True, "ping"),
        ("blocked_user", False, "skip"),
        ("blocked_user", "true", "skip"),
        ("routine", True, "skip"),
        ("urgent", False, "ping"),
    ],
)
async def test_blocker_requires_direct_contact(monkeypatch, category, direct, action):
    run = AsyncMock(
        return_value=SimpleNamespace(
            output=n.Assessment(category=category, reason="test")
        )
    )
    monkeypatch.setattr(n.settings, "extraction_model", "test")
    monkeypatch.setattr(n.Agent, "run", run)
    decision = await n.decide(
        {"shown": True, "direct": direct, "kind": "mention"}, "phi"
    )
    assert decision.action == action


async def test_labelled_delivery_check_is_deduplicated(feed):
    _, send = feed
    n.state()
    for _ in range(2):
        assert await n.handle(AGENT, "note:noti-test-42", {}, True, "phi")
    send.assert_awaited_once()
    assert "delivery test" in send.await_args.kwargs["material"]
    assert await n.handle(AGENT, "note:noti-42", {"text": "app broken"}, True, "phi")
    material = send.await_args.kwargs["material"]
    assert "delivery test" not in material and "app broken" in material
    assert "https://noti.waow.tech/" in material
    SENT.assert_not_awaited()
