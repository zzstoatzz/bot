"""Exercise the public writer contract through Pydantic AI's MCP transport."""

import json
from datetime import datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from fastmcp import FastMCP
from pydantic_ai import Agent, RunContext
from pydantic_ai.mcp import MCPToolset
from pydantic_ai.models.test import TestModel
from pydantic_ai.usage import RunUsage

from bot.agent import PhiAgent
from bot.core import chicken_strategy, mcp_guard, persona, personality, record_writes
from bot.tools import PhiDeps, posting, register_all

PROFILE = record_writes.PROFILE
VOICE = personality.COLLECTION
STANCE = persona.PERSONA_COLLECTION
RULE = chicken_strategy.COLLECTION
DID = "did:plc:phi"
REVISION = {"text": "Patient reader", "reason": "Try slower reading"}
STRATEGY = {
    "summary": "Read closely",
    "applies_when": "A new round",
    "body": "Wait for sufficient evidence.",
}


def create(collection, record, rkey=None):
    return "create_record", {"collection": collection, "rkey": rkey, "record": record}


def update(collection, updates, rkey="self"):
    return "update_record", {"uri": f"{collection}/{rkey}", "updates": updates}


def delete(collection, rkey="self"):
    return "delete_record", {"uri": f"{collection}/{rkey}"}


@pytest.fixture
async def route(monkeypatch):
    records = {
        f"{PROFILE}/self": {
            "description": "original",
            "avatar": {"ref": "blob"},
            "labels": {"values": [{"val": "bot"}]},
            "futureField": 42,
            "pinnedPost": {"uri": "pinned"},
        },
        f"{STANCE}/self": {
            "text": "old",
            "adoptedAt": "2026-08-07T06:23:09Z",
            "expiresAt": "2026-08-10T06:23:09Z",
            "createdAt": "2026-08-07T06:23:09Z",
        },
        f"{RULE}/rule-old": {**STRATEGY, "game": "topchicken", "retired": False},
    }
    repo = Mock()

    def get(params):
        key = f"{params['collection']}/{params['rkey']}"
        return SimpleNamespace(value=records[key], cid="first")

    repo.get_record.side_effect = get
    client = Mock(me=SimpleNamespace(did=DID, handle="phi.test"))
    client.com.atproto.repo = repo
    monkeypatch.setattr(mcp_guard.bot_client, "client", client)
    monkeypatch.setattr(
        mcp_guard, "get_override", AsyncMock(return_value={"active": False})
    )
    monkeypatch.setattr(posting, "_recent_own_posts", lambda: "")
    judge = AsyncMock(return_value={"verdict": "allow"})
    monkeypatch.setattr(posting, "check_action", judge)
    monkeypatch.setattr(persona, "_cache", {"text": "stale", "until": float("inf")})
    server = FastMCP("pdsx")
    writes = []

    @server.tool
    def create_record(collection: str, record: dict, rkey: str | None = None) -> str:
        writes.append((collection, rkey, record))
        return "created"

    @server.tool
    def update_record(uri: str, updates: dict) -> str:
        key = uri.removeprefix(f"at://{DID}/")
        assert key != uri
        records[key].update(updates)
        writes.append((key, updates, dict(records[key])))
        return "updated"

    @server.tool
    def delete_record(uri: str) -> str:
        writes.append((uri, None, None))
        return "dropped"

    ctx = RunContext(deps=PhiDeps("reader.test"), model=TestModel(), usage=RunUsage())
    async with MCPToolset(
        server, process_tool_call=mcp_guard.make_mcp_guard("pdsx", "cycle")
    ) as ts:
        tools = await ts.get_tools(ctx)

        async def run(call):
            verb, args = call
            return str(await ts.call_tool(verb, args, ctx, tools[verb]))

        yield SimpleNamespace(
            run=run, writes=writes, records=records, judge=judge, repo=repo, ctx=ctx
        )


