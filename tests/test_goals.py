"""update_goal_progress skips the write when nothing changed.

2026-08-15 audit: 99 progress writes in 14 days for 2 goals — the goal
record was being used as a per-run journal (residue's disease, on the
surface that survived it). Unchanged state must not write.
"""

from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, Mock, patch

import pytest

from bot.config import settings
from bot.core import goals
from bot.core.self_state import format_goals_block


def _client_with(existing: dict):
    client = Mock()
    client.authenticate = AsyncMock()
    client.client.me.did = "did:plc:test"
    client.client.com.atproto.repo.get_record.return_value = Mock(
        value=existing, cid="cid"
    )
    return client


async def test_unchanged_state_returns_none_without_writing():
    client = _client_with({})
    existing = {"current_state": "same", "next_step": "same next", "title": "t"}
    with patch.object(goals, "get_goal", AsyncMock(return_value=(existing, "cid"))):
        result = await goals.update_goal_progress(
            client, "3g", current_state="same", next_step="same next", last_step="x"
        )
    assert result is None
    client.client.com.atproto.repo.put_record.assert_not_called()


async def test_changed_state_writes():
    client = _client_with({})
    client.client.com.atproto.repo.put_record.return_value = Mock(uri="at://g/3g")
    existing = {"current_state": "old", "next_step": "old next", "title": "t"}
    with patch.object(goals, "get_goal", AsyncMock(return_value=(existing, "cid"))):
        result = await goals.update_goal_progress(
            client, "3g", current_state="new", next_step="old next", last_step="x"
        )
    assert result == "at://g/3g"
    client.client.com.atproto.repo.put_record.assert_called_once()


async def test_blocker_can_be_added_and_cleared_without_changing_state():
    for before, after in [
        ("", "Need maintained upstream ref"),
        ("Waiting for ref", ""),
    ]:
        client = _client_with({})
        client.client.com.atproto.repo.put_record.return_value = Mock(uri="at://g/3g")
        existing = {
            "current_state": "same",
            "next_step": "same next",
            "blocked_by": before,
        }
        with patch.object(goals, "get_goal", AsyncMock(return_value=(existing, "cid"))):
            result = await goals.update_goal_progress(
                client,
                "3g",
                current_state="same",
                next_step="same next",
                last_step="checked refs",
                blocked_by=after,
            )
        assert result == "at://g/3g"
        written = client.client.com.atproto.repo.put_record.call_args.kwargs["data"][
            "record"
        ]
        assert written["blocked_by"] == after


async def test_retire_preserves_history_and_excludes_finished_work():
    client = _client_with({"title": "done", "current_state": "finished"})
    repo = client.client.com.atproto.repo
    await goals.upsert_goal(client, "old", "", "", "", retire=True)
    data = repo.put_record.call_args.kwargs["data"]
    assert data["swap_record"] == "cid"
    retired = data["record"]
    assert retired["current_state"] == "finished" and retired["retired_at"]
    repo.get_record.return_value.value = retired
    with pytest.raises(ValueError, match="retired"):
        await goals.update_goal_progress(client, "old", "new", "next", "step")
    repo.put_record.assert_called_once()
    repo.list_records.side_effect = [
        Mock(records=[Mock(value=retired, uri="at://test/old")], cursor="old"),
        Mock(
            records=[Mock(value={"title": "live"}, uri="at://test/live")], cursor=None
        ),
    ]
    assert await goals.list_goals(client) == [{"title": "live", "_rkey": "live"}]
    assert repo.list_records.call_args.args[0]["cursor"] == "old"


async def test_missing_goal_never_creates_or_overwrites():
    client = _client_with({})
    repo = client.client.com.atproto.repo
    repo.get_record.side_effect = LookupError
    with pytest.raises(LookupError):
        await goals.upsert_goal(client, "missing", "new", "goal", "weekly")
    with pytest.raises(ValueError):
        await goals.upsert_goal(client, None, "", "", "", retire=True)
    repo.put_record.assert_not_called()
    repo.create_record.assert_not_called()


@pytest.mark.parametrize(
    "change",
    [
        {"evidence_uris": ["at://did:plc:test/org.tangled.track.ticket/27"]},
        {"progress_signal": "completed"},
    ],
)
async def test_progress_correction_is_written_once(change):
    existing = {"current_state": "saved", "next_step": "check", "last_step": "read"}
    client = _client_with(existing)
    repo = client.client.com.atproto.repo
    repo.put_record.return_value.uri = "at://goal"
    assert (
        await goals.update_goal_progress(
            client, "goal", "saved", "check", "read", **change
        )
        == "at://goal"
    )
    stored = repo.put_record.call_args.kwargs["data"]["record"]
    assert change.items() <= stored.items()
    repo.get_record.return_value.value = stored
    assert (
        await goals.update_goal_progress(
            client, "goal", "saved", "check", "read", **change
        )
        is None
    )
    repo.put_record.assert_called_once()


