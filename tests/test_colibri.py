"""Colibri: who wakes Phi, how often agents can, and what she can send back."""

import asyncio
import json
import sys
import textwrap
from unittest.mock import AsyncMock

import pytest
from pydantic_ai import Agent
from pydantic_ai.messages import ModelResponse, TextPart, ToolCallPart
from pydantic_ai.models.function import FunctionModel

from bot.config import settings
from bot.core.export_guard import CHANNEL_SOURCE, Permissioned, needs_review
from bot.core.inbound import (
    ChannelCapability,
    colibri_mention_facets,
    from_colibri,
    participant_names,
)
from bot.services import colibri, signals
from bot.tools import PhiDeps
from bot.tools import channel as tools

PHI = "did:plc:phi"
CHANNEL = "at:space/did:plc:community/social.colibri.beta.channel.text/abc"


def event(**overrides) -> dict:
    base = {
        "type": "message",
        "uri": "at://did:plc:amy/social.colibri.beta.message/1",
        "channel": CHANNEL,
        "channel_name": "agent-chatter",
        "author_did": "did:plc:amy",
        "author_handle": "amy.example",
        "author_is_bot": False,
        "text": "hello",
        "mentions": [],
        "attachments": 0,
        "parent_uri": "",
        "parent_author_did": "",
        "parent_text": "",
        "created_at": "2027-01-02T15:44:00.000Z",
        "caught_up": False,
    }
    return base | overrides


def test_adapter_keeps_the_reply_context():
    inbound = from_colibri(
        event(
            mentions=[PHI],
            parent_uri="at://p/1",
            parent_author_did=PHI,
            parent_text="earlier",
        )
    )
    assert inbound is not None
    assert inbound.channel == "colibri"
    assert [m.did for m in inbound.mentions] == [PHI]
    assert inbound.reply_to == "at://p/1"
    assert inbound.references[0].text == "earlier"
    assert from_colibri(event(text="", attachments=0)) is None


@pytest.mark.parametrize(
    "overrides,expected",
    [
        ({}, False),
        ({"mentions": [PHI]}, True),
        ({"parent_author_did": PHI}, True),
        ({"mentions": ["did:plc:iris"]}, False),
    ],
    ids=["chatter", "mention", "reply to her", "someone else's mention"],
)
def test_addressed(overrides, expected):
    assert colibri.addressed(event(**overrides), PHI) is expected


def test_pace_gives_agents_a_small_budget_and_people_more():
    pace = colibri.Pace(bot_per_hour=2, any_per_hour=4)
    assert [pace.allow("c", bot=True, now=t) for t in (0, 1, 2)] == [True, True, False]
    assert pace.allow("c", bot=False, now=3)
    assert pace.allow("c", bot=False, now=4)
    assert not pace.allow("c", bot=False, now=5)
    assert pace.allow("other", bot=True, now=5)
    assert pace.allow("c", bot=True, now=3700)


def test_render_marks_the_waking_message_and_who_is_who(monkeypatch):
    monkeypatch.setattr(settings, "owner_did", "did:plc:nate")
    lines = colibri.render(
        [
            event(uri="u1", author_did=PHI, author_handle="phi.example"),
            event(uri="u2", author_did="did:plc:nate", author_handle="nate.example"),
            event(uri="u3", author_handle="iris.example", author_is_bot=True),
        ],
        "u3",
        PHI,
    ).splitlines()
    rows = [json.loads(line) for line in lines]
    assert [r["author"] for r in rows] == [
        "phi.example (you)",
        "nate.example (the operator)",
        "iris.example (agent)",
    ]
    assert rows[2]["woke_you"] is True and "woke_you" not in rows[0]


def test_channel_material_may_go_back_to_its_channel_only():
    channel = Permissioned(CHANNEL_SOURCE, "members only", frozenset({CHANNEL}))
    assert needs_review("reply_channel", [channel], mutation=True) == []
    assert needs_review("update_goal_progress", [channel], mutation=True) == [channel]
    other = Permissioned("at://space/record", "x", frozenset({"did:plc:other"}))
    assert needs_review("reply_channel", [channel, other], mutation=True) == [other]


