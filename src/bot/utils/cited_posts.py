"""Cited-post extraction and resolution.

When a notification references another bluesky post — via a link facet or a
record-embed (quote / recordWithMedia) — surface the referenced post as a
structured citation alongside the notification. That lets ``post(in_reply_to=...)``
target it through the safe tool path instead of forcing phi to construct URLs from
prose text.

Two pieces:
  - :func:`extract_cited_references` walks a record and returns refs.
  - :func:`resolve_cited_entry` resolves a ref to a full context entry.

Handle→DID resolution uses :class:`atproto.AsyncIdResolver` (DNS + HTTP fallback,
which is the right thing for migrated handles).
"""

import logging

from atproto import AsyncIdResolver, AtUri

from bot.core.post_reading import post_uri_from_url
from bot.utils.thread import (
    describe_embed,
    extract_image_urls,
    extract_posts_chronological,
    facet_links,
    post_embed,
    quoted_uri,
    render_thread,
    resolve_facet_links,
)

logger = logging.getLogger("bot.utils.cited_posts")

_id_resolver = AsyncIdResolver()

CITED_THREAD_DEPTH = 6
CITED_THREAD_CHARS = 6000


def _cited_thread_context(thread_node) -> str:
    if len(extract_posts_chronological(thread_node)) <= 1:
        return ""
    context = render_thread(thread_node)
    if len(context) > CITED_THREAD_CHARS:
        return (
            context[:CITED_THREAD_CHARS]
            + "\n… cut here; the read-thread skill reads the rest."
        )
    return context


def _parse_bsky_post_url(url: str) -> tuple[str, str] | None:
    """Return (handle_or_did, rkey) if url is a bsky.app post URL, else None."""
    uri = post_uri_from_url(url.strip())
    return _ref_from_at_uri(uri) if uri else None


def _ref_from_at_uri(uri: str) -> tuple[str, str] | None:
    """Return (did, rkey) for an app.bsky.feed.post at-uri, else None."""
    try:
        parsed = AtUri.from_str(uri)
    except Exception:
        return None
    if parsed.collection != "app.bsky.feed.post" or not parsed.rkey:
        return None
    return parsed.host, parsed.rkey


def extract_cited_references(record, view_embed=None) -> list[dict]:
    """Walk a post record and return cited bsky-post references.

    Each ref is ``{"handle_or_did": str, "rkey": str, "source": str}``.
    Refs to the same (handle_or_did, rkey) are deduped. The caller resolves
    handles to DIDs via :func:`resolve_cited_entry`.
    """
    refs: list[dict] = []
    seen: set[tuple[str, str]] = set()

    def _add(handle_or_did: str, rkey: str, source: str) -> None:
        key = (handle_or_did, rkey)
        if key in seen:
            return
        seen.add(key)
        refs.append({"handle_or_did": handle_or_did, "rkey": rkey, "source": source})

    for _, uri in facet_links(record):
        if parsed := _parse_bsky_post_url(uri):
            _add(*parsed, "facet")

    embed = (
        record.get("embed")
        if isinstance(record, dict)
        else getattr(record, "embed", None)
    )
    uri = quoted_uri(embed)
    if (
        uri
        and (view_embed is None or quoted_uri(view_embed) == uri)
        and (parsed := _ref_from_at_uri(uri))
    ):
        _add(*parsed, "embed")

    return refs


async def resolve_cited_entry(client, ref: dict, cited_by_uri: str) -> dict | None:
    """Resolve a cited-ref into a notifications_context entry.

    Resolves handle→DID if needed (via ``AsyncIdResolver``), fetches the post
    via ``client.get_posts`` to get cid + reply refs, and returns an entry
    in the same shape used by ``post(in_reply_to=...)``.

    Returns ``None`` if the handle doesn't resolve or the post can't be fetched.
    """
    handle_or_did = ref.get("handle_or_did", "")
    rkey = ref.get("rkey", "")
    if not handle_or_did or not rkey:
        return None

    if handle_or_did.startswith("did:"):
        did = handle_or_did
    else:
        try:
            did = await _id_resolver.handle.resolve(handle_or_did)
        except Exception as e:
            logger.warning(f"handle resolve failed for {handle_or_did!r}: {e}")
            return None
        if not did:
            logger.warning(f"handle {handle_or_did!r} did not resolve to a DID")
            return None

    cited_uri = f"at://{did}/app.bsky.feed.post/{rkey}"

    try:
        posts_resp = await client.get_posts([cited_uri])
    except Exception as e:
        logger.warning(f"failed to fetch cited post {cited_uri}: {e}")
        return None
    if not posts_resp.posts:
        return None
    post = posts_resp.posts[0]

    if hasattr(post.record, "reply") and post.record.reply:
        root_uri = post.record.reply.root.uri
        root_cid = post.record.reply.root.cid
    else:
        root_uri = cited_uri
        root_cid = post.cid

    # The cited post is often the root of a conversation the citer wants read
    # ("analyze this thread"). Without its replies phi answers from the root
    # alone, so pull the thread around it the same way mentions get theirs.
    thread_context = ""
    try:
        thread_data = await client.get_thread(cited_uri, depth=CITED_THREAD_DEPTH)
        thread_context = _cited_thread_context(thread_data.thread)
    except Exception as e:
        logger.debug(f"thread unavailable for cited post {cited_uri}: {e}")

    embed = post_embed(post)

    return {
        "uri": cited_uri,
        "cid": post.cid,
        "reason": "cited",
        "cited_by": cited_by_uri,
        "author_handle": post.author.handle,
        "author_did": getattr(post.author, "did", ""),
        "post_text": resolve_facet_links(post.record),
        "embed_desc": describe_embed(embed) if embed else "",
        "image_urls": extract_image_urls(embed) if embed else [],
        "root_uri": root_uri,
        "root_cid": root_cid,
        "thread_uri": root_uri,
        "thread_context": thread_context,
        "reply_count": getattr(post, "reply_count", None) or 0,
        "quote_count": getattr(post, "quote_count", None) or 0,
        "indexed_at": getattr(post, "indexed_at", "") or "",
        "cited_refs": [],
    }
