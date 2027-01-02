from pydantic_ai import Agent, UsageLimits
from pydantic_ai.messages import ModelResponse, TextPart, ToolCallPart
from pydantic_ai.models.function import FunctionModel

from bot.core.run_budget import REQUESTS_NOTICE_AT, RunBudget, notice


def budget_agent(seen: list[str | None]):
    """A model that reads until it is told the budget is low, then answers."""

    async def model(messages, info):
        text = str(messages[-1])
        told = "left in this run" in text
        seen.append(text if told else None)
        if told:
            return ModelResponse(parts=[TextPart("done")])
        return ModelResponse(parts=[ToolCallPart("read", {})])

    agent = Agent(FunctionModel(model), capabilities=[RunBudget()])

    @agent.tool_plain
    def read() -> str:
        return "more"

    return agent


async def test_run_finishes_inside_request_limit_instead_of_raising():
    seen: list[str | None] = []
    limit = REQUESTS_NOTICE_AT + 4
    result = await budget_agent(seen).run(
        "go", usage_limits=UsageLimits(request_limit=limit)
    )
    assert result.output == "done"
    assert len(seen) == 5
    assert f"{REQUESTS_NOTICE_AT} model requests left" in (seen[-1] or "")


async def test_notice_is_request_scoped_and_counts_down():
    seen: list[str] = []

    async def keep_going(messages, info):
        seen.append(str(messages))
        if len(seen) == 4:
            return ModelResponse(parts=[TextPart("done")])
        return ModelResponse(parts=[ToolCallPart("read", {})])

    agent = Agent(FunctionModel(keep_going), capabilities=[RunBudget()])

    @agent.tool_plain
    def read() -> str:
        return "more"

    await agent.run("go", usage_limits=UsageLimits(request_limit=4))
    assert "4 model requests left" in seen[0]
    assert "3 model requests left" in seen[1]
    # the whole history sent with request 2 no longer carries request 1's notice
    assert "4 model requests left" not in seen[1]


async def test_tool_call_allowance_is_reported():
    assert "3 tool calls" in (notice(None, 3) or "")
    assert notice(40, 30) is None
    assert notice(None, None) is None
