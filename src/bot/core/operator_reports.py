"""Private operator reports: durable delivery receipts and acknowledgement evidence."""

import asyncio
import hashlib
import json
import logging
import sqlite3
import time
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path

from bot.config import settings
from bot.core.atproto_client import bot_client
from bot.core.inbound import (
    InboundMessage,
    Reaction,
    ReactionCapability,
    bsky_reactions,
    from_bsky_chat,
)
from bot.status import bot_status

JOURNAL = Path("/data/operator-reports.sqlite3")
LOCK = asyncio.Lock()
logger = logging.getLogger("bot.operator-reports")


@contextmanager
def connect():
    JOURNAL.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(JOURNAL)
    db.row_factory = sqlite3.Row
    db.execute("""CREATE TABLE IF NOT EXISTS reports (
        incident TEXT PRIMARY KEY, attempted REAL NOT NULL, state TEXT NOT NULL,
        convo TEXT, message TEXT, sent REAL, acknowledged REAL)""")
    db.execute("""CREATE TABLE IF NOT EXISTS dm_responses (
        batch TEXT PRIMARY KEY, fingerprint TEXT NOT NULL, state TEXT NOT NULL,
        attempted REAL NOT NULL)""")
    db.execute("""CREATE TABLE IF NOT EXISTS report_contacts (
        incident TEXT PRIMARY KEY, source TEXT NOT NULL)""")
    db.execute("""CREATE TABLE IF NOT EXISTS dm_turns (
        scope TEXT PRIMARY KEY, shown TEXT NOT NULL, pending TEXT NOT NULL,
        presented TEXT NOT NULL)""")
    db.execute("CREATE TABLE IF NOT EXISTS inbox (id TEXT PRIMARY KEY)")
    try:
        with db:
            yield db
    finally:
        db.close()


def chat():
    client = bot_client.client.clone()
    client.request.set_additional_headers(
        {"atproto-proxy": "did:web:api.bsky.chat#bsky_chat"}
    )
    return client.chat.bsky.convo


async def _send_text(text: str):
    api = chat()
    conversation = await asyncio.to_thread(
        api.get_convo_for_members, {"members": [settings.owner_did]}
    )
    message = await asyncio.to_thread(
        api.send_message,
        {"convo_id": conversation.convo.id, "message": {"text": text}},
    )
    sent = datetime.fromisoformat(message.sent_at).timestamp()
    return conversation.convo.id, message.id, sent


async def send_report(incident: str, text: str) -> dict:
    """Reserve before delivery; uncertain sends are never automatically repeated."""
    async with LOCK:
        with connect() as db:
            existing = db.execute(
                "SELECT * FROM reports WHERE incident=?", (incident,)
            ).fetchone()
            if existing:
                return dict(existing)
            db.execute(
                "INSERT INTO reports (incident,attempted,state) VALUES (?,?,?)",
                (incident, datetime.now(UTC).timestamp(), "pending"),
            )
        try:
            convo, message_id, sent = await _send_text(text)
            with connect() as db:
                db.execute(
                    "UPDATE reports SET state=?,convo=?,message=?,sent=? WHERE incident=?",
                    ("sent", convo, message_id, sent, incident),
                )
        except Exception:
            # The service may have accepted the message before the response failed.
            with connect() as db:
                db.execute(
                    "UPDATE reports SET state=? WHERE incident=?",
                    ("uncertain", incident),
                )
            raise
        return {
            "incident": incident,
            "state": "sent",
            "message": message_id,
            "sent": sent,
        }


def _response(db, batch: str):
    return db.execute(
        """SELECT state, fingerprint FROM dm_responses WHERE batch=?
           UNION ALL SELECT state, NULL FROM reports WHERE incident=?""",
        (batch, f"dm-reply:{batch}"),
    ).fetchone()


def response_state(batch: str) -> str:
    with connect() as db:
        row = _response(db, batch)
    return row["state"] if row else "not-sent"


