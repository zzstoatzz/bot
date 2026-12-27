"""Typeahead's searches reach Phi as a record she reads; nothing here sends."""

import inspect
from unittest.mock import AsyncMock, patch

import httpx
import pytest

from bot.core import operator_reports, typeahead_health
from bot.core.typeahead_health import SearchHealth, render
from bot.services import typeahead_watch
from bot.services.typeahead_watch import Watch

T0 = 1_798_340_000.0


def reading(state="ok", failed=0, answered=600, hour_failed=0) -> SearchHealth:
    return SearchHealth.model_validate(
        {
            "state": state,
            "last_10_minutes": {"answered": answered, "failed": failed},
            "last_hour": {"answered": answered * 6, "failed": hour_failed},
        }
    )


@pytest.fixture
def world(monkeypatch, tmp_path):
    monkeypatch.setattr(operator_reports, "JOURNAL", tmp_path / "reports.sqlite3")
    monkeypatch.setattr(
        typeahead_health, "read_server", AsyncMock(return_value="machine b, engine 1")
    )
    monkeypatch.setattr(typeahead_watch, "available", AsyncMock(return_value=True))
    agent = AsyncMock()
    agent.process_typeahead.return_value = True
    return Watch(agent), agent.process_typeahead


async def step(watch: Watch, health: SearchHealth | None, now: float) -> None:
    with patch.object(typeahead_health, "read_health", AsyncMock(return_value=health)):
        await watch.step(now)
    if watch.run:
        await watch.run


async def test_each_change_wakes_phi_once(world):
    watch, wake = world
    readings = [
        reading(),
        reading("failing", 50),
        reading("failing", 60),
        reading("down", 200),
        reading("down", 200),
        reading("ok"),
        reading("ok"),
    ]
    for i, health in enumerate(readings):
        await step(watch, health, T0 + i * 600)
    assert [call.args for call in wake.await_args_list] == [
        ("typeahead's searches went from ok to failing",),
        ("typeahead's searches went from failing to down",),
        ("typeahead's searches went from down to ok",),
    ]


async def test_a_failed_run_has_not_seen_the_change(world):
    watch, wake = world
    wake.return_value = False
    await step(watch, reading("failing", 50), T0)
    await step(watch, reading("failing", 50), T0 + 60)
    assert wake.await_count == 1
    wake.return_value = True
    await step(watch, reading("failing", 50), T0 + 300)
    await step(watch, reading("failing", 50), T0 + 900)
    assert wake.await_count == 2


async def test_an_episode_over_before_phi_could_run_does_not_wake_her(
    world, monkeypatch
):
    watch, wake = world
    monkeypatch.setattr(typeahead_watch, "available", AsyncMock(return_value=False))
    await step(watch, reading("failing", 50), T0)
    await step(watch, reading("ok"), T0 + 600)
    monkeypatch.setattr(typeahead_watch, "available", AsyncMock(return_value=True))
    await step(watch, reading("ok"), T0 + 660)
    wake.assert_not_awaited()


async def test_a_restart_does_not_repeat_a_wake(world):
    watch, wake = world
    await step(watch, reading("failing", 50), T0)
    await step(Watch(watch.agent), reading("failing", 50), T0 + 600)
    assert wake.await_count == 1


async def test_phi_picks_when_to_look_again(world):
    watch, wake = world

    async def look_later(news):
        if wake.await_count == 1:
            typeahead_health.set_look(T0 + 1800)
        return True

    wake.side_effect = look_later
    for minutes in (0, 10, 20, 30, 40, 50):
        await step(watch, reading("failing", 50), T0 + minutes * 60)
    assert [call.args for call in wake.await_args_list] == [
        ("typeahead's searches went from ok to failing",),
        ("you asked to look at typeahead's searches again",),
    ]


async def test_a_jump_between_looks_wakes_phi(world):
    watch, wake = world
    for i, failed in enumerate((6, 0, 11, 52, 60, 102)):
        await step(watch, reading("failing", failed), T0 + i * 600)
    assert [call.args[0] for call in wake.await_args_list] == [
        "typeahead's searches went from ok to failing",
        "typeahead's failures at least doubled since you last looked",
    ]


async def test_a_quiet_total_outage_wakes_phi(world):
    """December 13: the busy window before it had more failures, not a worse share."""
    watch, wake = world
    counts = ((166, 1177), (55, 99), (40, 95), (78, 108), (153, 153), (190, 190))
    for i, (failed, answered) in enumerate(counts):
        await step(watch, reading("down", failed, answered), T0 + i * 600)
    halved = "the share of typeahead's searches that work at least halved since you last looked"
    assert [call.args[0] for call in wake.await_args_list] == [
        "typeahead's searches went from ok to down",
        halved,
        halved,
    ]


async def test_five_unanswered_reads_are_an_observation(world):
    watch, wake = world
    for i in range(4):
        await step(watch, None, T0 + i * 60)
    wake.assert_not_awaited()
    await step(watch, None, T0 + 240)
    wake.assert_awaited_once_with("typeahead's searches went from ok to no answer")
    assert "failures are unknown" in render(T0 + 250, [])


async def test_the_block_shows_whether_failures_continue(world, monkeypatch):
    watch, _ = world
    await step(watch, reading("ok"), T0 - 600)
    await step(watch, reading("failing", 105, 1300, 108), T0)
    monkeypatch.setattr(
        typeahead_health, "read_server", AsyncMock(return_value="machine a, engine 2")
    )
    await step(watch, reading("failing", 0, 102, 56), T0 + 1200)
    block = render(T0 + 1210, [(T0 - 60, "[Commit abc] change"), (T0 - 90000, "old")])
    assert "0 of 102 searches failed in 10 minutes, 56 of 612 in an hour" in block
    assert "0/600" in block and "105/1300" in block and "0/102" in block
    # the first reading of who answers is not a change
    assert "moved to machine a" in block and "machine b" not in block
    assert "[Commit abc] change" in block and "old" not in block.split("around it")[1]
    assert f"note:typeahead-{int(T0)}" in block


async def test_the_block_leaves_after_a_day_and_remembers_past_episodes(world):
    watch, _ = world
    assert render(T0, []) == ""
    await step(watch, reading("failing", 50), T0)
    await step(watch, reading("ok"), T0 + 1200)
    assert "over for 1h" in render(T0 + 4800, [])
    assert render(T0 + 1200 + 25 * 3600, []) == ""
    await step(watch, reading("down", 300), T0 + 3 * 86400)
    assert "at most 50 of 600 failed" in render(T0 + 3 * 86400, [])


async def test_unreadable_changes_are_not_shown_as_none(world):
    watch, _ = world
    await step(watch, reading("failing", 50), T0)
    assert "repository changes unavailable" in render(T0, None)


async def test_a_503_with_counts_is_a_reading_and_other_pages_are_not(monkeypatch):
    answers = iter(
        [
            httpx.Response(503, json=reading("down", 40).model_dump()),
            httpx.Response(502, text="bad gateway"),
            httpx.Response(404, json={"error": "NotFound"}),
        ]
    )
    transport = httpx.MockTransport(lambda _request: next(answers))
    real = httpx.AsyncClient
    monkeypatch.setattr(
        typeahead_health.httpx, "AsyncClient", lambda **_: real(transport=transport)
    )
    first = await typeahead_health.read_health()
    assert first and first.state == "down"
    assert await typeahead_health.read_health() is None
    assert await typeahead_health.read_health() is None


def test_the_watch_has_no_way_to_message_anyone():
    source = inspect.getsource(typeahead_watch) + inspect.getsource(typeahead_health)
    assert "send_report" not in source and "send_message" not in source
