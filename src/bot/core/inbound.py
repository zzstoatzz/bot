"""Platform-neutral incoming messages: what someone said and what came with it.

A message is text plus the things attached to it. Each surface (Bluesky DMs
today, notifications and other channels later) gets one adapter that turns its
native shape into `InboundMessage`; the agent reads the neutral shape and never
has to know which surface's embed or facet format the content arrived in.

The shape borrows from Letta's channel model (text, verified mentions,
attachments, reply context) and adds `references`, because on atproto most of
what rides along with a message is a pointer to another record or page, not a
file.
"""

import re
from collections.abc import Awaitable, Callable
from dataclasses import asdict, dataclass, field
from datetime import datetime
from typing import Literal

from bot.utils.thread import image_items, resolve_facet_links


@dataclass
class Mention:
    """A participant the platform verified, not a guess from @text."""

    did: str
    text: str


@dataclass
class Reference:
    """Something the message points at: a post, a link card, another record."""

    kind: Literal["post", "link", "record", "unavailable"]
    uri: str = ""
    author_handle: str = ""
    author_did: str = ""
    text: str = ""
    title: str = ""


@dataclass
class Attachment:
    """Media carried by the message itself."""

    kind: Literal["image", "video", "file"]
    alt: str = ""
    url: str = ""


@dataclass(frozen=True)
class Reaction:
    target_id: str
    actor_id: str
    emoji: str
    created_at: str | None = None


@dataclass(frozen=True)
class ReactionCapability:
    targets: frozenset[str]
    send: Callable[[str, str], Awaitable[None]]


@dataclass
class InboundMessage:
    channel: str
    id: str
    author: str
    sent: float
    text: str
    mentions: list[Mention] = field(default_factory=list)
    references: list[Reference] = field(default_factory=list)
    attachments: list[Attachment] = field(default_factory=list)
    reply_to: str = ""
    reactions: list[Reaction] = field(default_factory=list)

    def as_material(self) -> dict:
        """Plain dict for prompt material; empty extras are omitted."""
        out = {k: v for k, v in asdict(self).items() if v not in ("", [], None)}
        out["text"] = self.text
        return out


# --- bluesky chat (chat.bsky.convo) -----------------------------------------


def _mentions(record) -> list[Mention]:
    text = (getattr(record, "text", "") or "").encode("utf-8")
    found = []
    for facet in getattr(record, "facets", None) or []:
        index = getattr(facet, "index", None)
        for feature in getattr(facet, "features", None) or []:
            did = getattr(feature, "did", None)
            if (
                index is not None
                and did
                and "mention" in (getattr(feature, "py_type", "") or "")
            ):
                span = text[index.byte_start : index.byte_end]
                found.append(Mention(did=did, text=span.decode("utf-8", "replace")))
    return found


def _record_reference(view) -> Reference:
    """One app.bsky.embed.record view record, hydrated by the appview."""
    py_type = getattr(view, "py_type", "") or ""
    uri = getattr(view, "uri", "") or ""
    if not py_type.endswith("#viewRecord"):
        # notFound / blocked / detached, or a feed, list, starter pack view
        title = getattr(view, "display_name", None) or getattr(view, "name", "")
        kind = "record" if title else "unavailable"
        return Reference(kind=kind, uri=uri, title=title or "")
    author = getattr(view, "author", None)
    value = getattr(view, "value", None)
    text = resolve_facet_links(value) if value is not None else ""
    is_post = "/app.bsky.feed.post/" in uri
    return Reference(
        kind="post" if is_post else "record",
        uri=uri,
        author_handle=getattr(author, "handle", "") or "",
        author_did=getattr(author, "did", "") or "",
        text=text,
    )


def _embed_parts(embed) -> tuple[list[Reference], list[Attachment]]:
    if embed is None:
        return [], []
    py_type = getattr(embed, "py_type", "") or ""
    if py_type.startswith("app.bsky.embed.recordWithMedia"):
        refs, _ = _embed_parts(getattr(embed, "record", None))
        links, media = _embed_parts(getattr(embed, "media", None))
        return refs + links, media
    if py_type.startswith("app.bsky.embed.record"):
        return [_record_reference(getattr(embed, "record", None))], []
    if py_type.startswith("app.bsky.embed.external"):
        ext = getattr(embed, "external", None)
        return [
            Reference(
                kind="link",
                uri=getattr(ext, "uri", "") or "",
                title=getattr(ext, "title", "") or "",
                text=getattr(ext, "description", "") or "",
            )
        ], []
    if images := image_items(embed):
        return [], [
            Attachment(
                kind="image",
                alt=getattr(image, "alt", "") or "",
                url=getattr(image, "fullsize", "") or "",
            )
            for image in images
        ]
    if py_type.startswith("app.bsky.embed.video"):
        return [], [Attachment(kind="video", alt=getattr(embed, "alt", "") or "")]
    return [], []