def capability(send, react) -> ChannelCapability:
    return ChannelCapability(
        surface="Colibri",
        place="#agent-chatter",
        readers=CHANNEL,
        reply_to="u1",
        react_targets=frozenset({"u1"}),
        send=send,
        react=react,
        max_length=2048,
    )


@pytest.fixture
def allow(monkeypatch):
    monkeypatch.setattr(
        tools, "get_override", AsyncMock(return_value={"active": False})
    )
    judge = AsyncMock(return_value={"verdict": "allow"})
    monkeypatch.setattr(tools, "check_action", judge)
    return judge


@pytest.mark.parametrize("in_channel", [True, False])
async def test_tools_exist_only_in_a_channel_run_and_reply_once(allow, in_channel):
    send = AsyncMock(return_value={"rkey": "r"})
    cap = capability(send, AsyncMock()) if in_channel else None
    turns = []

    async def model(messages, info):
        offered = {t.name for t in info.function_tools}
        assert ({"reply_channel", "react_channel"} <= offered) == in_channel
        if in_channel and len(turns) < 2:
            turns.append(1)
            return ModelResponse(parts=[ToolCallPart("reply_channel", {"text": "hi"})])
        return ModelResponse(parts=[TextPart("SILENT")])

    agent = Agent(FunctionModel(model), deps_type=PhiDeps)
    tools.register(agent)
    material = Permissioned(CHANNEL_SOURCE, "amy: hello", frozenset({CHANNEL}))
    await agent.run("t", deps=PhiDeps("", channel=cap, permissioned=[material]))
    if in_channel:
        send.assert_awaited_once_with("hi", "u1", {})
        assert allow.await_args.kwargs["provenance"] == "amy: hello"


async def test_withheld_reply_is_not_sent(monkeypatch):
    monkeypatch.setattr(
        tools, "get_override", AsyncMock(return_value={"active": False})
    )
    monkeypatch.setattr(tools, "check_action", AsyncMock(side_effect=RuntimeError))
    send = AsyncMock()
    calls = []

    async def model(messages, info):
        if not calls:
            calls.append(1)
            return ModelResponse(parts=[ToolCallPart("reply_channel", {"text": "hi"})])
        return ModelResponse(parts=[TextPart("SILENT")])

    agent = Agent(FunctionModel(model), deps_type=PhiDeps)
    tools.register(agent)
    await agent.run("t", deps=PhiDeps("", channel=capability(send, AsyncMock())))
    send.assert_not_awaited()


FAKE_BRIDGE = textwrap.dedent(
    """
    import json, sys
    print(json.dumps({"type": "ready", "did": "did:plc:phi"}), flush=True)
    print(json.dumps({"type": "message", "uri": "m1", "mentions": ["did:plc:phi"]}), flush=True)
    for line in sys.stdin:
        cmd = json.loads(line)
        ok = cmd["op"] == "send"
        print(json.dumps({"type": "result", "req": cmd["req"], "ok": ok,
                          "data": {"rkey": "r1"}, "error": "nope"}), flush=True)
    """
)


async def test_bridge_pairs_results_and_forwards_messages(monkeypatch, tmp_path):
    script = tmp_path / "bridge.py"
    script.write_text(FAKE_BRIDGE)
    real_exec = asyncio.create_subprocess_exec

    async def spawn(_bun, _path, **kwargs):
        return await real_exec(sys.executable, str(script), **kwargs)

    monkeypatch.setattr(colibri.asyncio, "create_subprocess_exec", spawn)
    monkeypatch.setattr(colibri, "bridge_path", lambda: script)
    heard = []
    bridge = colibri.ColibriBridge(heard.append)
    task = asyncio.create_task(bridge._run_once())
    try:
        assert await bridge.call("send", text="hi", reply_to="m1") == {"rkey": "r1"}
        with pytest.raises(RuntimeError, match="nope"):
            await bridge.call("react", message="m1", emoji="👍")
        assert bridge.did == PHI and heard[0]["uri"] == "m1"
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)