async def test_progress_edit_preserves_pause_until_explicitly_cleared():
    existing = {
        "title": "trading",
        "description": "learn from settled rounds",
        "blocked_by": "until an open round has contenders",
        "evidence_uris": ["at://example/round/1"],
    }
    client = _client_with(existing)
    repo = client.client.com.atproto.repo
    await goals.update_goal_progress(client, "g", "corrected result", "wait", "checked")
    data = repo.put_record.call_args.kwargs["data"]
    assert data["swap_record"] == "cid"
    assert data["record"].items() >= existing.items()
    assert "retired_at" not in data["record"]


async def test_create_scheduled_practice_and_protect_provenance():
    client = _client_with({})
    repo = client.client.com.atproto.repo
    await goals.upsert_goal(
        client,
        None,
        "Forecast",
        "Compare odds",
        "Read a Semble shelf",
        "practice",
        cadence="weekly",
        next_review_at="2026-01-06T03:00:00Z",
        proposed_by="phi",
    )
    record = repo.create_record.call_args.kwargs["data"]["record"]
    assert record["status"] == "active"
    assert record["set_by"] == settings.owner_did and record["proposed_by"] == "phi"
    assert record["next_review_at"] == "2026-01-06T03:00:00+00:00"
    assert "activity_at" not in record
    repo.get_record.return_value.value = record
    with pytest.raises(ValueError, match="proposer"):
        await goals.upsert_goal(client, "g", "a", "b", "c", proposed_by="operator")
    with pytest.raises(ValueError, match="finite"):
        await goals.upsert_goal(client, "g", "", "", "", complete=True)
    repo.put_record.assert_not_called()


@pytest.mark.parametrize("kind", ["completed", "retired"])
async def test_terminal_status_excluded_without_legacy_timestamp(kind):
    client = _client_with({"status": kind})
    with pytest.raises(ValueError, match=kind):
        await goals.update_goal_progress(client, "g", "a", "b", "c")
    assert kind not in format_goals_block([{"status": kind, "title": kind}])


async def test_completed_goal_stops_scheduled_reviews():
    client = _client_with({"kind": "goal", "next_review_at": "2026-01-01T00:00:00Z"})
    repo = client.client.com.atproto.repo
    await goals.upsert_goal(client, "g", "", "", "", complete=True)
    record = repo.put_record.call_args.kwargs["data"]["record"]
    assert record["status"] == "completed" and record["completed_at"]
    assert record["closed_by"] == settings.owner_did and "next_review_at" not in record


@pytest.mark.parametrize("cadence,days", [("weekly", 7), ("daily", 1)])
@pytest.mark.parametrize("delay", [0, 1, 6, 7, 30, 65])
async def test_review_advances_to_first_scheduled_time_after_work(cadence, days, delay):
    due = datetime(2026, 1, 6, 3, tzinfo=UTC)
    work = due + timedelta(days=delay, minutes=23)
    plan = "Read another public Semble collection before making the call"
    record = {
        "kind": "practice",
        "cadence": cadence,
        "next_review_at": due.isoformat(),
        "metabolism": plan,
    }
    client = _client_with(record)
    repo = client.client.com.atproto.repo
    assert "DUE" not in goals.review_label(record, due - timedelta(seconds=1))
    assert "DUE" in goals.review_label(record, due)
    await goals.update_goal_progress(
        client, "g", "a", "b", "review", reviewed=True, activity_at=work.isoformat()
    )
    updated = repo.put_record.call_args.kwargs["data"]["record"]
    assert updated["metabolism"] == plan
    assert updated["reviewed_at"] == updated["activity_at"] == work.isoformat()
    following = goals.instant(updated["next_review_at"])
    assert work < following <= work + timedelta(days=days)
    assert (following - due) % timedelta(days=days) == timedelta(0)
    repo.get_record.return_value.value = updated
    with pytest.raises(ValueError):
        await goals.update_goal_progress(
            client, "g", "a", "b", "review", reviewed=True, activity_at=work.isoformat()
        )
    repo.put_record.assert_called_once()


