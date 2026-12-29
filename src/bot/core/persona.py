"""Temporary voice experiments with automatic expiry, separate from live personality."""

from __future__ import annotations

import time
from datetime import UTC, datetime

from bot.core.atproto_client import BotClient
from bot.utils.time import relative_when

PERSONA_COLLECTION = "io.zzstoatzz.phi.persona"
PERSONA_RKEY = "self"
PERSONA_MAX_CHARS = 600
PERSONA_MAX_DAYS = 7

_TTL_SECONDS = 300
_cache: dict = {"text": "", "until": 0.0}


def invalidate_persona_cache() -> None:
    _cache["text"] = ""
    _cache["until"] = 0.0


def _parse(ts: str) -> datetime | None:
    try:
        parsed = datetime.fromisoformat(ts)
    except (ValueError, TypeError):
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


def render_persona(value: dict, now: datetime | None = None) -> str:
    """Pure renderer. Empty string when expired or malformed — an expired
    persona simply stops existing in context, no tombstone."""
    now = now or datetime.now(UTC)
    text = (value.get("text") or "").strip()
    expires = _parse(value.get("expiresAt", ""))
    if not text or expires is None or expires <= now:
        return ""
    adopted = value.get("adoptedAt", "")
    adopted_part = f", tried on {relative_when(adopted)}" if adopted else ""
    remaining = expires - now
    days = remaining.days
    left = f"{days}d" if days >= 1 else f"{remaining.seconds // 3600}h"
    return (
        f"[PERSONA EXPERIMENT{adopted_part}, expires in {left} — a voice "
        "you chose to try on (drop it early whenever "
        "it stops being interesting). Your policies and public-delivery "
        "craft rules still apply. Lasting voice changes belong in your "
        "live personality. Load revise-personality for either change.]\n"
        + text[:PERSONA_MAX_CHARS]
    )


async def get_persona_block(client: BotClient) -> str:
    """Read + render the persona record. Cached 5min; empty when unset."""
    now = time.time()
    if _cache["text"] and now < _cache["until"]:
        return _cache["text"]
    await client.authenticate()
    if not client.client.me:
        return ""
    try:
        response = client.client.com.atproto.repo.get_record(
            params={
                "repo": client.client.me.did,
                "collection": PERSONA_COLLECTION,
                "rkey": PERSONA_RKEY,
            }
        )
        value = dict(response.value) if response.value else {}
    except Exception:
        value = {}
    block = render_persona(value)
    _cache["text"] = block
    expires = _parse(value.get("expiresAt", ""))
    _cache["until"] = min(now + _TTL_SECONDS, expires.timestamp()) if expires else now
    return block
