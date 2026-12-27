"""Typeahead outage DMs: what is sent, once each, with no model involved."""

import httpx
import pytest

from bot.core import operator_reports
from bot.services import typeahead_watch
from bot.services.typeahead_watch import SearchHealth, Watch


def health(state: str, since: int | None = None, failed: int = 0) -> SearchHealth:
    counts = {"answered": 48, "failed": failed}
    return SearchHealth.model_validate(
        {"state": state, "since": since, "last_10_minutes": counts, "last_hour": counts}
    )


@pytest.fixture
def sent(monkeypatch):
    messages: dict[str, str] = {}
    allowed = {"yes": True}

    async def send_report(key, text):
        messages.setdefault(key, text)
        return {"state": "sent"}

    async def available():
        return allowed["yes"]

    monkeypatch.setattr(operator_reports, "send_report", send_report)
    monkeypatch.setattr(typeahead_watch, "available", available)
    return messages, allowed


async def test_an_incident_is_sent_once_per_state_and_closed(sent):
    messages, _ = sent
    watch = Watch()
    await watch.step(health("ok"), 0)
    assert messages == {}
    for now in (60, 120):
        await watch.step(health("failing", 1000, 6), now)
    await watch.step(health("down", 1000, 40), 180)
    await watch.step(health("ok"), 240)
    await watch.step(health("ok"), 300)
    assert list(messages) == [
        "note:typeahead-1000-failing",
        "note:typeahead-1000-down",
        "note:typeahead-1000-ok",
    ]
    assert (
        "6 of 48 failed in the last 10 minutes"
        in messages["note:typeahead-1000-failing"]
    )


async def test_silence_is_reported_after_five_minutes_not_before(sent):
    messages, _ = sent
    watch = Watch()
    await watch.step(None, 60)
    await watch.step(None, 300)
    assert messages == {}
    await watch.step(None, 360)
    await watch.step(None, 420)
    assert list(messages) == ["note:typeahead-unreachable-60"]
    await watch.step(health("ok"), 480)
    assert len(messages) == 2
    await watch.step(None, 540)
    assert len(messages) == 2


async def test_a_paused_phi_sends_nothing_and_sends_it_on_resume(sent):
    messages, allowed = sent
    watch = Watch()
    allowed["yes"] = False
    await watch.step(health("failing", 1000, 6), 0)
    assert messages == {}
    allowed["yes"] = True
    await watch.step(health("failing", 1000, 6), 60)
    assert list(messages) == ["note:typeahead-1000-failing"]


async def test_reading_accepts_a_503_with_a_body_and_nothing_else(monkeypatch):
    answers = iter(
        [
            httpx.Response(503, json=health("down", 1000, 40).model_dump()),
            httpx.Response(502, text="bad gateway"),
            httpx.Response(404, json={"error": "NotFound"}),
        ]
    )
    transport = httpx.MockTransport(lambda _request: next(answers))
    real = httpx.AsyncClient
    monkeypatch.setattr(
        typeahead_watch.httpx, "AsyncClient", lambda **_: real(transport=transport)
    )
    first = await typeahead_watch.read()
    assert first and first.state == "down"
    assert await typeahead_watch.read() is None
    assert await typeahead_watch.read() is None
