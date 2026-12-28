import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from pydantic_ai import Agent
from pydantic_ai.messages import ModelResponse, TextPart, ToolCallPart
from pydantic_ai.models.function import FunctionModel

from bot.agent import validate_completion
from bot.config import settings
from bot.core import operator_reports as reports
from bot.core.inbound import InboundMessage, Reaction, ReactionCapability
from bot.tools import PhiDeps
from bot.tools import operator_reports as tools

OWNER = settings.owner_did
PHI = "did:plc:phi"
EMOJI = "👩🏽‍💻"


@pytest.fixture(autouse=True)
def journal(tmp_path, monkeypatch):
    monkeypatch.setattr(reports, "JOURNAL", tmp_path / "reports.sqlite3")
    monkeypatch.setattr(
        tools, "get_override", AsyncMock(return_value={"active": False})
    )
    monkeypatch.setattr(
        tools, "check_action", AsyncMock(return_value={"verdict": "allow"})
    )


def deps(capability):
    return PhiDeps(
        "owner",
        private_message_id="batch",
        private_message_context="private",
        dm_reactions=capability,
    )


@pytest.mark.parametrize(
    "private,enabled", [(True, True), (True, False), (False, True)]
)
async def test_actual_model_surface_and_completion(private, enabled):
    send = AsyncMock()
    capability = ReactionCapability(frozenset({"m"}), send)
    context = deps(capability if enabled else None)
    if not private:
        context.private_message_id = ""
    calls = []

    async def model(messages, info):
        offered = {t.name for t in info.function_tools}
        assert ("react_operator_dm" in offered) == (private and enabled)
        if not calls and private and enabled:
            schema = next(
                t.parameters_json_schema
                for t in info.function_tools
                if t.name == "react_operator_dm"
            )
            assert schema["properties"]["message_id"]["enum"] == ["m"]
            calls.append(1)
            return ModelResponse(
                parts=[
                    ToolCallPart(
                        "react_operator_dm", {"message_id": "m", "emoji": EMOJI}
                    )
                ]
            )
        return ModelResponse(parts=[TextPart("SILENT")])

    agent = Agent(FunctionModel(model), deps_type=PhiDeps)
    tools.register(agent)
    agent.output_validator(validate_completion)
    result = await agent.run("test", deps=context)
    if private and enabled:
        assert result.output == "sent"
        send.assert_awaited_once_with("m", EMOJI)
        judge = tools.check_action
        assert isinstance(judge, AsyncMock) and judge.await_args
        assert judge.await_args.kwargs["provenance"] == "private"
        assert EMOJI in judge.await_args.kwargs["action"]
    else:
        send.assert_not_awaited()


async def test_bluesky_target_bound_to_verified_conversation(monkeypatch):
    with reports.connect() as db:
        db.execute("INSERT INTO reports VALUES ('alert',1,'sent','c','report',1,NULL)")
    client = Mock(me=SimpleNamespace(did=PHI))
    monkeypatch.setattr(reports.bot_client, "client", client)
    api = Mock()
    monkeypatch.setattr(reports, "chat", lambda: api)
    available = api.get_convo_availability.return_value
    available.convo.id = "c"

    def message(id, author):
        return SimpleNamespace(
            id=id,
            text="hello",
            sender=SimpleNamespace(did=author),
            sent_at="1970-01-01T00:00:02Z",
        )

    api.get_messages.return_value = SimpleNamespace(
        messages=[message("m", OWNER), message("self", PHI)], cursor=None
    )
    available.can_chat = False
    turn = await reports.incoming_messages()
    assert turn and turn.reactions is None
    available.can_chat = True
    turn = await reports.incoming_messages()
    assert turn and turn.reactions and turn.reactions.targets == {"m"}
    api.add_reaction.return_value.message.id = "m"
    await reports.respond("m", reaction=turn.reactions, target="m", emoji=EMOJI)
    api.add_reaction.assert_called_once_with(
        {"convo_id": "c", "message_id": "m", "value": EMOJI}
    )
    api.send_message.assert_not_called()
    api.get_messages.return_value.messages.insert(0, message("later", OWNER))
    retry = await reports.incoming_messages()
    assert retry and retry.ids == ["later"]


@pytest.mark.parametrize(
    "case", ["foreign", "override", "denied", "multi", "text", "unavailable"]
)
async def test_guards(monkeypatch, case):
    send = AsyncMock()
    agent = Agent(deps_type=PhiDeps)
    tools.register(agent)
    tool = agent._function_toolset.tools["react_operator_dm"].function
    if case == "override":
        monkeypatch.setattr(
            tools,
            "get_override",
            AsyncMock(return_value={"active": True, "message": "hold"}),
        )
    if case == "denied":
        monkeypatch.setattr(
            tools, "check_action", AsyncMock(return_value={"verdict": "block"})
        )
    capability = ReactionCapability(frozenset({"m"}), send)
    ctx = Mock(deps=deps(None if case == "unavailable" else capability))
    result = await tool(
        ctx,
        "other" if case == "foreign" else "m",
        {"multi": "👍👍", "text": "yes"}.get(case, EMOJI),
    )
    assert "error" in result
    send.assert_not_awaited()
    assert reports.response_state("batch") == "not-sent"


async def test_timeout_blocks_fallback_and_retry(monkeypatch):
    text = AsyncMock()
    monkeypatch.setattr(reports, "_send_text", text)
    send = AsyncMock(side_effect=TimeoutError)
    capability = ReactionCapability(frozenset({"m"}), send)

    async def react():
        return await reports.respond("b", reaction=capability, target="m", emoji=EMOJI)

    with pytest.raises(TimeoutError):
        await react()
    assert (await react())["state"] == "uncertain"
    assert "error" in await reports.respond("b", text="fallback")
    send.assert_awaited_once()
    text.assert_not_awaited()


async def test_text_and_reaction_share_one_slot(monkeypatch):
    text = AsyncMock()
    monkeypatch.setattr(reports, "_send_text", text)
    send = AsyncMock()
    capability = ReactionCapability(frozenset({"m"}), send)
    results = await asyncio.gather(
        reports.respond("b", text="hey"),
        reports.respond("b", reaction=capability, target="m", emoji=EMOJI),
    )
    assert sum("error" in r for r in results) == 1
    assert text.await_count + send.await_count == 1


def test_overflow_and_echo():
    history = [InboundMessage("fake", str(i), PHI, i, "old") for i in range(100)]
    reports.select_turn(history, PHI, "c")
    for m in history[:7]:
        m.reactions.append(Reaction(m.id, OWNER, "👍"))
    history[8].reactions.append(Reaction("8", PHI, "👍"))
    for i, n in enumerate([5, 2, 0]):
        history.append(InboundMessage("fake", f"new{i}", OWNER, 101 + i, "hello"))
        view, ids = reports.select_turn(history, PHI, "c")
        assert (
            sum(r.get("fresh", False) for m in view for r in m.get("reactions", []))
            == n
        )
        reports.mark_messages_handled(ids)
