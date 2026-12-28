import asyncio
from unittest.mock import AsyncMock, Mock

import pytest
from pydantic_ai import Agent
from pydantic_ai.messages import ModelResponse, TextPart
from pydantic_ai.models.function import FunctionModel

from bot.agent import validate_completion
from bot.core import operator_reports as reports
from bot.services import notification_poller as poller
from bot.tools import PhiDeps


@pytest.fixture(autouse=True)
def journal(tmp_path, monkeypatch):
    monkeypatch.setattr(reports, "JOURNAL", tmp_path / "reports.sqlite3")


async def test_unsent_answer_gets_corrected_in_same_run():
    answers = iter(["I can update goals.", "SILENT"])

    async def respond(messages, info):
        return ModelResponse(parts=[TextPart(next(answers))])

    agent = Agent(FunctionModel(respond), deps_type=PhiDeps)
    agent.output_validator(validate_completion)
    result = await agent.run("hello", deps=PhiDeps("owner", private_message_id="m"))
    assert result.output == "SILENT"
    assert "reply_operator_dm" in str(result.all_messages())


@pytest.mark.parametrize("state", ["sent", "uncertain", "pending"])
async def test_attempt_ends_turn_without_returning_private_text(state):
    with reports.connect() as db:
        db.execute(
            "INSERT INTO reports (incident, attempted, state) VALUES ('dm-reply:m', 1, ?)",
            (state,),
        )
    ctx = Mock(deps=PhiDeps("owner", private_message_id="m"))
    assert validate_completion(ctx, "private answer") == state


@pytest.mark.parametrize(
    "result,handled",
    [
        ("unsent answer", False),
        ("operator-dm failed: timeout", False),
        ("SILENT", True),
    ],
)
async def test_inbox_requires_a_decision(monkeypatch, result, handled):
    monkeypatch.setattr(
        poller, "get_override", AsyncMock(return_value={"active": False})
    )
    monkeypatch.setattr(poller.bot_status, "paused", False)
    monkeypatch.setattr(
        reports,
        "incoming_messages",
        AsyncMock(return_value=reports.PrivateTurn([], ["m"])),
    )
    mark = Mock()
    monkeypatch.setattr(reports, "mark_messages_handled", mark)
    worker = Mock(_semaphore=asyncio.Semaphore())
    worker.handler.agent.process_operator_dm = AsyncMock(return_value=result)
    await poller.NotificationPoller._check_operator_messages(worker)
    worker.handler.agent.process_operator_dm.assert_awaited_once()
    assert mark.called is handled
    if not handled:
        assert isinstance(worker._next_dm_poll, float)
