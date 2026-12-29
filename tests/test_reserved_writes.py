from unittest.mock import AsyncMock

import pytest
from fastmcp import FastMCP
from pydantic_ai import RunContext
from pydantic_ai.mcp import MCPToolset
from pydantic_ai.models.test import TestModel
from pydantic_ai.usage import RunUsage

from bot.core import mcp_guard
from bot.tools import PhiDeps


@pytest.mark.parametrize(
    ("collection", "route"),
    [
        ("app.bsky.graph.follow", "follow_user"),
        ("io.zzstoatzz.phi.mentionConsent", "manage_account"),
        ("wtf.cee.topchicken.order", "place_chicken_trade"),
    ],
)
async def test_reserved_collections_never_reach_raw_transport(
    monkeypatch, collection, route
):
    monkeypatch.setattr(
        mcp_guard, "get_override", AsyncMock(return_value={"active": False})
    )
    server = FastMCP("pdsx")
    writes = []

    @server.tool
    def create_record(collection: str, record: dict) -> str:
        writes.append(collection)
        return "sent"

    @server.tool
    def update_record(uri: str, updates: dict) -> str:
        writes.append(uri)
        return "sent"

    @server.tool
    def delete_record(uri: str) -> str:
        writes.append(uri)
        return "sent"

    @server.tool
    def list_records(collection: str) -> str:
        return "read"

    ctx = RunContext(deps=PhiDeps("reader.test"), model=TestModel(), usage=RunUsage())
    async with MCPToolset(
        server, process_tool_call=mcp_guard.make_mcp_guard("pdsx", "cycle")
    ) as ts:
        tools = await ts.get_tools(ctx)
        assert "read" in str(
            await ts.call_tool(
                "list_records", {"collection": collection}, ctx, tools["list_records"]
            )
        )
        args = [
            (
                "create_record",
                {"collection": collection, "record": {"$type": collection}},
            )
        ]
        for prefix in ("", "at://did:plc:phi/"):
            uri = f"{prefix}{collection}/self"
            args.extend(
                [
                    ("update_record", {"uri": uri, "updates": {"text": "x"}}),
                    ("delete_record", {"uri": uri}),
                ]
            )
        for verb, payload in args:
            result = await ts.call_tool(verb, payload, ctx, tools[verb])
            assert route in str(result)
    assert not writes
