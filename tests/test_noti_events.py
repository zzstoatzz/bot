import time
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from bot.core import operator_reports
from bot.services import noti_events as n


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
    monkeypatch.setattr(n, "check_action", AsyncMock(return_value={"verdict": "allow"}))
    send = AsyncMock(return_value={"state": "sent"})
    monkeypatch.setattr(operator_reports, "send_report", send)
    batch = SimpleNamespace(
        events=[], cursor="1", has_more=False, next_poll_ms=10000, truncated=False
    )
    monkeypatch.setattr(n, "poll_events_mcp", AsyncMock(return_value=batch))
    return batch, send


async def start(batch, age):
    assert await n.poll_once(AsyncMock(), "phi") == 10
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
    await n.poll_once(AsyncMock(), "phi")
    assert n.state()["cursor"] == "2"
    monkeypatch.setattr(n.settings, "noti_dm_enabled", True)
    await n.poll_once(AsyncMock(), "phi")
    assert send.await_count == expected


async def test_pause_before_send_and_policy_block(feed, monkeypatch):
    batch, send = feed
    await start(batch, 90000)
    monkeypatch.setattr(n, "available", AsyncMock(side_effect=[True, False, True]))
    assert await n.poll_once(AsyncMock(), "phi") == 30
    assert n.state()["cursor"] == "1"
    monkeypatch.setattr(n, "check_action", AsyncMock(return_value={"verdict": "block"}))
    await n.poll_once(AsyncMock(), "phi")
    assert n.state()["cursor"] == "2"
    send.assert_not_awaited()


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


async def test_labelled_delivery_check_is_deduplicated(feed, monkeypatch):
    judge = AsyncMock(return_value={"verdict": "allow"})
    monkeypatch.setattr(n, "check_action", judge)
    _, send = feed
    n.state()
    for _ in range(2):
        assert await n.handle("note:noti-test-42", {}, True, "phi")
    send.assert_awaited_once()
    assert send.await_args.args[1].startswith("Private delivery test")
    assert "explicitly requested" in judge.await_args_list[-1].kwargs["provenance"]
    assert "42" not in send.await_args.args[1]
    assert await n.handle("note:noti-42", {"test": True}, True, "phi")
    assert "delivery test" not in judge.await_args_list[-1].kwargs["provenance"]
    assert "https://noti.waow.tech/" in send.await_args.args[1]
    assert "42" not in send.await_args.args[1]
