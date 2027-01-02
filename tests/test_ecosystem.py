"""Ecosystem links are signals for Phi, never messages to the operator.

2027-01-01: the first version DMed "plyr.fm — Direct reference. Check whether
someone needs integration help. <link>" straight to the operator as Phi. He
asked "sorry, what is this?" and Phi had to explain it wasn't her.
"""

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx

from bot import main
from bot.config import settings
from bot.core import operator_reports
from bot.services import signals


async def test_signal_reaches_phi_once_and_nothing_reaches_the_operator(
    monkeypatch, tmp_path
):
    monkeypatch.setattr(settings, "control_token", "test")
    monkeypatch.setattr(operator_reports, "JOURNAL", tmp_path / "receipts.db")
    send = AsyncMock()
    monkeypatch.setattr(operator_reports, "_send_text", send)
    ready = AsyncMock(return_value=True)
    monkeypatch.setattr(signals, "available", ready)
    agent = SimpleNamespace(process_signal=AsyncMock(return_value=True))
    monkeypatch.setattr(
        main.app.state,
        "poller",
        SimpleNamespace(handler=SimpleNamespace(agent=agent)),
        raising=False,
    )
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=main.app), base_url="http://test"
    ) as client:
        path = "/api/control/ecosystem"
        payload = {
            "project": "plyr.fm",
            "reason": "mention",
            "link": "https://github.com/Oppositecity/oppositecity.github.io/pull/283",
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
        first = await client.post(path, json=payload)
        assert first.json()["state"] == "accepted"
        await asyncio.gather(*signals._running.values())
        again = await client.post(path, json=payload)
        assert again.status_code == 200 and again.json()["state"] == "seen"
    [call] = agent.process_signal.await_args_list
    assert call.kwargs["source"] == "ecosystem"
    assert call.kwargs["key"].startswith("note:ecosystem-")
    assert payload["link"] in call.kwargs["material"]
    send.assert_not_awaited()
