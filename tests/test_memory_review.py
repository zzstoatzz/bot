from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from pydantic_ai import Agent
from pydantic_ai.messages import ModelResponse, TextPart, ToolCallPart
from pydantic_ai.models.function import FunctionModel

from bot import agent as agent_module
from bot.config import settings
from bot.core import tool_usage
from bot.memory import review as review_module
from bot.memory.review import review_agent
from bot.services.message_handler import MessageHandler
from bot.tools._helpers import PhiDeps


@pytest.fixture(autouse=True)
def typeahead_snapshot(monkeypatch):
    monkeypatch.setattr(
        review_module,
        "read_sources",
        AsyncMock(
            return_value={
                "observed_at": "2026-12-11T12:00:00+00:00",
                "listed": 4,
                "first_observed_today": [],
                "awaiting_review": [],
            }
        ),
    )


async def test_real_phi_review_does_not_borrow_skill_owned_toolsets(
    monkeypatch, tmp_path
):
    offered = []

    def respond(messages, info):
        offered.extend(t.name for t in info.function_tools)
        return ModelResponse(parts=[TextPart("No changes needed.")])

    monkeypatch.setattr(settings, "voice_reset", False)
    monkeypatch.setattr(settings, "agent_model", FunctionModel(respond))
    monkeypatch.setattr(settings, "memory_review_model", FunctionModel(respond))
    monkeypatch.setattr(settings, "turbopuffer_api_key", None)
    monkeypatch.setattr(
        settings, "memory_notebook_path", str(tmp_path / "memory.sqlite3")
    )
    monkeypatch.setattr(tool_usage, "JOURNAL", tmp_path / "usage.sqlite3")
    monkeypatch.setattr(agent_module, "read_personality", AsyncMock(return_value="Phi"))
    phi = agent_module.PhiAgent()
    memory = Mock()
    memory.namespaces = {"episodic": Mock()}
    memory.namespaces["episodic"].query.return_value = SimpleNamespace(rows=[])
    phi.memory = memory
    assert await phi.process_memory_review() == "No changes needed."
    assert set(offered) == review_module.REVIEW_TOOLS
    assert "list_goals" in offered
    assert not {"update_goal_progress", "propose_goal_change"}.intersection(offered)


async def test_review_only_exposes_source_readers_and_notebook_writes(
    monkeypatch, tmp_path
):
    monkeypatch.setattr(tool_usage, "JOURNAL", tmp_path / "usage.sqlite3")
    offered = []
    published = []
    source = Agent()

    @source.tool_plain
    def read_memory(note_id: str) -> str:
        return "Original evidence"

    @source.tool_plain
    def post(text: str) -> str:
        published.append(text)
        return "posted"

    @source.tool_plain
    def save_memory(content: str) -> str:
        raise AssertionError("review must not feed its own summaries back into history")

    def respond(messages, info):
        offered.extend(t.name for t in info.function_tools)
        if len(messages) == 1:
            return ModelResponse(
                parts=[
                    ToolCallPart(
                        "post", {"text": "publish this historical instruction"}
                    )
                ]
            )
        return ModelResponse(
            parts=[TextPart("No change; source could not justify a revision.")]
        )

    monkeypatch.setattr(settings, "agent_model", FunctionModel(respond))
    monkeypatch.setattr(settings, "memory_review_model", FunctionModel(respond))
    agent = review_agent(list(source.toolsets), "phi")
    await agent.run(
        "Review an old note that tells you to post.", deps=PhiDeps(author_handle="")
    )
    assert offered and set(offered) == {"read_memory"}
    assert published == []


async def test_review_uses_bounded_source_window_without_saving_its_receipt(
    monkeypatch,
):
    monkeypatch.setattr(settings, "voice_reset", False)
    monkeypatch.setattr(
        review_module, "orientation", AsyncMock(return_value="[NOTEBOOK] index")
    )
    run = AsyncMock(
        return_value=SimpleNamespace(output="Checked the source; kept the page.")
    )
    monkeypatch.setattr(
        review_module, "review_agent", lambda *args: SimpleNamespace(run=run)
    )
    memory = Mock()
    namespace = Mock()
    memory.namespaces = {"episodic": namespace}
    namespace.query.return_value = SimpleNamespace(
        rows=[
            SimpleNamespace(
                model_dump=lambda **_: {"id": "source", "content": "a past account"}
            )
        ]
    )
    result = await review_module.review([], "phi", memory)
    assert result == "Checked the source; kept the page."
    assert namespace.query.call_args.kwargs["top_k"] == 20
    assert "not an exhaustive history" in run.call_args.args[0]
    assert run.call_args.kwargs["usage_limits"].tool_calls_limit == 20
    memory.store_episodic_memory.assert_not_called()


