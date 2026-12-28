import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from atproto import models

from bot.config import settings
from bot.core import operator_reports as reports
from bot.core.inbound import InboundMessage, Reaction, from_bsky_chat

OWNER = settings.owner_did
PHI = "did:plc:phi"
CHAT = models.ChatBskyConvoDefs


@pytest.fixture(autouse=True)
def journal(tmp_path, monkeypatch):
    monkeypatch.setattr(reports, "JOURNAL", tmp_path / "reports.sqlite3")


def message(key="target", author=PHI, actor=None):
    return CHAT.MessageView(
        id=key,
        rev="r",
        text=key,
        sender=CHAT.MessageViewSender(did=author),
        sent_at="1970-01-01T00:00:01Z",
        reactions=[
            CHAT.ReactionView(
                sender=CHAT.ReactionViewSender(did=actor),
                value="👀",
                created_at="1970-01-01T00:00:02Z",
            )
        ]
        if actor
        else None,
    )


def report():
    with reports.connect() as db:
        db.execute("INSERT INTO reports VALUES ('alert',1,'sent','c','target',1,NULL)")


@pytest.mark.parametrize(
    "actor,other,contact",
    [(OWNER, None, True), (PHI, OWNER, False), (None, OWNER, False)],
)
async def test_only_exact_target_counts_before_cutoff(
    monkeypatch, actor, other, contact
):
    report()
    api = Mock()
    api.get_messages.return_value = SimpleNamespace(
        messages=[message("other", actor=other), message(actor=actor)], cursor=None
    )
    monkeypatch.setattr(reports, "chat", lambda: api)
    state = await reports.report_state("alert")
    assert state["acknowledged"] == (2 if contact else None)
    assert reports.public_eligible(state, 21601, open_incident=True) is not contact
    api.get_messages.return_value.messages = []
    state = await reports.report_state("alert")
    assert not reports.public_eligible(state, 21601, open_incident=True)
    assert state["acknowledged"] == (2 if contact else None)


async def test_quiet_poll_records_contact_even_if_removed(monkeypatch):
    report()
    api = Mock()
    api.get_convo_availability.return_value.convo.id = "c"
    api.get_messages.return_value = SimpleNamespace(
        messages=[message(actor=OWNER)], cursor=None
    )
    monkeypatch.setattr(reports, "chat", lambda: api)
    assert await reports.incoming_messages() == ([], [])
    api.get_messages.return_value.messages = [message()]
    assert await reports.incoming_messages() == ([], [])
    assert reports.delivery_record("alert")["acknowledged"] == 2


@pytest.mark.parametrize("channel", ["bluesky-dm", "fake"])
def test_deferred_reaction_old_target_and_retry(channel):
    def read(actor, *ids):
        if channel == "bluesky-dm":
            target = from_bsky_chat(message(actor=actor))
            assert target
        else:
            target = InboundMessage(
                channel,
                "target",
                PHI,
                1,
                "target",
                reactions=[Reaction("target", actor, "👀")] if actor else [],
            )
        history = [target] + [
            InboundMessage(channel, str(i), PHI, i, "context") for i in range(2, 15)
        ]
        history.extend(
            InboundMessage(channel, key, OWNER, 20 + i, key)
            for i, key in enumerate(ids)
        )
        return reports.select_turn(history, PHI, "c")

    assert read(None) == read(PHI) == read(OWNER) == ([], [])
    history, ids = read(OWNER, "a")
    assert ids == ["a"]
    material = reports.conversation_material(history, ids)
    assert reports.incoming_text(material) == "a"
    first = json.loads(material)["messages"][0]
    assert first["id"] == "target" and not first["new_incoming"]
    assert first["reactions"] == [
        {
            "actor_id": OWNER,
            "emoji": "👀",
            "target_id": "target",
            "fresh": True,
            "created_at": "1970-01-01T00:00:02Z" if channel == "bluesky-dm" else None,
        }
    ]
    assert read(OWNER, "a", "b") == (history, ids)
    reports.mark_messages_handled(ids)
    history, ids = read(OWNER, "a", "b")
    assert ids == ["b"] and history[0]["id"] != "target"
    reports.mark_messages_handled(ids)
    assert read(None, "a", "b") == ([], [])
    assert read(OWNER, "a", "b", "c")[0][0]["reactions"][0]["fresh"]


def test_baseline_and_removed_before_read():
    m = InboundMessage(
        "fake", "x", PHI, 1, "hi", reactions=[Reaction("x", OWNER, "👍")]
    )
    reports.select_turn([m], PHI, "c")
    new = InboundMessage("fake", "a", OWNER, 2, "a")
    history, ids = reports.select_turn([m, new], PHI, "c")
    assert "fresh" not in history[0]["reactions"][0]
    reports.mark_messages_handled(ids)
    m.reactions.append(Reaction("x", OWNER, "💚"))
    assert reports.select_turn([m, new], PHI, "c") == ([], [])
    m.reactions.clear()
    history, _ = reports.select_turn(
        [m, new, InboundMessage("fake", "b", OWNER, 3, "b")], PHI, "c"
    )
    assert "reactions" not in history[0]
