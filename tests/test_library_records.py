"""Public library actions pass through the same boundary as other PDSX writes."""

import asyncio
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from fastmcp import FastMCP
from pydantic_ai import RunContext
from pydantic_ai.mcp import MCPToolset
from pydantic_ai.models.test import TestModel
from pydantic_ai.usage import RunUsage

from bot.core import mcp_guard, ops_log
from bot.tools import PhiDeps, posting

DID = "did:plc:phi"
CARD = "network.cosmik.card"
URL = "https://example.org/guide"
RECORD = {
    "type": "URL",
    "url": URL,
    "content": {"$type": CARD + "#urlContent", "url": URL},
}
CREATE = {"collection": CARD, "record": RECORD}


@pytest.fixture
def library(monkeypatch):
    me = SimpleNamespace(did=DID, handle="phi.test")
    current = SimpleNamespace(value=RECORD, cid="first")
    repo = Mock()
    repo.get_record.return_value = current
    client = Mock(me=me)
    client.com.atproto.repo = repo
    monkeypatch.setattr(mcp_guard.bot_client, "client", client)
    judge = AsyncMock(return_value={"verdict": "allow"})
    monkeypatch.setattr(posting, "check_action", judge)
    monkeypatch.setattr(posting, "_recent_own_posts", lambda: "")
    monkeypatch.setattr(ops_log, "library_revision", 0)
    monkeypatch.setattr(
        mcp_guard, "get_override", AsyncMock(return_value={"active": False})
    )
    receipts = AsyncMock()
    monkeypatch.setattr(mcp_guard, "library_call", receipts)
    return SimpleNamespace(
        judge=judge,
        repo=repo,
        receipts=receipts,
        send=AsyncMock(return_value="ok"),
        guard=mcp_guard.make_mcp_guard("pdsx", "cycle"),
        ctx=SimpleNamespace(deps=PhiDeps("", library_revision=0)),
    )


@pytest.mark.parametrize(
    "collection",
    [
        CARD,
        "network.cosmik.collection",
        "network.cosmik.collectionLink",
        "network.cosmik.connection",
        "network.cosmik.future",
    ],
)
@pytest.mark.parametrize("verb", ["create_record", "update_record", "delete_record"])
async def test_public_record_review(library, collection, verb):
    target = f"at://{DID}/{collection}/abc"
    args: dict = {"uri": target}
    library.repo.get_record.return_value.value = {
        "$type": collection,
        "description": "original",
    }
    if verb == "create_record":
        args = {"collection": collection, "record": {"description": "original"}}
    if verb == "update_record":
        args["updates"] = {"name": "changed"}
    result = await library.guard(library.ctx, library.send, verb, args)
    assert result == "ok"
    action = library.judge.await_args.kwargs["action"]
    assert collection in action and verb in action and "original" in action
    if verb == "update_record":
        assert "changed" in action
    assert library.judge.await_args.kwargs["tool"] == "library_record"
    assert library.send.await_count == 1
    assert [c.args[0] for c in library.receipts.await_args_list] == [
        "started",
        "returned",
    ]
    assert (
        library.receipts.await_args_list[0].args[1]
        == library.receipts.await_args_list[1].args[1]
    )
    assert ops_log.library_revision == library.ctx.deps.library_revision == 1


@pytest.mark.parametrize(
    "case",
    ["deny", "outage", "override", "foreign", "missing", "changed", "type", "export"],
)
async def test_no_unreviewed_delivery(library, monkeypatch, case):
    uri = f"at://{DID}/{CARD}/a"
    if case == "deny":
        library.judge.return_value = {"verdict": "block", "reason": "private"}
    if case == "outage":
        library.judge.side_effect = TimeoutError
        library.ctx.deps.author_handle = "invited.test"
    if case == "override":
        monkeypatch.setattr(
            mcp_guard,
            "get_override",
            AsyncMock(return_value={"active": True, "message": "hold"}),
        )
    if case == "foreign":
        uri = uri.replace(DID, "did:plc:other")
    if case == "missing":
        library.repo.get_record.side_effect = LookupError
    if case == "changed":
        library.repo.get_record.side_effect = [
            SimpleNamespace(value=RECORD, cid="a"),
            SimpleNamespace(value=RECORD, cid="b"),
        ]
    if case == "export":
        monkeypatch.setattr(
            mcp_guard.export_guard, "needs_review", Mock(return_value=["private"])
        )
        monkeypatch.setattr(
            mcp_guard.export_guard, "review", AsyncMock(return_value="refused")
        )
    args = {
        "uri": uri,
        "updates": {"$type": "app.bsky.feed.post" if case == "type" else CARD},
    }
    assert await library.guard(library.ctx, library.send, "update_record", args) != "ok"
    library.send.assert_not_awaited()
    library.receipts.assert_not_awaited()
    assert ops_log.library_revision == 0