async def test_refresh_keeps_profile_and_schedule(route):
    agent = Mock(spec=PhiAgent)
    agent.memory = None
    agent._run_agent = AsyncMock()
    await PhiAgent.process_bio(agent, review_images=True)
    assert agent._run_agent.await_args is not None
    prompt = agent._run_agent.await_args.kwargs["prompt"]
    assert all(
        k in prompt
        for k in (
            "self-presentation",
            "update_record",
            "inspect_record_media",
            "get_record",
        )
    )
    original = dict(route.records[f"{PROFILE}/self"])
    patch = {"description": "x" * 256}
    assert "updated" in await route.run(update(PROFILE, patch))
    assert route.writes[0][1:] == (patch, {**original, **patch})
    action = json.loads(route.judge.await_args.kwargs["action"])
    assert action["before"] == original and action["after"] == route.writes[0][-1]
    assert route.judge.await_args.kwargs["tool"] == "write_bio"
    assert "updated" in await route.run(update(PROFILE, {"banner": {"ref": "blob"}}))
    assert route.records[f"{PROFILE}/self"]["description"] == patch["description"]


async def test_revisions_are_unkeyed_and_append_only(route):
    for text in ("first", "second"):
        assert "created" in await route.run(create(VOICE, {**REVISION, "text": text}))
        coll, key, record = route.writes[-1]
        assert coll == record["$type"] == VOICE and key is None
        assert record["text"] == text and record["createdAt"]
        assert json.loads(route.judge.await_args.kwargs["action"])["after"] == record
    assert len(route.writes) == 2


async def test_persona_stamps_and_invalidation(route):
    assert "updated" in await route.run(update(STANCE, {"text": "new", "days": 7}))
    patch = route.writes[-1][1]
    stored = route.records[f"{STANCE}/self"]
    assert "days" not in stored
    assert stored["createdAt"] == "2026-08-07T06:23:09Z"
    assert stored["adoptedAt"] != stored["createdAt"]
    assert stored["expiresAt"] != "2026-08-10T06:23:09Z"
    assert json.loads(route.judge.await_args.kwargs["action"])["after"] == stored
    assert datetime.fromisoformat(patch["expiresAt"]) - datetime.fromisoformat(
        patch["adoptedAt"]
    ) == timedelta(days=7)
    assert not persona._cache["text"]
    assert "dropped" in await route.run(delete(STANCE))
    assert (
        json.loads(route.judge.await_args.kwargs["action"])["before"]["text"] == "new"
    )


async def test_rule_creation_and_retirement(route):
    assert "created" in await route.run(create(RULE, STRATEGY, "rule-test"))
    new = route.writes[-1][-1]
    assert new["rule_id"] == "rule-test" and new["game"] == "topchicken"
    assert new["updatedAt"] and not new["retired"]
    assert "updated" in await route.run(update(RULE, {"retired": True}, "rule-old"))
    old = route.writes[-1][-1]
    assert (
        old["retired"]
        and old["body"] == STRATEGY["body"]
        and old["rule_id"] == "rule-old"
    )


@pytest.mark.parametrize(
    "call",
    [
        update(PROFILE, {"description": "x" * 257}),
        update(PROFILE, {"description": 1}),
        update(PROFILE, {"labels": {}}),
        delete(PROFILE),
        create(PROFILE, {"description": "new"}, "self"),
        create(VOICE, REVISION, "custom"),
        create(VOICE, {**REVISION, "reason": " "}),
        create(VOICE, {**REVISION, "text": "x" * 6001}),
        create(VOICE, {**REVISION, "createdAt": "forged"}),
        update(VOICE, REVISION),
        delete(VOICE),
        create(STANCE, {"text": "x"}, "other"),
        update(STANCE, {"text": "x" * 601}),
        update(STANCE, {"text": " "}),
        update(STANCE, {"text": "abc", "expiresAt": "never"}),
        *(update(STANCE, {"text": "x", "days": d}) for d in [0, 8, True, 1.2]),
        create(RULE, STRATEGY, "topchicken"),
        create(RULE, {**STRATEGY, "rule_id": "rule-x"}, "rule-y"),
        update(RULE, {"game": "other"}, "rule-old"),
        delete(RULE, "rule-old"),
        (
            "update_record",
            {
                "uri": f"at://did:plc:other/{PROFILE}/self",
                "updates": {"description": "hello"},
            },
        ),
    ],
)
async def test_contract_refusals(route, call):
    assert "refused" in await route.run(call)
    route.judge.assert_not_awaited()
    assert not route.writes


