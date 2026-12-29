"""Where [SPECULATION] material comes from. Each source fails on its own."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta

import httpx
from atproto_client.models.utils import get_model_as_dict

from bot.config import settings
from bot.core import identity
from bot.core.atproto_client import BotClient
from bot.core.discovery_pool import _fetch_pool
from bot.core.influences import read_influences
from bot.core.public_memory import _list_records
from bot.core.speculation import Item, Source, parse_time, references
from bot.memory.encounters import ENCOUNTER_NAMESPACE, read_recent_encounters


def _short(text: str, n: int = 100) -> str:
    return " ".join((text or "").split())[:n]


async def cards(client: BotClient) -> list[Item]:
    """Her Semble cards, grouped by collection and by what they cite."""
    await client.authenticate()
    assert client.client.me is not None
    did = client.client.me.did
    records, links = await asyncio.gather(
        asyncio.to_thread(_list_records, client, did, "network.cosmik.card"),
        asyncio.to_thread(_list_records, client, did, "network.cosmik.collectionLink"),
    )
    shelves: dict[str, set[str]] = {}
    for link in links:
        value = get_model_as_dict(link.value) if link.value else {}
        card = (value.get("card") or {}).get("uri", "")
        coll = (value.get("collection") or {}).get("uri", "")
        if card and coll:
            shelves.setdefault(card, set()).add(f"collection:{coll}")
    items = []
    for record in records:
        value = get_model_as_dict(record.value) if record.value else {}
        content = value.get("content") or {}
        url = content.get("url", "") if isinstance(content, dict) else ""
        meta = (content.get("metadata") or {}) if isinstance(content, dict) else {}
        text = content.get("text", "") if isinstance(content, dict) else ""
        title = _short(meta.get("title") or url or text)
        items.append(
            Item(
                key=f"card:{record.uri}",
                kind="card",
                title=title or "untitled card",
                link=record.uri,
                touched=parse_time(value.get("createdAt")),
                groups=references(f"{url} {text}") | shelves.get(record.uri, set()),
            )
        )
    return items


async def influences(client: BotClient) -> list[Item]:
    await client.authenticate()
    assert client.client.me is not None
    did = client.client.me.did
    async with httpx.AsyncClient(timeout=10) as http:
        choices = await read_influences(http, await identity.pds_for(did), did)
    return [
        Item(
            key=f"influence:{c.uri}",
            kind="influence",
            title=_short(c.value.reason),
            link=f"https://bsky.app/profile/{c.value.actor_did}",
            touched=c.value.updated_at,
            groups=frozenset({f"actor:{c.value.actor_did.lower()}"})
            | references(" ".join(str(w) for w in c.value.works)),
        )
        for c in choices
        if c.value.active
    ]


async def liked() -> list[Item]:
    """Posts the operator liked, from the hub's discovery pool."""
    items = []
    for entry in await _fetch_pool():
        actor = {f"actor:{entry['did'].lower()}", f"actor:{entry['handle'].lower()}"}
        for post in entry["sample_posts"]:
            items.append(
                Item(
                    key=f"liked:{post['uri']}",
                    kind="liked",
                    title=f"@{entry['handle']}: {_short(post['text'])}",
                    link=post["uri"],
                    touched=parse_time(post["liked_at"]),
                    groups=frozenset(actor) | references(post["text"]),
                )
            )
    return items


def encounters(memory, now: datetime) -> Source:
    async def read() -> list[Item]:
        recent = await read_recent_encounters(
            memory.client,
            ENCOUNTER_NAMESPACE,
            since=now - timedelta(hours=24),
            until=now,
            limit=20,
        )
        return [
            Item(
                key=f"encounter:{row['id']}",
                kind="encounter",
                title=f"{row.get('reason', '')} from @{row.get('actor_handle', '')}: "
                + _short(row.get("content", "")),
                link=row.get("event_uri", ""),
                touched=parse_time(row.get("indexed_at")),
                groups=frozenset({f"actor:{str(row.get('actor_did', '')).lower()}"}),
            )
            for row in recent["rows"]
        ]

    return read


def feed(client: BotClient, name: str = "for-you") -> Source:
    """A wider feed than her own orbit."""

    async def read() -> list[Item]:
        response = await client.get_feed(settings.saved_feeds[name], limit=30)
        items = []
        for entry in response.feed or []:
            post = get_model_as_dict(entry.post)
            record = post.get("record") or {}
            author = post.get("author") or {}
            items.append(
                Item(
                    key=f"feed:{post['uri']}",
                    kind="feed",
                    title=f"@{author.get('handle', '')}: {_short(record.get('text', ''))}",
                    link=post["uri"],
                    touched=parse_time(record.get("createdAt")),
                    groups=frozenset({f"actor:{str(author.get('did', '')).lower()}"}),
                )
            )
        return items

    return read