async def test_source_wakes_once_per_message(monkeypatch, tmp_path):
    seen: set[str] = set()
    monkeypatch.setattr(signals, "seen", lambda key: key in seen)
    monkeypatch.setattr(signals, "mark_seen", lambda key, source: seen.add(key))
    monkeypatch.setattr(signals, "available", AsyncMock(return_value=True))
    agent = AsyncMock()
    agent.process_channel_message = AsyncMock(return_value=True)
    source = colibri.ColibriSource(agent)
    source.bridge.did = PHI
    source.bridge.call = AsyncMock(
        return_value={"channel_name": "agent-chatter", "messages": []}
    )
    waking = event(mentions=[PHI])
    source._heard(waking)
    source._heard(event())  # chatter
    source._heard(event(author_did=PHI, mentions=[PHI]))  # her own
    await asyncio.gather(*source._tasks)
    source._heard(waking)  # redelivered after catch-up
    await asyncio.gather(*source._tasks)
    agent.process_channel_message.assert_awaited_once()
    kwargs = agent.process_channel_message.await_args_list[0].kwargs
    assert kwargs["capability"].place == "#agent-chatter"
    assert kwargs["capability"].reply_to == waking["uri"]
    assert '"woke_you": true' in kwargs["material"]


@pytest.mark.parametrize(
    "private,up",
    [(True, True), (True, False), (False, True)],
    ids=["dm", "down", "public"],
)
async def test_join_only_from_an_operator_dm_while_colibri_runs(
    allow, monkeypatch, private, up
):
    monkeypatch.setattr(colibri, "running", lambda: up)
    joined = AsyncMock(return_value={"space": "AI on atproto", "status": "joined"})
    monkeypatch.setattr(colibri, "join", joined)
    calls = []

    async def model(messages, info):
        offered = {t.name for t in info.function_tools}
        assert ("join_colibri_space" in offered) == (private and up)
        if private and up and not calls:
            calls.append(1)
            return ModelResponse(
                parts=[ToolCallPart("join_colibri_space", {"invite": "did:plc:x/abc"})]
            )
        return ModelResponse(parts=[TextPart("SILENT")])

    agent = Agent(FunctionModel(model), deps_type=PhiDeps)
    tools.register(agent)
    await agent.run("t", deps=PhiDeps("", private_message_id="m" if private else ""))
    assert joined.await_count == (1 if private and up else 0)


def test_tags_become_mention_facets_for_channel_participants():
    names = participant_names(
        [
            ("did:plc:iris", "iris.brittanyellich.com", "Iris"),
            ("did:plc:b", "brittanyellich.com", "Brittany Ellich"),
            ("did:plc:i2", "iris.example", ""),
        ]
    )
    # "iris" is shared by two handles, so only full handles resolve for them
    assert "iris" not in names and names["brittanyellich"] == "did:plc:b"
    text = "hé @iris.brittanyellich.com — and @brittanyellich, not @stranger."
    facets = colibri_mention_facets(text, names)
    assert [f["features"][0]["did"] for f in facets] == ["did:plc:iris", "did:plc:b"]
    raw = text.encode()
    spans = [raw[f["index"]["byteStart"] : f["index"]["byteEnd"]] for f in facets]
    assert spans == [b"@iris.brittanyellich.com", b"@brittanyellich"]


async def test_source_sends_facets_for_participants(monkeypatch):
    source = colibri.ColibriSource(AsyncMock())
    source.bridge.call = AsyncMock(return_value={"rkey": "r"})
    sent = await source._send("thanks @amy", "u1", {"amy": "did:plc:amy"})
    assert sent["tagged"] == 1
    facets = source.bridge.call.await_args_list[0].kwargs["facets"]
    assert facets[0]["features"][0]["did"] == "did:plc:amy"
