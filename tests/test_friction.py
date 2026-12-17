from unittest.mock import AsyncMock, Mock

import pytest
from pydantic_ai import Agent
from pydantic_ai.models.test import TestModel

from bot.core.export_guard import Permissioned
from bot.tools import PhiDeps, friction

REPORT = {
    "key": "read_posts.missing_image",
    "obstacle": "The quote hid the attached image.",
    "workaround": "Opened the record directly and recovered the image.",
}


@pytest.fixture
def run(monkeypatch):
    model = TestModel()
    monkeypatch.setattr(model, "gen_tool_args", lambda tool: REPORT)
    agent = Agent(model, deps_type=PhiDeps)
    friction.register(agent)
    event = Mock()
    monkeypatch.setattr(friction, "logfire", Mock(info=event))
    monkeypatch.setattr(
        friction, "get_override", AsyncMock(return_value={"active": False})
    )
    return agent, event


async def test_workaround_in_trace(run):
    agent, event = run
    result = await agent.run("test", deps=PhiDeps(author_handle="phi.test"))
    assert "Nobody was notified" in result.output
    event.assert_called_once_with(
        "phi.friction",
        friction_key=REPORT["key"],
        obstacle=REPORT["obstacle"],
        workaround=REPORT["workaround"],
    )


async def test_override(run, monkeypatch):
    agent, event = run
    monkeypatch.setattr(
        friction,
        "get_override",
        AsyncMock(return_value={"active": True, "message": "hold"}),
    )
    result = await agent.run("test", deps=PhiDeps(author_handle="phi.test"))
    assert "hold" in result.output
    event.assert_not_called()


@pytest.mark.parametrize("private", [True, False])
async def test_unavailable_with_restricted_context(run, private):
    agent, event = run
    deps = PhiDeps(author_handle="phi.test")
    if private:
        deps.private_message_context = "private"
    else:
        deps.permissioned.append(Permissioned("source", "restricted", frozenset()))
    result = await agent.run("test", deps=deps)
    assert "report_friction" not in result.output
    event.assert_not_called()


async def test_permission_changed_after_tool_selection(run, monkeypatch):
    agent, event = run
    deps = PhiDeps(author_handle="phi.test")

    async def check_override():
        deps.permissioned.append(Permissioned("source", "restricted", frozenset()))
        return {"active": False}

    monkeypatch.setattr(friction, "get_override", check_override)
    result = await agent.run("test", deps=deps)
    assert "No friction event" in result.output
    event.assert_not_called()
