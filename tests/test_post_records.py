"""Exercise the publication boundary through Pydantic AI's MCP dispatch."""

from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, Mock

import pytest
from fastmcp import FastMCP
from pydantic_ai import RunContext
from pydantic_ai.mcp import MCPToolset
from pydantic_ai.models.test import TestModel
from pydantic_ai.usage import RunUsage

from bot.core import atproto_client, export_guard, mcp_guard
from bot.tools import PhiDeps, posting

DID = "did:plc:65sucjiel52gefhcdcypynsr"
COL = "app.bsky.feed.post"
URI = f"at://{DID}/{COL}/3n4vz3ud52pyl"
NEW = f"at://{DID}/{COL}/new"
QUOTE = {"$type": "app.bsky.embed.record", "record": {"uri": URI}}
TEXT = "I checked the indexing path."


@pytest.fixture
def boundary(monkeypatch):
    server = FastMCP("pdsx")
    writes = []

    @server.tool
    def create_record(collection: str, record: dict, rkey: str | None = None) -> dict:
        assert collection == COL and not rkey
        writes.append(record)
        return {"uri": NEW, "cid": "created"}

    toolset = MCPToolset(server, process_tool_call=mcp_guard.make_mcp_guard("pdsx"))
    ctx = RunContext(deps=PhiDeps(""), model=TestModel(), usage=RunUsage())

    async def create(**fields):
        async with toolset:
            tools = await toolset.get_tools(ctx)
            return await toolset.call_tool(
                "create_record",
                {"collection": COL, "record": {"text": TEXT, **fields}},
                ctx,
                tools["create_record"],
            )

    gate = AsyncMock(return_value=(None, ""))
    review = AsyncMock(return_value=None)
    override = AsyncMock(return_value={"active": False})
    mute = AsyncMock()
    client = posting.bot_client
    source = NS(
        uri=URI,
        cid="verified",
        record=NS(text="earlier claim"),
        author=NS(handle="phi.test"),
    )
    monkeypatch.setattr(client, "client", NS(me=NS(did=DID)))
    monkeypatch.setattr(client, "authenticate", AsyncMock())
    monkeypatch.setattr(client, "get_posts", AsyncMock(return_value=NS(posts=[source])))
    monkeypatch.setattr(client, "require_unmuted_thread", mute)
    monkeypatch.setattr(atproto_client, "record_local_write", Mock())
    monkeypatch.setattr(posting, "bot_status", Mock())
    monkeypatch.setattr(
        posting, "_build_allowed_handles", AsyncMock(return_value=set())
    )
    monkeypatch.setattr(posting, "coverage_note", AsyncMock(return_value=""))
    monkeypatch.setattr(posting, "reply_coverage", AsyncMock(return_value=""))
    monkeypatch.setattr(posting, "_thread_participants", AsyncMock(return_value=set()))
    monkeypatch.setattr(posting, "_policy_gate", gate)
    monkeypatch.setattr(posting, "get_override", override)
    monkeypatch.setattr(mcp_guard, "get_override", override)
    monkeypatch.setattr(posting, "review_publication", review)
    return NS(
        create=create,
        gate=gate,
        review=review,
        writes=writes,
        ctx=ctx,
        override=override,
        mute=mute,
    )


async def test_self_quote_reaches_pdsx_once_with_verified_cid(boundary):
    b = boundary
    receipt = await b.create(embed=QUOTE)
    assert NEW in receipt and "created" in receipt
    assert "earlier claim" in b.gate.await_args.args[0]
    assert b.gate.await_args.kwargs["contacts"][0]["uri"] == URI
    assert b.review.await_args.args[2]["record"]["embed"] == QUOTE
    assert b.writes[0]["embed"]["record"]["cid"] == "verified"
    assert b.writes[0]["embed"]["record"]["uri"] == URI
    assert b.writes[0]["$type"] == COL
    assert "already attempted" in await b.create(embed=QUOTE)
    assert len(b.writes) == 1


async def test_thread_refs_and_mute_check_before_send(boundary):
    b = boundary
    b.ctx.deps.notifications_context = {
        URI: {"cid": "parent", "root_uri": NEW, "root_cid": "root"}
    }
    assert "published" in await b.create(reply={"parent": {"uri": URI}})
    b.mute.assert_awaited_once_with(NEW)
    assert b.writes[0]["reply"]["root"]["cid"] == "root"
    assert b.writes[0]["reply"]["parent"]["cid"] == "parent"
    assert "refused" in await b.create(
        reply={"parent": {"uri": URI}, "root": {"uri": URI}}
    )
    assert len(b.writes) == 1


@pytest.mark.parametrize(
    "fields",
    [
        {
            "facets": [
                {
                    "features": [
                        {
                            "$type": "app.bsky.richtext.facet#mention",
                            "did": "did:plc:stranger",
                        }
                    ]
                }
            ]
        },
        {"embed": {"$type": "app.bsky.embed.external"}},
        {"embed": {**QUOTE, "record": {"uri": URI, "cid": "stale"}}},
        {"$type": "app.bsky.feed.like"},
        {"reply": {"parent": {"uri": "at://did:plc:stranger/town.delve.feed.post/a"}}},
    ],
)
async def test_unverified_fields_never_reach_server(boundary, fields):
    assert "refused" in await boundary.create(**fields)
    assert not boundary.writes


async def test_review_and_policy_are_independent(boundary):
    b = boundary
    b.review.return_value = "withheld"
    assert await b.create() == "withheld"
    b.gate.assert_not_awaited()
    b.review.return_value = None
    b.gate.return_value = ("blocked", "")
    assert await b.create() == "blocked"
    assert not b.writes


async def test_update_never_forwards_unconditional_merge(boundary):
    raw = AsyncMock()
    result = await mcp_guard.make_mcp_guard("pdsx")(
        boundary.ctx, raw, "update_record", {"uri": URI, "updates": {"text": "change"}}
    )
    assert "this run" in result
    raw.assert_not_called()


async def test_override_stops_an_approved_write_at_delivery(boundary):
    boundary.override.side_effect = [
        {"active": False},
        {"active": False},
        {"active": True, "message": "hold"},
    ]
    assert "override" in await boundary.create()
    boundary.gate.assert_awaited_once()
    assert not boundary.writes


async def test_permissioned_sources_still_get_export_review(boundary, monkeypatch):
    review = AsyncMock(return_value="private source")
    monkeypatch.setattr(export_guard, "review", review)
    boundary.ctx.deps.permissioned.append(
        export_guard.Permissioned("private note", "private", frozenset())
    )
    assert await boundary.create() == "private source"
    review.assert_awaited_once()
    boundary.gate.assert_not_called()
    assert not boundary.writes