def bsky_reactions(message) -> list[Reaction]:
    return list(
        dict.fromkeys(
            Reaction(message.id, r.sender.did, r.value, r.created_at)
            for r in getattr(message, "reactions", None) or ()
        )
    )


def from_bsky_chat(message) -> InboundMessage | None:
    """A chat.bsky.convo messageView, or None for deleted/system messages.

    A shared post arrives as a message with empty text and a record embed, so
    an empty `text` is not an empty message.
    """
    sender = getattr(message, "sender", None)
    sent_at = getattr(message, "sent_at", None)
    if sender is None or not sent_at:
        return None
    references, attachments = _embed_parts(getattr(message, "embed", None))
    text = resolve_facet_links(message)
    if not text and not references and not attachments:
        return None
    reply = getattr(message, "reply_to", None)
    return InboundMessage(
        channel="bluesky-dm",
        id=message.id,
        author=sender.did,
        sent=datetime.fromisoformat(sent_at).timestamp(),
        text=text,
        mentions=_mentions(message),
        reactions=bsky_reactions(message),
        references=references,
        attachments=attachments,
        reply_to=getattr(reply, "id", "") or "",
    )


# --- group channels (Colibri today) -----------------------------------------


@dataclass
class ChannelCapability:
    """What Phi can do in the channel that woke her, with the senders bound.

    `place` names the channel the way its members see it. One text reply per
    wake; reactions only on messages she was shown.
    """

    surface: str
    place: str
    readers: str
    reply_to: str
    react_targets: frozenset[str]
    send: Callable[[str, str, dict[str, str]], Awaitable[dict]]
    react: Callable[[str, str], Awaitable[None]]
    max_length: int
    # Who she can tag: channel participants by handle, short name and display name.
    participants: dict[str, str] = field(default_factory=dict)
    replied: bool = False


def from_colibri(event: dict) -> InboundMessage | None:
    """One `message` line from the Colibri bridge (`colibri/bridge.ts`)."""
    uri, author, sent_at = (
        event.get("uri"),
        event.get("author_did"),
        event.get("created_at"),
    )
    if not uri or not author or not sent_at:
        return None
    text = event.get("text") or ""
    attachments = [Attachment(kind="file")] * int(event.get("attachments") or 0)
    if not text and not attachments:
        return None
    references = []
    if event.get("parent_uri"):
        references.append(
            Reference(
                kind="record",
                uri=event["parent_uri"],
                author_did=event.get("parent_author_did") or "",
                text=event.get("parent_text") or "",
            )
        )
    return InboundMessage(
        channel="colibri",
        id=uri,
        author=author,
        sent=datetime.fromisoformat(sent_at).timestamp(),
        text=text,
        mentions=[Mention(did=did, text="") for did in event.get("mentions") or []],
        references=references,
        attachments=attachments,
        reply_to=event.get("parent_uri") or "",
    )


_TAG = re.compile(r"@([\w][\w.-]*)")


def participant_names(people: list[tuple[str, str, str]]) -> dict[str, str]:
    """(did, handle, display name) -> lowercase name -> DID.

    Full handles always resolve. A handle's first label ("iris" for
    iris.brittanyellich.com) and a one-word display name resolve only when
    no one else in the channel shares them.
    """
    names: dict[str, str] = {}
    loose: dict[str, set[str]] = {}
    for did, handle, display in people:
        if handle:
            names[handle.lower()] = did
            loose.setdefault(handle.split(".")[0].lower(), set()).add(did)
        if display and " " not in display.strip():
            loose.setdefault(display.strip().lower(), set()).add(did)
    for name, dids in loose.items():
        if len(dids) == 1 and name not in names:
            names[name] = next(iter(dids))
    return names


def colibri_mention_facets(text: str, participants: dict[str, str]) -> list[dict]:
    """Mention facets for each @name in `text` that names a participant."""
    facets = []
    for match in _TAG.finditer(text):
        name = match.group(1).rstrip(".-")
        did = participants.get(name.lower())
        if not did:
            continue
        start = len(text[: match.start()].encode())
        end = start + len(("@" + name).encode())
        facets.append(
            {
                "index": {"byteStart": start, "byteEnd": end},
                "features": [
                    {"$type": "social.colibri.beta.richtext.facet#mention", "did": did}
                ],
            }
        )
    return facets