async def respond(
    batch: str,
    *,
    text: str = "",
    reaction: ReactionCapability | None = None,
    target: str = "",
    emoji: str = "",
) -> dict:
    """Text and reactions consume the same private turn, including on timeout."""
    if not batch or bool(text) == bool(reaction):
        raise ValueError("Expected one private response")
    if reaction and (target not in reaction.targets or not emoji):
        raise ValueError("Invalid reaction")
    fingerprint = hashlib.sha256(json.dumps([text, target, emoji]).encode()).hexdigest()
    async with LOCK:
        with connect() as db:
            existing = _response(db, batch)
            if existing:
                if existing["fingerprint"] != fingerprint:
                    return {"error": "This turn already has a response. Do not resend."}
                return {"state": existing["state"]}
            db.execute(
                "INSERT INTO dm_responses VALUES (?,?,'pending',?)",
                (batch, fingerprint, time.time()),
            )
        try:
            if reaction:
                await reaction.send(target, emoji)
            else:
                await _send_text(text)
        except Exception:
            with connect() as db:
                db.execute(
                    "UPDATE dm_responses SET state='uncertain' WHERE batch=?", (batch,)
                )
            raise
        with connect() as db:
            db.execute("UPDATE dm_responses SET state='sent' WHERE batch=?", (batch,))
        return {"state": "sent"}


def delivery_record(incident: str) -> dict:
    with connect() as db:
        row = db.execute(
            "SELECT * FROM reports WHERE incident=?", (incident,)
        ).fetchone()
    return dict(row) if row else {"incident": incident, "state": "not-sent"}


def _contact(db, convo: str, target: str, at: float, source: str) -> None:
    rows = db.execute(
        """UPDATE reports SET acknowledged=? WHERE convo=? AND message=?
           AND state='sent' AND acknowledged IS NULL RETURNING incident""",
        (at, convo, target),
    ).fetchall()
    db.executemany(
        "INSERT INTO report_contacts VALUES (?,?)", [(r[0], source) for r in rows]
    )


def _reaction_contact(db, convo: str, reaction: Reaction) -> None:
    if reaction.actor_id == settings.owner_did:
        at = (
            datetime.fromisoformat(reaction.created_at).timestamp()
            if reaction.created_at
            else time.time()
        )
        _contact(db, convo, reaction.target_id, at, "reaction")


async def report_state(incident: str) -> dict:
    state = delivery_record(incident)
    if state["state"] != "sent" or state["acknowledged"]:
        return state
    convo, target = state["convo"], state["message"]
    cursor = None
    for _ in range(10):
        params = {"convo_id": convo, "limit": 100}
        if cursor:
            params["cursor"] = cursor
        result = await asyncio.to_thread(chat().get_messages, params)
        for message in result.messages:
            sender = getattr(message, "sender", None)
            sent_at = getattr(message, "sent_at", None)
            if not sender or not sent_at:
                continue
            if getattr(message, "id", None) == target:
                with connect() as db:
                    for reaction in bsky_reactions(message):
                        _reaction_contact(db, convo, reaction)
                return delivery_record(incident)
            ts = datetime.fromisoformat(sent_at).timestamp()
            if ts < state["sent"]:
                break
            if ts > state["sent"] and sender.did == settings.owner_did:
                with connect() as db:
                    _contact(db, convo, target, ts, "message")
                return delivery_record(incident)
        cursor = result.cursor
        if not cursor:
            break
    return {**state, "state": "history-incomplete"}


def public_eligible(report: dict, now: float, *, open_incident: bool) -> bool:
    """Six hours unanswered permits consideration, never automatic publication."""
    return bool(
        open_incident
        and report.get("state") == "sent"
        and not report.get("acknowledged")
        and report.get("sent")
        and now - report["sent"] >= 6 * 3600
    )


async def delivery_context() -> str:
    """Verified incident delivery state for the public-action judge; no DM bodies."""
    lines = ["Operator reporting: private first. No DM body is public evidence."]
    now = datetime.now(UTC).timestamp()
    for key, incident in bot_status.alert_incidents.items():
        if incident.get("closed_ts"):
            continue
        identity = f"{key}:{incident['opened_ts']}"
        try:
            state = await report_state(identity)
            eligible = public_eligible(state, now, open_incident=True)
            lines.append(
                f"{key} ({incident.get('name', '')}): private={state['state']}; "
                f"operator responded={bool(state.get('acknowledged'))}; "
                f"public escalation eligible={eligible}."
            )
        except Exception:
            lines.append(
                f"{key}: private delivery/response check failed; public escalation ineligible."
            )
    return "\n".join(lines)


