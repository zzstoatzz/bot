import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from pydantic_ai import Agent, RunContext, UsageLimits
from pydantic_ai.messages import ModelResponse, TextPart, ToolCallPart
from pydantic_ai.models.function import FunctionModel

from bot.core import inquiry
from bot.tools import PhiDeps

CLAIM = "The bug depends on absent tombstones."
DRAFT = "The repo omits tombstones by design, so there is no bug."


def scripted(monkeypatch, steps, decisions):
    requests = []
    writes = []
    reads = []
    responses = iter(steps)

    async def model(messages, info):
        requests.append(str(messages[-1]))
        return ModelResponse(parts=[next(responses)])

    review = AsyncMock(
        side_effect=[
            SimpleNamespace(
                output=inquiry.Finding(
                    decision=d, check="Compare the write path." if d != "clear" else ""
                )
            )
            if isinstance(d, str)
            else d
            for d in decisions
        ]
    )
    monkeypatch.setattr(inquiry, "reviewer", lambda: SimpleNamespace(run=review))
    agent = Agent(
        FunctionModel(model), deps_type=PhiDeps, capabilities=[inquiry.Inquiry()]
    )
    agent.output_validator(inquiry.check_completion)

    @agent.tool_plain
    async def read_web_page(url: str) -> str:
        reads.append(url)
        if url == "index.ts":
            return "a" * 5000 + "await db.transaction" + "b" * 5000
        return CLAIM if url == "source" else "delete followed by create"

    @agent.tool
    async def create_record(
        ctx: RunContext[PhiDeps], collection: str, record: dict
    ) -> str:
        if held := await inquiry.review_publication(
            ctx, "post", {"collection": collection, "record": record}
        ):
            return held
        writes.append(record["text"])
        return "published"

    return agent, review, requests, writes, reads


async def test_rebuttal_held_before_write_and_checked_again(monkeypatch):
    correction = "I attributed the wrong claim."
    agent, review, requests, writes, _ = scripted(
        monkeypatch,
        [
            ToolCallPart("read_web_page", {"url": "source"}),
            ToolCallPart(
                "create_record",
                {"collection": "app.bsky.feed.post", "record": {"text": DRAFT}},
            ),
            ToolCallPart("read_web_page", {"url": "implementation"}),
            ToolCallPart(
                "create_record",
                {"collection": "app.bsky.feed.post", "record": {"text": correction}},
            ),
            TextPart("corrected"),
        ],
        ["misread", "clear", "clear"],
    )
    await agent.run("test", deps=PhiDeps(""))
    assert writes == [correction]
    assert "Compare the write path" in requests[2]
    packets = [json.loads(c.args[0]) for c in review.await_args_list]
    assert packets[0]["observations"][0]["result"] == CLAIM
    assert "delete followed by create" in str(packets[1])
    assert packets[-1]["stage"] == "finish"


async def test_sent_reply_does_not_close_question(monkeypatch):
    agent, review, requests, writes, reads = scripted(
        monkeypatch,
        [
            ToolCallPart("read_web_page", {"url": "source"}),
            ToolCallPart(
                "create_record",
                {
                    "collection": "app.bsky.feed.post",
                    "record": {"text": "I retract my opening."},
                },
            ),
            TextPart("Posted. I haven't checked ingestion."),
            ToolCallPart("read_web_page", {"url": "implementation"}),
            TextPart("Two operations in order."),
        ],
        ["clear", "investigate", "clear"],
    )
    result = await agent.run(
        "test", deps=PhiDeps("", run_prompt="How does ingestion work?")
    )
    assert "How does ingestion work?" in review.await_args_list[1].args[0]
    assert "Compare the write path" in requests[3]
    assert reads == ["source", "implementation"]
    assert writes == ["I retract my opening."]
    assert result.output == "Two operations in order."
    assert review.await_count == 3


@pytest.mark.parametrize("private", [True, False])
async def test_no_review_for_private_completion_or_idle_turn(monkeypatch, private):
    steps = [TextPart("done")]
    if private:
        steps.insert(0, ToolCallPart("read_web_page", {"url": "source"}))
    agent, review, *_ = scripted(monkeypatch, steps, [])
    await agent.run("test", deps=PhiDeps("", private_message_id="m" if private else ""))
    review.assert_not_awaited()


async def test_outage_holds_write_but_lets_run_finish(monkeypatch):
    agent, _, requests, writes, _ = scripted(
        monkeypatch,
        [
            ToolCallPart("read_web_page", {"url": "source"}),
            ToolCallPart(
                "create_record",
                {"collection": "app.bsky.feed.post", "record": {"text": DRAFT}},
            ),
            TextPart("not sent"),
        ],
        [TimeoutError(), TimeoutError()],
    )
    result = await agent.run("test", deps=PhiDeps(""))
    assert not writes
    assert "unavailable" in requests[-1]
    assert result.output == "not sent"


async def test_rephrasing_cannot_close_an_unanswered_question(monkeypatch):
    agent, review, _, writes, _ = scripted(
        monkeypatch,
        [
            ToolCallPart("read_web_page", {"url": "source"}),
            TextPart("I did not check the implementation."),
            TextPart("All done."),
        ],
        ["investigate", "investigate"],
    )
    result = await agent.run("test", deps=PhiDeps(""))
    assert result.output.startswith("Investigation remains open")
    assert review.await_count == 2
    assert not writes


async def test_challenge_cannot_exhaust_last_request(monkeypatch):
    agent, _, _, _, _ = scripted(
        monkeypatch,
        [
            ToolCallPart("read_web_page", {"url": "source"}),
            TextPart("Done."),
        ],
        ["investigate"],
    )
    result = await agent.run(
        "test", deps=PhiDeps(""), usage_limits=UsageLimits(request_limit=2)
    )
    assert result.output.startswith("Investigation remains open")


async def test_restricted_sources_never_enter_packet(monkeypatch):
    agent, review, _, _, _ = scripted(
        monkeypatch,
        [
            ToolCallPart("read_web_page", {"url": "source"}),
            ToolCallPart(
                "create_record",
                {
                    "collection": "app.bsky.feed.post",
                    "record": {"text": "a public draft"},
                },
            ),
            TextPart("done"),
        ],
        ["clear"],
    )
    await agent.run(
        "test",
        deps=PhiDeps("", private_message_context="restricted", run_prompt="sensitive"),
    )
    packet = json.loads(review.await_args.args[0])
    assert not packet["question"]
    assert not packet["observations"]
    assert review.await_count == 1


async def test_review_keeps_function_body_and_accounts_for_older_reads(monkeypatch):
    agent, review, _, _, _ = scripted(
        monkeypatch,
        [
            *(ToolCallPart("read_web_page", {"url": str(i)}) for i in range(12)),
            ToolCallPart("read_web_page", {"url": "index.ts"}),
            ToolCallPart(
                "create_record",
                {
                    "collection": "app.bsky.feed.post",
                    "record": {"text": "one commit, two transactions"},
                },
            ),
            TextPart("answered"),
        ],
        ["clear", "clear"],
    )
    await agent.run("test", deps=PhiDeps(""))
    rows = json.loads(review.await_args_list[0].args[0])["observations"]
    assert "await db.transaction" in rows[-1]["result"]
    assert json.loads(rows[3]["request"])["url"] == "3"
    assert rows[3]["result"] == "[result omitted from review]"