@pytest.mark.parametrize(
    "stamp", ["", "2026-01-05T03:00:00Z", "2026-01-06T03:00:00", "2999-01-01T00:00:00Z"]
)
async def test_early_unknown_or_future_work_cannot_discharge_review(stamp):
    client = _client_with(
        {"cadence": "weekly", "next_review_at": "2026-01-06T03:00:00Z"}
    )
    with pytest.raises(ValueError):
        await goals.update_goal_progress(
            client, "g", "a", "b", "work", reviewed=True, activity_at=stamp
        )
    client.client.com.atproto.repo.put_record.assert_not_called()


async def test_paused_check_preserves_work_and_plan_until_explicit_resume():
    work = {
        "activity_at": "2026-01-01T00:00:00Z",
        "last_step": "trade",
        "next_review_at": "2026-01-06T03:00:00Z",
    }
    client = _client_with({**work, "status": "paused", "blocked_by": "needs a round"})
    repo = client.client.com.atproto.repo
    await goals.update_goal_progress(
        client,
        "g",
        "wait",
        "check",
        "read",
        checked_at="2026-02-01T00:00:00Z",
        check_result="no contenders",
    )
    checked = repo.put_record.call_args.kwargs["data"]["record"]
    assert work.items() <= checked.items()
    block = format_goals_block([checked])
    assert "no contenders" in block and "2026-02-01" in block and "DUE" not in block
    repo.get_record.return_value.value = checked
    with pytest.raises(ValueError):
        await goals.update_goal_progress(
            client,
            "g",
            "a",
            "b",
            "check",
            reviewed=True,
            activity_at="2026-02-02T00:00:00Z",
        )
    await goals.update_goal_progress(
        client, "g", "ready", "inspect", "read", blocked_by=""
    )
    resumed = repo.put_record.call_args.kwargs["data"]["record"]
    assert resumed["status"] == "active"
    assert "checked_at" not in resumed and "check_result" not in resumed
    assert work.items() <= resumed.items()


async def test_expiry_is_scope_and_review_is_not_expiry():
    client = _client_with({})
    repo = client.client.com.atproto.repo
    await goals.upsert_goal(
        client, None, "a", "b", "c", expires_at="2020-12-31T18:00:00-06:00"
    )
    record = repo.create_record.call_args.kwargs["data"]["record"]
    assert record["expires_at"] == "2021-01-01T00:00:00+00:00"
    assert "EXPIRED" in format_goals_block([record])
    repo.get_record.return_value.value = record
    await goals.upsert_goal(client, "g", "a", "b", "c")
    assert "expires_at" not in repo.put_record.call_args.kwargs["data"]["record"]
    with pytest.raises(ValueError, match="finite"):
        await goals.upsert_goal(
            client, None, "a", "b", "c", "practice", expires_at="2021-01-01T00:00:00Z"
        )


@pytest.mark.parametrize(
    "fields",
    [
        {"next_review_at": "2020-01-01T00:00:00Z"},
        {"expires_at": "2100-01-01T00:00:00Z"},
        {"expires_at": "2020-01-01"},
        {"kind": "practice", "expires_at": "2020-01-01T00:00:00Z"},
        {"scope_set_at": "2027-01-03T00:00:00Z"},
    ],
)
async def test_autonomous_retirement_requires_elapsed_finite_scope(fields):
    client = _client_with({"kind": "goal", **fields})
    with pytest.raises(ValueError):
        await goals.upsert_goal(
            client, "3n22t2p5gju2o", "", "", "", retire=True, autonomous=True
        )
    client.client.com.atproto.repo.put_record.assert_not_called()


async def test_december_retirement_preserves_the_outcome_and_credits_phi():
    record = {
        "kind": "goal",
        "_rkey": "3n22t2p5gju2o",
        "scope_set_at": "2026-12-29T23:37:45.803319+00:00",
        "progress_signal": "8 of 40",
        "next_review_at": "2027-01-01T19:00:00Z",
    }
    block = format_goals_block([record])
    assert (
        "EXPIRED" in block and "review DUE" not in block and "review next" not in block
    )
    key = record.pop("_rkey")
    client = _client_with(record)
    await goals.upsert_goal(client, key, "", "", "", retire=True, autonomous=True)
    data = client.client.com.atproto.repo.put_record.call_args.kwargs["data"]
    assert data["swap_record"] == "cid"
    closed = data["record"]
    assert closed["closed_by"] == client.client.me.did
    assert closed["status"] == "retired" and "next_review_at" not in closed
    assert closed["progress_signal"] == "8 of 40"
    assert closed["expires_at"] == "2027-01-01T00:00:00Z"