async def recent_conversation() -> str:
    """Private evidence for the report judge, never public prompt context."""
    available = await asyncio.to_thread(
        chat().get_convo_availability, {"members": [settings.owner_did]}
    )
    if not available.convo:
        return "No existing private conversation."
    page = await asyncio.to_thread(
        chat().get_messages, {"convo_id": available.convo.id, "limit": 20}
    )
    history = [
        inbound.as_material()
        for message in reversed(page.messages)
        if (inbound := from_bsky_chat(message))
    ]
    return conversation_material(history, [])


@dataclass(frozen=True)
class PrivateTurn:
    history: list[dict]
    ids: list[str]
    reactions: ReactionCapability | None = None


def bsky_capability(
    convo: str, history: list[dict], account: str
) -> ReactionCapability | None:
    targets = frozenset(
        m["id"]
        for m in history
        if m["author"] == settings.owner_did
        and not any(r["actor_id"] == account for r in m.get("reactions", []))
    )
    if not targets:
        return None

    async def send(target: str, emoji: str) -> None:
        if (
            target not in targets
            or not bot_client.client.me
            or bot_client.client.me.did != account
        ):
            raise ValueError("Invalid account or target")
        result = await asyncio.to_thread(
            chat().add_reaction,
            {"convo_id": convo, "message_id": target, "value": emoji},
        )
        if result.message.id != target:
            raise ValueError("Unconfirmed reaction target")

    return ReactionCapability(targets, send)


async def incoming_messages() -> PrivateTurn | None:
    """Read the existing operator conversation since private reporting began."""
    with connect() as db:
        start = db.execute(
            "SELECT MIN(sent) FROM reports WHERE state='sent'"
        ).fetchone()[0]
    if start is None:
        return None
    available = await asyncio.to_thread(
        chat().get_convo_availability, {"members": [settings.owner_did]}
    )
    if not available.convo:
        return None
    cursor = None
    history: list[InboundMessage] = []
    for _ in range(10):
        params = {"convo_id": available.convo.id, "limit": 100}
        if cursor:
            params["cursor"] = cursor
        page = await asyncio.to_thread(chat().get_messages, params)
        reached_start = False
        for message in page.messages:
            inbound = from_bsky_chat(message)
            if inbound is None:
                continue
            if inbound.sent < start:
                reached_start = True
                continue
            history.append(inbound)
        if reached_start or not page.cursor:
            break
        cursor = page.cursor
    else:
        raise RuntimeError("Private history incomplete; refusing partial dispatch")
    account = bot_client.client.me
    history_view, ids = select_turn(
        history, account.did if account else settings.bluesky_handle, available.convo.id
    )
    if not ids:
        return None
    reactions = None
    if account and available.can_chat and account.did != settings.owner_did:
        reactions = bsky_capability(available.convo.id, history_view, account.did)
    return PrivateTurn(history_view, ids, reactions)


SEEN = "👀"


async def acknowledge(turn: PrivateTurn) -> bool:
    """Show the operator his message was seen before the run that answers it.

    A receipt, not a response: it carries no content, does not use the turn's
    reply slot and is skipped when Phi has already reacted to that message.
    """
    target = turn.ids[-1]
    if not turn.reactions or target not in turn.reactions.targets:
        return False
    try:
        await turn.reactions.send(target, SEEN)
    except Exception as exc:
        logger.warning("seen reaction failed (%s)", type(exc).__name__)
        return False
    return True


def _finish(db, scope, pending, presented):
    db.executemany("INSERT OR IGNORE INTO inbox VALUES (?)", [(id,) for id in pending])
    db.execute(
        "UPDATE dm_turns SET shown=?, pending='[]', presented='[]' WHERE scope=?",
        (presented, scope),
    )


def _window(history: list[dict], unseen: list[str]) -> list[dict]:
    if not unseen:
        return []
    first = next(i for i, m in enumerate(history) if m["id"] == unseen[0])
    start = max(0, first - 10)
    earlier = [
        m
        for m in history[:start]
        if any(r.get("fresh") for r in m.get("reactions", []))
    ]
    return earlier[:5] + history[start:]


