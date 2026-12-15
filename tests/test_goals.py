"""update_goal_progress skips the write when nothing changed.

2026-08-15 audit: 99 progress writes in 14 days for 2 goals — the goal
record was being used as a per-run journal (residue's disease, on the
surface that survived it). Unchanged state must not write.
"""

from unittest.mock import AsyncMock, Mock, patch

import pytest

from bot.core import goals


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
