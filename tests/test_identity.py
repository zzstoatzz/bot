"""An account's PDS is read from its DID document and follows a move."""

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from bot.core import architecture, atproto_client, identity

DID = "did:plc:example"


def _doc(endpoint: str):
    return SimpleNamespace(
        service=[
            SimpleNamespace(id="#bsky_notif", service_endpoint="https://other.example"),
            SimpleNamespace(id="#atproto_pds", service_endpoint=endpoint),
        ]
    )


@pytest.fixture
def resolve(monkeypatch):
    monkeypatch.setattr(identity, "_cache", {})
    resolve = AsyncMock(return_value=_doc("https://old.example/"))
    monkeypatch.setattr(identity._resolver.did, "resolve", resolve)
    return resolve


async def test_the_endpoint_is_cached_briefly_and_then_read_again(resolve, monkeypatch):
    clock = [0.0]
    monkeypatch.setattr(identity.time, "monotonic", lambda: clock[0])

    assert await identity.pds_for(DID) == "https://old.example"
    resolve.return_value = _doc("https://new.example")
    assert await identity.pds_for(DID) == "https://old.example"
    clock[0] = identity.TTL_SECONDS + 1
    assert await identity.pds_for(DID) == "https://new.example"


async def test_a_failed_lookup_keeps_the_last_answer(resolve, monkeypatch):
    clock = [0.0]
    monkeypatch.setattr(identity.time, "monotonic", lambda: clock[0])
    await identity.pds_for(DID)
    clock[0] = identity.TTL_SECONDS + 1
    resolve.side_effect = RuntimeError("plc is down")

    assert await identity.pds_for(DID) == "https://old.example"


async def test_an_account_with_no_pds_raises(resolve):
    resolve.return_value = None
    with pytest.raises(ValueError, match=DID):
        await identity.pds_for(DID)


@pytest.mark.parametrize("revision", ["", "ab" * 20])
async def test_self_inspection_ref_matches_bot_links_only(
    monkeypatch, resolve, revision
):
    monkeypatch.setattr(atproto_client.settings, "phi_revision", revision)
    monkeypatch.setattr(atproto_client, "_identity_block_cache", None)
    monkeypatch.setattr(
        atproto_client,
        "bot_client",
        SimpleNamespace(
            authenticate=AsyncMock(),
            client=SimpleNamespace(me=SimpleNamespace(did=DID)),
        ),
    )
    block = await atproto_client.get_identity_block()
    if revision:
        assert f"source: zzstoatzz.io/bot @ {revision}" in block
    else:
        assert "source:" not in block
    bot = architecture.Source(path="src/bot/agent.py", symbol="process_cycle")
    link = architecture.source_reference(
        bot, [{"path": bot.path, "functions": [{"name": "process_cycle", "line": 17}]}]
    )
    assert link["url"].endswith(f"/blob/{revision or 'main'}/{bot.path}#L17")
    external = architecture.Source(repo="other", path="README.md")
    assert architecture.source_reference(external, [])["url"].endswith(
        "/other/blob/main/README.md"
    )