def select_turn(
    messages: list[InboundMessage], account: str, convo: str
) -> tuple[list[dict], list[str]]:
    """Project one complete conversation snapshot onto the next operator turn."""
    if not messages:
        return [], []
    channel = messages[0].channel
    scope = json.dumps([channel, account, convo, settings.owner_did])
    history = []
    active: dict[str, dict] = {}
    contacts = []
    for message in sorted(messages, key=lambda m: m.sent):
        if message.channel != channel:
            raise ValueError("Mixed channels in private conversation")
        material = message.as_material()
        reactions = []
        for r in dict.fromkeys(message.reactions):
            if r.target_id != message.id or r.actor_id not in (
                account,
                settings.owner_did,
            ):
                continue
            item = asdict(r)
            reactions.append(item)
            if r.actor_id == settings.owner_did:
                active[json.dumps([message.id, r.emoji, r.created_at])] = item
                contacts.append(r)
        if reactions:
            material["reactions"] = reactions
        else:
            material.pop("reactions", None)
        history.append(material)
    with connect() as db:
        if channel == "bluesky-dm":
            for reaction in contacts:
                _reaction_contact(db, convo, reaction)
        row = db.execute("SELECT * FROM dm_turns WHERE scope=?", (scope,)).fetchone()
        pending = json.loads(row["pending"]) if row else []
        if pending and _response(db, pending[-1]):
            _finish(db, scope, pending, row["presented"])
            row = db.execute(
                "SELECT * FROM dm_turns WHERE scope=?", (scope,)
            ).fetchone()
            pending = []
        shown = set(json.loads(row["shown"])) & active.keys() if row else set(active)
        handled = {row[0] for row in db.execute("SELECT id FROM inbox")}
        unseen = [
            m["id"]
            for m in history
            if m["author"] == settings.owner_did and m["id"] not in handled
        ]
        retry = [id for id in pending if id in unseen]
        if retry:
            unseen = retry
            history = [
                m
                for m in history
                if m["author"] != settings.owner_did
                or m["id"] in handled
                or m["id"] in retry
            ]
        for key in active.keys() - shown:
            active[key]["fresh"] = True
        visible = _window(history, unseen)
        targets = {m["id"] for m in visible}
        presented = shown | {k for k, r in active.items() if r["target_id"] in targets}
        db.execute(
            "INSERT OR REPLACE INTO dm_turns VALUES (?,?,?,?)",
            (
                scope,
                json.dumps(sorted(shown)),
                json.dumps(unseen),
                json.dumps(sorted(presented)),
            ),
        )
    return visible, unseen


def mark_messages_handled(ids: list[str]) -> None:
    with connect() as db:
        row = db.execute(
            "SELECT * FROM dm_turns WHERE pending=?", (json.dumps(ids),)
        ).fetchone()
        if not row:
            raise RuntimeError("Unknown private turn")
        _finish(db, row["scope"], ids, row["presented"])


def conversation_material(history: list[dict], new_ids: list[str]) -> str:
    """Trusted speaker roles and turn boundaries, separate from quoted message text."""
    return json.dumps(
        {
            "channel": "private operator DM",
            "operator_did": settings.owner_did,
            "messages": [
                {
                    "id": message["id"],
                    "speaker": "operator"
                    if message["author"] == settings.owner_did
                    else "phi",
                    "did": message["author"],
                    "new_incoming": message["id"] in new_ids,
                    "sent_at": datetime.fromtimestamp(message["sent"], UTC).strftime(
                        "%Y-%m-%dT%H:%M:%SZ"
                    ),
                    "text": message["text"],
                    **{
                        key: message[key]
                        for key in (
                            "mentions",
                            "references",
                            "attachments",
                            "reply_to",
                            "reactions",
                        )
                        if message.get(key)
                    },
                }
                for message in history
            ],
        },
        ensure_ascii=False,
    )


def incoming_text(material: str) -> str:
    """The operator's new messages in `conversation_material`: what recall keys on."""
    messages = json.loads(material)["messages"]
    return "\n".join(m["text"] for m in messages if m["new_incoming"])