@pytest.mark.parametrize(
    "call",
    [
        update(PROFILE, {"description": "new"}),
        create(VOICE, REVISION),
        delete(STANCE),
        create(RULE, STRATEGY, "rule-new"),
    ],
)
async def test_public_actions_stop_on_refusal_or_outage_or_pause(
    route, call, monkeypatch
):
    route.judge.return_value = {"verdict": "block", "reason": "private"}
    await route.run(call)
    route.judge.side_effect = TimeoutError
    await route.run(call)
    assert route.judge.await_count == 2
    route.judge.side_effect = None
    route.judge.return_value = {"verdict": "allow"}
    monkeypatch.setattr(
        mcp_guard,
        "get_override",
        AsyncMock(side_effect=[{"active": False}, {"active": True, "message": "hold"}]),
    )
    assert "hold" in await route.run(call)
    assert not route.writes


async def test_changed_revision_stops_delivery(route):
    route.repo.get_record.side_effect = [
        SimpleNamespace(value={"description": "old"}, cid=cid) for cid in ("v1", "v2")
    ]
    assert "changed during review" in await route.run(
        update(PROFILE, {"description": "new"})
    )
    assert not route.writes


def test_no_native_writer_is_offered():
    agent = Agent(TestModel(), deps_type=PhiDeps)
    register_all(agent)
    assert not set(record_writes.REVIEW_KEYS.values()).intersection(
        agent._function_toolset.tools
    )


async def test_profile_dispatch_failure_never_claims_success(route, monkeypatch):
    send = AsyncMock(side_effect=TimeoutError)
    guard = mcp_guard.make_mcp_guard("pdsx", "bio rewrite")
    result = await guard(route.ctx, send, *update(PROFILE, {"description": "new"}))
    assert "outcome is unknown" in result
    send.assert_awaited_once()


async def test_persona_cache_ends_at_expiry(monkeypatch):
    expiry = datetime.now().astimezone() + timedelta(seconds=15)
    value = {"text": "temp", "expiresAt": expiry.isoformat()}
    monkeypatch.setattr(persona, "_cache", {"text": "", "until": 0.0})
    bot = Mock(authenticate=AsyncMock())
    bot.client.com.atproto.repo.get_record.return_value = SimpleNamespace(value=value)
    assert "temp" in await persona.get_persona_block(bot)
    assert persona._cache["until"] == expiry.timestamp()


@pytest.mark.parametrize(
    ("collection", "fields", "key", "limit", "rkey"),
    [
        (PROFILE, {}, "description", 256, "self"),
        (VOICE, REVISION, "text", 6000, ""),
        (VOICE, REVISION, "reason", 1000, ""),
        (STANCE, {}, "text", 600, "self"),
        (RULE, STRATEGY, "summary", 250, "rule-check"),
        (RULE, STRATEGY, "applies_when", 500, "rule-check"),
        (RULE, STRATEGY, "body", 3000, "rule-check"),
    ],
)
def test_authored_text_boundaries(collection, fields, key, limit, rkey):
    for length in range(limit - 2, limit + 3):
        text = ("ϕ🟢" * limit)[:length]
        args = {**fields, key: text}
        verb = "update_record" if collection == PROFILE else "create_record"
        if length <= limit:
            assert (
                record_writes.normalize(collection, rkey, verb, args, None)[key] == text
            )
        else:
            with pytest.raises(ValueError):
                record_writes.normalize(collection, rkey, verb, args, None)
