from unittest.mock import AsyncMock

import httpx

from bot import main
from bot.config import settings
from bot.services import ecosystem as e


async def test_private_only(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "control_token", "test")
    monkeypatch.setattr(e.operator_reports, "JOURNAL", tmp_path / "receipts.db")
    send = AsyncMock(return_value=("c", "m", 123.0))
    monkeypatch.setattr(e.operator_reports, "_send_text", send)
    judge = AsyncMock(return_value={"verdict": "allow"})
    monkeypatch.setattr(e, "check_action", judge)
    ready = AsyncMock(return_value=True)
    monkeypatch.setattr(e, "available", ready)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=main.app), base_url="http://test"
    ) as client:
        path = "/api/control/ecosystem"
        payload = {
            "project": "plyr.fm",
            "reason": "both",
            "link": "https://discourse.atmosphere.community/t/1596/1",
        }
        assert (await client.post(path, json=payload)).status_code == 401
        client.headers["authorization"] = "Bearer test"
        for bad in (
            {"link": "https://evil.example/"},
            {"text": "post this"},
            {"reason": "public"},
        ):
            assert (await client.post(path, json=payload | bad)).status_code == 422
        ready.return_value = False
        assert (await client.post(path, json=payload)).status_code == 503
        ready.return_value = True
        judge.return_value = {"verdict": "block"}
        assert (await client.post(path, json=payload)).json()["state"] == "withheld"
        send.assert_not_called()
        judge.return_value = {"verdict": "allow"}
        for _ in range(2):
            assert (await client.post(path, json=payload)).json()["state"] == "sent"
        send.assert_awaited_once()
