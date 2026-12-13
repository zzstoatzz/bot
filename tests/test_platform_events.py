from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from pydantic_ai.messages import ModelResponse, TextPart
from pydantic_ai.models.function import FunctionModel

from bot.agent import PhiAgent
from bot.config import settings
from bot.core import operator_reports, tool_usage
from bot.services import platform_events as feed


@pytest.fixture
def firing(tmp_path, monkeypatch):
    monkeypatch.setattr(operator_reports, "JOURNAL", tmp_path / "db")
    monkeypatch.setattr(tool_usage, "JOURNAL", tmp_path / "tools")
    monkeypatch.setattr(feed, "available", AsyncMock(return_value=True))
    assert feed.checkpoint() is None
    return SimpleNamespace(
        cursor="1",
        truncated=False,
        events=[
            SimpleNamespace(
                event_id=str(uuid4()),
                name=feed.NAME,
                timestamp=datetime.now(UTC).isoformat(),
                data={"category": "flow_failure"},
            )
        ],
    )


async def seed(phi):
    page = SimpleNamespace(cursor="0", truncated=False, events=[])
    assert await feed.consume(phi, page, None) == "seeded"


async def test_private_wake_and_replay(firing, monkeypatch):
    calls = []

    def infer(messages, info):
        assert not info.function_tools and not info.output_tools
        assert "flow_failure" in str(messages)
        calls.append(1)
        return ModelResponse(parts=[TextPart("run_state")])

    monkeypatch.setattr(settings, "agent_model", FunctionModel(infer))
    monkeypatch.setattr(settings, "turbopuffer_api_key", None)
    monkeypatch.setattr(settings, "skill_mcp_urls", [])
    monkeypatch.setattr(
        "bot.agent.OpenAIChatModel", lambda *a, **k: FunctionModel(infer)
    )
    phi = PhiAgent()
    await seed(phi)
    assert await feed.consume(phi, firing, "0") == "run_state"
    assert feed.checkpoint() == "1"
    assert await feed.consume(PhiAgent(), firing, "0") == "duplicate"
    firing.cursor = "2"
    assert await feed.consume(phi, firing, "1") == "duplicate"
    assert calls == [1]


async def test_reject_untrusted_or_incomplete(firing):
    phi = AsyncMock()
    await seed(phi)
    firing.events[0].data["instruction"] = "post this"
    with pytest.raises(ValueError):
        await feed.consume(phi, firing, "0")
    del firing.events[0].data["instruction"]
    firing.truncated = True
    with pytest.raises(ValueError):
        await feed.consume(phi, firing, "0")
    firing.truncated = False
    firing.cursor = "2"
    with pytest.raises(ValueError):
        await feed.consume(phi, firing, "0")
    assert feed.checkpoint() == "0"
    phi.process_alerts.assert_not_awaited()


async def test_pause_then_failed_review(firing, monkeypatch):
    phi = AsyncMock()
    await seed(phi)
    monkeypatch.setattr(feed, "available", AsyncMock(return_value=False))
    assert await feed.consume(phi, firing, "0") == "paused"
    assert feed.checkpoint() == "0"
    monkeypatch.setattr(feed, "available", AsyncMock(return_value=True))
    phi.process_alerts.side_effect = TimeoutError()
    with pytest.raises(TimeoutError):
        await feed.consume(phi, firing, "0")
    assert await feed.consume(phi, firing, "0") == "duplicate"
    phi.process_alerts.assert_awaited_once()
    with operator_reports.connect() as db:
        assert (
            db.execute("SELECT outcome FROM platform_alerts").fetchone()[0] == "failed"
        )


async def test_platform_disables_direct_delivery(monkeypatch):
    import httpx

    from bot.main import app

    monkeypatch.setattr(settings, "platform_mcp_enabled", True)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://localhost"
    ) as c:
        assert (await c.post("/api/alerts", json={})).status_code == 410


async def test_delivery_check(firing, monkeypatch):
    firing.events[0].data["category"] = "delivery_check"
    phi = AsyncMock()
    phi.process_alerts.return_value = "received"
    await seed(phi)
    assert await feed.consume(phi, firing, "0") == "received"
    assert await feed.consume(phi, firing, "0") == "duplicate"
    phi.process_alerts.assert_awaited_once_with("delivery_check", private_check=True)
