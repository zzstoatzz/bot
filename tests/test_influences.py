"""Influence choice identity, version provenance, and complete pagination."""

import json
from pathlib import Path
from unittest.mock import AsyncMock, Mock

import httpx
import pytest
from pydantic import ValidationError

from bot import agent as agent_module
from bot.core import influences
from bot.core.influences import COLLECTION, Influence, read_influences

OWNER = "did:plc:phi"
SUBJECT = "did:plc:author"


def value(active=True):
    return {
        "subject": {
            "uri": f"at://{SUBJECT}/app.bsky.actor.profile/self",
            "cid": "bafy-profile",
        },
        "reason": "Their dialogue follows a specific disagreement.",
        "active": active,
        "selectedBy": "phi",
        "createdAt": "2026-09-05T10:00:00Z",
        "updatedAt": "2026-09-05T11:00:00Z",
    }


def test_subject_pins_identity_and_profile_version():
    choice = Influence.model_validate(value())
    assert choice.actor_did == SUBJECT
    assert choice.subject.cid == "bafy-profile"
    for bad in [
        "at://author.test/app.bsky.actor.profile/self",
        f"at://{SUBJECT}/app.bsky.feed.post/abc",
    ]:
        data = value()
        data["subject"]["uri"] = bad
        with pytest.raises(ValidationError):
            Influence.model_validate(data)


async def test_reader_keeps_retired_records_and_exact_versions_across_pages():
    calls = []

    def serve(request):
        calls.append(request)
        second = request.url.params.get("cursor") == "page2"
        data = {
            "records": [
                {
                    "uri": f"at://{OWNER}/{COLLECTION}/" + ("two" if second else "one"),
                    "cid": "bafy-two" if second else "bafy-one",
                    "value": value(not second),
                }
            ]
        }
        if not second:
            data["cursor"] = "page2"
        return httpx.Response(200, json=data)

    async with httpx.AsyncClient(transport=httpx.MockTransport(serve)) as client:
        choices = await read_influences(client, "https://pds.test", OWNER)
    assert len(calls) == 2
    assert [c.cid for c in choices] == ["bafy-one", "bafy-two"]
    assert [c.value.active for c in choices] == [True, False]


async def test_failed_later_page_does_not_return_a_partial_choice_list():
    def serve(request):
        if request.url.params.get("cursor"):
            return httpx.Response(503)
        return httpx.Response(200, json={"records": [], "cursor": "next"})

    async with httpx.AsyncClient(transport=httpx.MockTransport(serve)) as client:
        with pytest.raises(httpx.HTTPStatusError):
            await read_influences(client, "https://pds.test", OWNER)


def test_lexicon_and_reader_require_the_same_fields():
    lexicon = json.loads(Path("lexicons/io/zzstoatzz/phi/influence.json").read_text())
    required = lexicon["defs"]["main"]["record"]["required"]
    assert set(required) == set(Influence.model_json_schema()["required"])


@pytest.mark.parametrize("failed", [False, True])
async def test_weekly_review_links_only_active_choices_and_survives_outage(
    monkeypatch, failed
):
    client = Mock()
    client.authenticate = AsyncMock()
    client.client.me.did = OWNER
    monkeypatch.setattr(agent_module, "bot_client", client)
    monkeypatch.setattr(
        influences.identity, "pds_for", AsyncMock(return_value="https://pds.test")
    )
    choices = [
        influences.InfluenceVersion(
            uri=f"at://{OWNER}/{COLLECTION}/{key}",
            cid=key,
            value=Influence.model_validate(
                dict(
                    value(active), selectedBy=who, works=[f"https://example.org/{key}"]
                )
            ),
        )
        for key, who, active in [
            ("mine", "phi", True),
            ("seed", "operator", True),
            ("retired", "phi", False),
        ]
    ]
    read = AsyncMock(return_value=choices, side_effect=OSError if failed else None)
    monkeypatch.setattr(influences, "read_influences", read)
    phi = agent_module.PhiAgent.__new__(agent_module.PhiAgent)
    phi.memory = None
    run = AsyncMock(return_value="done")
    monkeypatch.setattr(phi, "_run_agent", run)
    assert await phi.process_likes_review() == "done"
    prompt = run.call_args.kwargs["prompt"]
    assert "get_own_likes" in prompt
    assert read.call_args.args[1:] == ("https://pds.test", OWNER)
    if failed:
        assert "[INFLUENCES unavailable]" in prompt
    else:
        shelf = json.loads(prompt.split("[INFLUENCES] ")[1])
        assert [(r["by"], r["works"]) for r in shelf] == [
            ("phi", ["https://example.org/mine"]),
            ("operator", ["https://example.org/seed"]),
        ]
