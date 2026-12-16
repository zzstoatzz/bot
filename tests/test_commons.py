import json
from unittest.mock import AsyncMock, Mock, patch

import httpx
import pytest
from pydantic import SecretStr

from bot.tools import PhiDeps, commons


@pytest.fixture
def pool(monkeypatch):
    monkeypatch.setattr(commons.settings, "commons_api_key", SecretStr("test-key"))
    monkeypatch.setattr(
        commons, "get_override", AsyncMock(return_value={"active": False})
    )
    return PhiDeps(author_handle="phi.test")


def test_optional(monkeypatch):
    agent = Mock()
    monkeypatch.setattr(commons.settings, "commons_api_key", None)
    commons.register(agent)
    agent.tool.assert_not_called()
    monkeypatch.setattr(commons.settings, "commons_api_key", SecretStr("test-key"))
    commons.register(agent)
    agent.tool.assert_called_once()


async def test_no_export(pool, monkeypatch):
    with patch.object(httpx, "AsyncClient") as client:
        pool.private_message_context = "private"
        await commons.consult(pool, "hello")
        pool.private_message_context = ""
        pool.permissioned.append(Mock())
        await commons.consult(pool, "hello")
        pool.permissioned.clear()
        monkeypatch.setattr(
            commons,
            "get_override",
            AsyncMock(return_value={"active": True, "message": "pause"}),
        )
        assert "pause" in await commons.consult(pool, "hello")
        client.assert_not_called()


@pytest.mark.parametrize(
    "status,finish,expected",
    [
        (200, "stop", "hello"),
        (200, "length", "No complete"),
        (429, "", "limit reached"),
        (302, "", "No complete"),
        (401, "", "No complete"),
        (503, "", "No complete"),
    ],
)
async def test_one_question(pool, status, finish, expected):
    def respond(request):
        assert str(request.url) == commons.URL
        assert request.headers["authorization"] == "Bearer test-key"
        assert json.loads(request.content)["messages"] == [
            {"role": "user", "content": "question"}
        ]
        return httpx.Response(
            status,
            headers={"location": "https://example.org"},
            json={
                "choices": [{"finish_reason": finish, "message": {"content": "hello"}}]
            },
        )

    handler = Mock(side_effect=respond)
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    with patch.object(httpx, "AsyncClient", return_value=client):
        assert expected in await commons.consult(pool, "question")
    handler.assert_called_once()