async def test_concurrent_snapshots_and_timeout(library, monkeypatch):
    monkeypatch.setattr(
        mcp_guard,
        "get_public_memory_block",
        AsyncMock(return_value="[SEMBLE] new shelf"),
    )

    async def uncertain(*args):
        await asyncio.sleep(0)
        raise TimeoutError

    library.send.side_effect = uncertain
    results = await asyncio.gather(
        *(
            library.guard(
                SimpleNamespace(deps=PhiDeps("", library_revision=0)),
                library.send,
                "create_record",
                CREATE,
            )
            for _ in range(3)
        )
    )
    assert sum("outcome is unknown" in str(r) for r in results) == 1
    assert sum("new shelf" in str(r) for r in results) == 2
    library.send.assert_awaited_once()
    assert ops_log.library_revision == 1


async def test_real_mcp_dispatch(library):
    server = FastMCP("pdsx")
    writes = []

    @server.tool
    def create_record(collection: str, record: dict) -> str:
        writes.append(record)
        return "saved"

    ctx = RunContext(deps=library.ctx.deps, model=TestModel(), usage=RunUsage())
    toolset = MCPToolset(server, process_tool_call=library.guard)
    async with toolset:
        tool = (await toolset.get_tools(ctx))["create_record"]
        result = await toolset.call_tool("create_record", CREATE, ctx, tool)
    assert "saved" in str(result)
    assert writes == [json.loads(library.judge.await_args.kwargs["action"])["after"]]
    assert writes[0]["$type"] == CARD and writes[0]["createdAt"].endswith("Z")
    assert writes[0]["content"]["url"] == URL
    assert URL in library.judge.await_args.kwargs["action"]


async def test_index_read_has_no_write_effects(library):
    args = {
        "host": "api.semble.so",
        "nsid": "network.cosmik.search.semantic",
        "params": {"query": "groups"},
    }
    assert await library.guard(library.ctx, library.send, "query", args) == "ok"
    library.judge.assert_not_awaited()
    library.receipts.assert_not_awaited()
    assert ops_log.library_revision == 0


async def test_stale_without_refresh(library, monkeypatch):
    ops_log.library_changed()
    monkeypatch.setattr(
        mcp_guard, "get_public_memory_block", AsyncMock(side_effect=TimeoutError)
    )
    assert "unavailable" in await library.guard(
        library.ctx, library.send, "create_record", CREATE
    )
    assert library.ctx.deps.library_revision == 0
    library.judge.assert_not_awaited()
    library.send.assert_not_awaited()


async def test_pause_during_review(library, monkeypatch):
    monkeypatch.setattr(
        mcp_guard,
        "get_override",
        AsyncMock(side_effect=[{"active": False}, {"active": True, "message": "hold"}]),
    )
    await library.guard(library.ctx, library.send, "create_record", CREATE)
    library.judge.assert_awaited_once()
    library.send.assert_not_awaited()


def _echo(nsid: str, rkey: str) -> ops_log.OpRow:
    return ops_log.OpRow(
        time_us=1,
        at="",
        op="create",
        nsid=nsid,
        rkey=rkey,
        local=False,
        record=None,
        rev="r",
    )


async def test_own_write_echo_does_not_refuse_the_next_write(
    library, monkeypatch, tmp_path
):
    """2027-01-01: the jetstream echo of Phi's own card made her next write look stale."""
    monkeypatch.setattr(ops_log.settings, "ops_log_path", str(tmp_path / "ops.jsonl"))
    monkeypatch.setattr(ops_log, "_accounted_library_writes", set())
    library.send.return_value = json.dumps(
        {"uri": f"at://{DID}/{CARD}/first", "cid": "c"}
    )
    assert "first" in await library.guard(
        library.ctx, library.send, "create_record", CREATE
    )
    ops_log.append_op(_echo(CARD, "first"))
    second = await library.guard(library.ctx, library.send, "create_record", CREATE)
    assert "Library changed" not in second
    assert library.send.await_count == 2


async def test_someone_elses_library_change_still_refuses(
    library, monkeypatch, tmp_path
):
    monkeypatch.setattr(ops_log.settings, "ops_log_path", str(tmp_path / "ops.jsonl"))
    monkeypatch.setattr(ops_log, "_accounted_library_writes", set())
    monkeypatch.setattr(
        mcp_guard,
        "get_public_memory_block",
        AsyncMock(return_value="[SEMBLE] new shelf"),
    )
    ops_log.append_op(_echo(CARD, "written-elsewhere"))
    result = await library.guard(library.ctx, library.send, "create_record", CREATE)
    assert "Library changed" in result
    library.send.assert_not_awaited()
