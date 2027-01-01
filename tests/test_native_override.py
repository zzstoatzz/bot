import json
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from unittest.mock import AsyncMock
from urllib.parse import parse_qs, urlparse

import pytest
from atproto import Client, models
from pydantic_ai import Agent, RunContext, RunUsage
from pydantic_ai.models.test import TestModel

from bot.config import settings
from bot.core import identity, mcp_guard, mentionable, override, self_record
from bot.core.atproto_client import BotClient
from bot.tools import bluesky, feeds, goals, posting
from bot.tools import self_record as self_tools
from bot.tools._helpers import PhiDeps

DID = "did:plc:phi"


@pytest.fixture
def pds(monkeypatch):
    state: dict = {"active": True, "message": "hold public writes", "requests": []}

    class Handler(BaseHTTPRequestHandler):
        def respond(self, body):
            data = json.dumps(body).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            url = urlparse(self.path)
            query = parse_qs(url.query)
            state["requests"].append((url.path, query))
            collection = query.get("collection", [""])[0]
            if url.path.endswith("listRecords"):
                self.respond({"records": []})
            else:
                value = (
                    {"active": state["active"], "message": state["message"]}
                    if collection == override.COLLECTION
                    else {"self": "I read closely."}
                )
                self.respond(
                    {
                        "uri": f"at://{DID}/{collection}/self",
                        "cid": "bafyreitest",
                        "value": value,
                    }
                )

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            state["requests"].append((self.path, body))
            self.respond(
                {
                    "uri": f"at://{DID}/io.zzstoatzz.phi.persona/self",
                    "cid": "bafyreitest",
                }
            )

        def log_message(self, format, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    url = f"http://127.0.0.1:{server.server_port}"
    monkeypatch.setattr(identity, "pds_for", AsyncMock(return_value=url))
    monkeypatch.setattr(override, "_cache", {"override": None, "fetched_at": 0.0})
    monkeypatch.setattr(self_record, "_cache", {"text": "", "fetched_at": 0.0})
    bot = BotClient.__new__(BotClient)
    bot.client = Client(base_url=url)
    bot.client.me = models.AppBskyActorDefs.ProfileViewDetailed(
        did=DID, handle="phi.test"
    )
    bot._authenticated = True
    for module in (bluesky, feeds, goals, self_tools, mentionable, mcp_guard):
        monkeypatch.setattr(module, "bot_client", bot)
    yield state
    server.shutdown()
    server.server_close()
    thread.join()


def tool(name):
    agent = Agent("test")
    goals.register(agent)
    self_tools.register(agent)
    bluesky.register(agent)
    feeds.register(agent)
    return agent._function_toolset.tools[name].function


def context():
    return RunContext(
        deps=PhiDeps(author_handle=settings.owner_handle),
        model=TestModel(),
        usage=RunUsage(),
    )


@pytest.mark.parametrize(
    "name,args",
    [
        (
            "propose_goal_change",
            {"title": "Read", "description": "Read sources", "metabolism": "weekly"},
        ),
        ("propose_goal_change", {"rkey": "one", "retire": True}),
        (
            "update_goal_progress",
            {
                "rkey": "one",
                "current_state": "reading",
                "next_step": "compare",
                "last_step": "read",
            },
        ),
        ("write_self", {"text": "I read closely."}),
        ("follow_user", {"handle": "source.test", "subscribe_posts": True}),
        ("manage_account", {"setting": "labels", "action": "add", "value": "bot"}),
        ("manage_account", {"setting": "labels", "action": "remove", "value": "bot"}),
        (
            "manage_account",
            {"setting": "mentionable", "action": "add", "value": "friend.test"},
        ),
        (
            "manage_account",
            {"setting": "mentionable", "action": "remove", "value": "friend.test"},
        ),
    ],
)
async def test_public_writes_stop_at_operator_record(pds, name, args):
    ctx = context()
    ctx.deps.run_cache["write_self_review"] = "shown"
    result = await tool(name)(ctx, **args)
    assert "hold public writes" in result
    assert "was not performed" in result
    assert pds["requests"] == [
        (
            "/xrpc/com.atproto.repo.getRecord",
            {
                "repo": [settings.owner_did],
                "collection": [override.COLLECTION],
                "rkey": ["self"],
            },
        )
    ]


async def test_reads_and_self_review_remain_available(pds):
    assert "no goals set" == await tool("list_goals")(context())
    result = await tool("write_self")(context(), "new draft")
    assert "not written yet" in result
    assert "I read closely." in result
    assert all(override.COLLECTION not in str(request) for request in pds["requests"])
    assert all(
        path.endswith(("getRecord", "listRecords")) for path, _ in pds["requests"]
    )


async def test_persona_remains_phi_owned_and_expiring_when_override_lifts(
    pds, monkeypatch
):
    ctx = context()
    ctx.deps.author_handle = "not-the-operator.test"
    guard = mcp_guard.make_mcp_guard("pdsx", "cycle")
    judge = AsyncMock(return_value=(None, ""))
    monkeypatch.setattr(posting, "_policy_gate", judge)
    send = AsyncMock(return_value="sent")
    create = {
        "collection": "io.zzstoatzz.phi.persona",
        "rkey": "self",
        "record": {"text": "A patient reader."},
    }
    drop = {"uri": "io.zzstoatzz.phi.persona/self"}
    for verb, args in [("create_record", create), ("delete_record", drop)]:
        assert "hold public writes" in await guard(ctx, send, verb, args)
    send.assert_not_awaited()
    judge.assert_not_awaited()
    pds["active"] = False
    monkeypatch.setattr(override, "_cache", {"override": None, "fetched_at": 0.0})
    assert await guard(ctx, send, "create_record", create) == "sent"
    assert send.await_args is not None
    record = send.await_args.args[1]["record"]
    assert datetime.fromisoformat(record["expiresAt"]) - datetime.fromisoformat(
        record["adoptedAt"]
    ) == timedelta(days=3)
    assert await guard(ctx, send, "delete_record", drop) == "sent"
    assert judge.await_count == 2


async def test_goal_retirement_is_owner_gated_and_revision_checked(pds):
    pds["active"] = False
    change = tool("propose_goal_change")
    ctx = context()
    ctx.deps.author_handle = "other.test"
    assert "only @" in await change(ctx, rkey="one", retire=True)
    assert not pds["requests"]
    assert "goal retired" in await change(context(), rkey="one", retire=True)
    path, body = pds["requests"][-1]
    assert path.endswith("putRecord")
    assert body["swapRecord"] == "bafyreitest"
    assert body["record"]["retired_at"]


async def test_scheduled_goal_review_cannot_expand_its_own_authority(pds, monkeypatch):
    change = tool("propose_goal_change")
    ctx = context()
    ctx.deps.author_handle = ""
    ctx.deps.goal_review = True
    assert "only @" in await change(ctx, rkey="one", complete=True)
    assert "only @" in await change(
        ctx, title="one", description="two", metabolism="three"
    )
    assert not pds["requests"]
    assert "hold public writes" in await change(ctx, rkey="one", retire=True)
    pds["active"] = False
    monkeypatch.setattr(override, "_cache", {"override": None, "fetched_at": 0.0})
    assert "failed" in await change(
        ctx, rkey="one", retire=True, expires_at="2020-01-01T00:00:00Z"
    )
    monkeypatch.setattr(
        goals.goals,
        "get_goal",
        AsyncMock(
            return_value=(
                {"kind": "goal", "expires_at": "2020-01-01T00:00:00Z"},
                "oldcid",
            )
        ),
    )
    assert "goal retired" in await change(ctx, rkey="one", retire=True)
    path, body = pds["requests"][-1]
    assert path.endswith("putRecord") and body["swapRecord"] == "oldcid"
    assert body["record"]["closed_by"] == DID
