from types import SimpleNamespace
from typing import cast
from unittest.mock import AsyncMock, Mock

import pytest
from atproto_client.models.dot_dict import DotDict
from pydantic_ai import RunContext

from bot.agent import memoize_per_run
from bot.core.personality import read_personality
from bot.tools._helpers import PhiDeps


def client_with(records):
    repo = SimpleNamespace(
        list_records=Mock(return_value=SimpleNamespace(records=records)),
    )
    client = SimpleNamespace(
        authenticate=AsyncMock(),
        client=SimpleNamespace(
            me=SimpleNamespace(did="did:plc:test"),
            com=SimpleNamespace(atproto=SimpleNamespace(repo=repo)),
        ),
    )
    return client, repo


def revision(text):
    return SimpleNamespace(
        value=DotDict({"text": text}), uri="at://phi/personality/" + text
    )


async def test_latest_revision_replaces_seed_and_empty_collection_uses_seed():
    client, repo = client_with([])
    assert await read_personality(client, "seed") == "seed"
    repo.list_records.return_value.records = [revision("authored")]
    assert await read_personality(client, "seed") == "authored"


async def test_failure_or_invalid_revision_does_not_silently_restore_seed():
    client, repo = client_with([revision("")])
    with pytest.raises(ValueError):
        await read_personality(client, "seed")
    repo.list_records.side_effect = RuntimeError("PDS unavailable")
    with pytest.raises(RuntimeError):
        await read_personality(client, "seed")


async def test_version_is_fixed_within_run_and_changes_next_run():
    client, repo = client_with([revision("first")])

    async def instructions():
        return await read_personality(client, "seed")

    render = memoize_per_run(instructions)
    ctx = cast(RunContext[PhiDeps], SimpleNamespace(deps=PhiDeps(author_handle="")))
    assert await render(ctx) == "first"
    repo.list_records.return_value.records = [revision("second")]
    assert await render(ctx) == "first"
    assert (
        await render(
            cast(RunContext[PhiDeps], SimpleNamespace(deps=PhiDeps(author_handle="")))
        )
        == "second"
    )


async def test_forward_pages_still_select_newest_revision():
    client, repo = client_with([])
    repo.list_records.side_effect = [
        SimpleNamespace(records=[revision("first")], cursor="first"),
        SimpleNamespace(records=[revision("second")], cursor="second"),
        SimpleNamespace(records=[], cursor=None),
    ]
    assert await read_personality(client, "seed") == "second"
    assert repo.list_records.call_count == 3