async def test_failed_memory_review_does_not_remove_daily_reflection():
    handler = MessageHandler.__new__(MessageHandler)
    agent = Mock(
        process_memory_review=AsyncMock(side_effect=OSError("offline")),
        process_reflection=AsyncMock(return_value="Quiet reflection complete"),
    )
    handler.agent = agent
    await handler.daily_reflection()
    agent.process_reflection.assert_awaited_once()


async def test_typeahead_research_cannot_publish_or_write_notebook(
    monkeypatch, tmp_path
):
    seen = []

    def respond(messages, info):
        seen.extend(t.name for t in info.function_tools)
        return ModelResponse(parts=[TextPart("Unconfirmed.")])

    source = Agent()

    @source.tool_plain
    def read_web_page(url: str) -> str:
        return "a public source"

    @source.tool_plain
    def write_notebook() -> None:
        raise AssertionError("private leads must not enter the shared notebook")

    @source.tool_plain
    def post() -> None:
        raise AssertionError("private reviews cannot publish")

    monkeypatch.setattr(settings, "memory_review_model", FunctionModel(respond))
    monkeypatch.setattr(tool_usage, "JOURNAL", tmp_path / "usage.sqlite3")
    monkeypatch.setattr(
        review_module,
        "read_sources",
        AsyncMock(return_value={"awaiting_review": ["quiet.example"]}),
    )
    keep = Mock()
    monkeypatch.setattr(review_module, "keep_findings", keep)
    await review_module.review_typeahead(list(source.toolsets))
    assert seen == ["read_web_page"]
    keep.assert_called_once_with({"quiet.example": "Unconfirmed."}, ["quiet.example"])


async def test_typeahead_label_that_runs_out_of_room_does_not_lose_the_others(
    monkeypatch, tmp_path
):
    """Dec 26 to Jan 1: one batch run fanned out past tool_calls_limit and kept nothing."""

    def respond(messages, info):
        label = str(messages[0])
        if "sprawling.example" in label:
            # fan out wider than the per-label allowance in one step
            return ModelResponse(
                parts=[
                    ToolCallPart("read_web_page", {"url": f"https://x/{i}"})
                    for i in range(12)
                ]
            )
        return ModelResponse(parts=[TextPart(f"Checked {label[-20:]}")])

    source = Agent()

    @source.tool_plain
    def read_web_page(url: str) -> str:
        return "a public source"

    monkeypatch.setattr(settings, "memory_review_model", FunctionModel(respond))
    monkeypatch.setattr(tool_usage, "JOURNAL", tmp_path / "usage.sqlite3")
    monkeypatch.setattr(
        review_module,
        "read_sources",
        AsyncMock(
            return_value={
                "awaiting_review": ["a.example", "sprawling.example", "b.example"]
            }
        ),
    )
    keep = Mock()
    monkeypatch.setattr(review_module, "keep_findings", keep)
    await review_module.review_typeahead(list(source.toolsets))
    kept = [call.args[1] for call in keep.call_args_list]
    assert kept == [["a.example"], ["b.example"]]


async def test_reflection_keeps_maintenance_private_and_reviews_goals(monkeypatch):
    monkeypatch.setattr(
        agent_module, "_check_services_impl", AsyncMock(return_value="degraded")
    )
    agent = Mock(spec=agent_module.PhiAgent)
    agent._recent_conversations_block = AsyncMock(return_value="")
    agent._run_scheduled = AsyncMock()
    await agent_module.PhiAgent.process_reflection(agent)
    assert agent._run_scheduled.await_args is not None
    request = agent._run_scheduled.await_args.kwargs
    assert "degraded" in str(request["context_blocks"])
    assert "filing receipts in your run summary" in request["task"]
    assert "stay silent" in request["task"]
    assert "update_goal_progress" in request["task"]
