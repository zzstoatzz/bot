"""Hub supplies readable samples. Phi keeps her notebook and conversation local.

Scheduled runs explore broadly. Only notifications narrow the pool by topic.
Hydrate replies before attributing a remark to anyone in the thread.
"""

import logging
import time
from typing import Protocol, TypedDict

import httpx
from fastmcp import Client

from bot.config import settings
from bot.memory import NamespaceMemory, notebook
from bot.services.recovery_events import allowed_endpoint
from bot.utils.thread import post_line

logger = logging.getLogger("bot.discovery_pool")

TOP_N = 30
RELEVANT_N = 3
TEXT_TRUNCATE = 140
SAMPLE_LIMIT = 3
BROWSE_SAMPLE_LIMIT = 1
HTTP_TIMEOUT = 10
APPVIEW = "https://public.api.bsky.app"
_BLOCK_TTL_SECONDS = 300  # 5min, mirrors other PDS state blocks
_block_cache: dict = {"text": "", "fetched_at": 0.0}
# entry-text -> embedding, so a stable pool is embedded once, not per batch
_vector_cache: dict[str, list[float]] = {}


class _SamplePost(TypedDict):
    uri: str
    text: str
    liked_at: str


class _Entry(TypedDict):
    handle: str
    did: str
    likes_in_window: int
    last_liked_at: str
    sample_posts: list[_SamplePost]


def _short(text: str, n: int = TEXT_TRUNCATE) -> str:
    text = (text or "").strip().replace("\n", " ")
    if len(text) <= n:
        return text
    return text[: n - 1].rstrip() + "…"


async def _fetch_pool() -> list[_Entry]:
    endpoint, token = settings.recovery_mcp_url, settings.recovery_mcp_token
    if not endpoint or not token or not allowed_endpoint(endpoint):
        logger.warning("Discovery unavailable without the private Hub connection")
        return []
    try:
        async with Client(
            endpoint.removesuffix("/phi/mcp") + "/hub/mcp",
            auth=token.get_secret_value(),
            timeout=HTTP_TIMEOUT,
        ) as client:
            result = await client.call_tool(
                "read_hub_asset", {"asset": "discovery_pool"}
            )
            return result.data["authors"]
    except Exception as exc:
        logger.warning("Hub discovery unavailable (%s)", type(exc).__name__)
        return []


async def _fetch_posts(uris: list[str]) -> list[dict]:
    posts: list[dict] = []
    async with httpx.AsyncClient(timeout=HTTP_TIMEOUT) as client:
        for start in range(0, len(uris), 25):
            response = await client.get(
                f"{APPVIEW}/xrpc/app.bsky.feed.getPosts",
                params=[("uris", uri) for uri in uris[start : start + 25]],
            )
            response.raise_for_status()
            posts.extend(response.json().get("posts") or [])
    return posts


async def _hydrate(
    uris: list[str],
) -> tuple[dict[str, dict], dict[str, dict | None]]:
    """Appview views of the samples, and each reply sample's parent.

    Top-level samples are absent from the second map. A reply whose parent
    cannot be hydrated maps to None, so the render still says it is a reply.
    """
    posts = await _fetch_posts(uris)
    views = {post["uri"]: post for post in posts if post.get("uri")}
    parents = {
        post["uri"]: parent
        for post in posts
        if (
            parent := ((post.get("record") or {}).get("reply") or {})
            .get("parent", {})
            .get("uri")
        )
    }
    if not parents:
        return views, {}
    hydrated = {
        post["uri"]: post for post in await _fetch_posts(sorted(set(parents.values())))
    }
    return views, {uri: hydrated.get(parent) for uri, parent in parents.items()}


def _short_view(view: dict) -> dict:
    record = view.get("record") or {}
    return {**view, "record": {**record, "text": _short(record.get("text") or "")}}


def _render_sample(
    handle: str,
    post: _SamplePost,
    views: dict[str, dict],
    contexts: dict[str, dict | None],
) -> list[str]:
    uri = post.get("uri", "")
    view = {"uri": uri, "author": {"handle": handle}, **views.get(uri, {})}
    view["record"] = {**(view.get("record") or {}), "text": post.get("text") or ""}
    lines = [f"  · {post_line(_short_view(view))}"]
    if uri in contexts:
        parent = contexts[uri]
        if parent is None:
            lines.append("    ↳ a reply; the post it answers is unavailable")
        else:
            lines.append(f"    ↳ a reply to {post_line(_short_view(parent))}")
    return lines


def _render(
    entries: list[_Entry],
    *,
    ranked: bool,
    samples: int,
    views: dict[str, dict] | None = None,
    contexts: dict[str, dict | None] | None = None,
) -> str:
    if not entries:
        return ""
    scope = (
        "the few most relevant to what you're being talked to about right now"
        if ranked
        else "all of them, so you can look around"
    )
    lines = [
        (
            f"[DISCOVERY POOL — people the operator has been liking (×N, last "
            f"date); {scope}. strangers worth knowing, and the clearest read you "
            "get on his taste — the samples are their real writing. don't lift "
            "anyone's sentences; attribute ideas you carry out. warm leads.]"
        )
    ]
    for e in entries:
        likes = e.get("likes_in_window", 0)
        last = e.get("last_liked_at", "")
        lines.append("")
        lines.append(f"@{e['handle']} ×{likes}{f' ({last[5:10]})' if last else ''}")
        for post in e["sample_posts"][:samples]:
            if _short(post.get("text") or ""):
                lines.extend(
                    _render_sample(e["handle"], post, views or {}, contexts or {})
                )
    return "\n".join(lines)


async def _render_hydrated(entries: list[_Entry], *, ranked: bool, samples: int) -> str:
    uris = [
        post["uri"]
        for e in entries
        for post in e["sample_posts"][:samples]
        if post.get("uri")
    ]
    try:
        views, contexts = await _hydrate(uris) if uris else ({}, {})
    except Exception as e:
        logger.warning(
            f"discovery pool reply hydration failed: {type(e).__name__}: {e}"
        )
        block = _render(entries, ranked=ranked, samples=samples)
        return block and (
            f"{block}\n\n(reply context unavailable this run: any sample may be "
            "a reply in someone else's thread. read it before treating it as standalone.)"
        )
    return _render(
        entries, ranked=ranked, samples=samples, views=views, contexts=contexts
    )


async def get_filtered_pool(
    memory: NamespaceMemory | None, top_n: int = TOP_N, *, browse: bool = False
) -> list[_Entry]:
    """Only private browsing uses the notebook. Never publish its exclusions."""
    try:
        filed = notebook.filed_people() if browse else set()
    except Exception:
        logger.warning("Skipping discovery while the notebook is unavailable")
        return []
    kept = []
    for entry in await _fetch_pool():
        handle = entry["handle"]
        if (
            handle == settings.bluesky_handle
            or handle in filed
            or entry["did"] in filed
        ):
            continue
        try:
            if memory and await memory.get_interaction_count(handle):
                continue
        except Exception as exc:
            logger.warning("Interaction check unavailable (%s)", type(exc).__name__)
            return kept
        kept.append(entry)
        if len(kept) >= top_n:
            break
    return kept


class Embedder(Protocol):
    """Just the embedding call. Ranking needs nothing else from memory, and
    naming that keeps the dependency honest (and stubbable without a cast)."""

    async def embed(self, text: str) -> list[float]: ...


def _cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = sum(x * x for x in a) ** 0.5
    nb = sum(y * y for y in b) ** 0.5
    return dot / (na * nb) if na and nb else 0.0


def _entry_text(e: _Entry) -> str:
    """What an entry is 'about' — the handle plus what they actually post."""
    recent = sorted(
        e["sample_posts"], key=lambda p: p.get("liked_at", ""), reverse=True
    )
    posts = " ".join(p["text"] for p in recent)
    return f"@{e.get('handle', '')} {posts}".strip()


async def _rank_by_relevance(
    entries: list[_Entry], seed: str, embedder: Embedder
) -> list[_Entry]:
    """Order the pool by cosine similarity to the current conversation.

    Entry vectors are cached by text, so a stable pool costs one embedding
    (the seed) per batch rather than one per stranger.
    """
    seed_vec = await embedder.embed(seed[:2000])
    scored: list[tuple[float, _Entry]] = []
    for e in entries:
        text = _entry_text(e)
        if not text:
            continue
        if text not in _vector_cache:
            _vector_cache[text] = await embedder.embed(text[:2000])
        scored.append((_cosine(seed_vec, _vector_cache[text]), e))
    scored.sort(key=lambda pair: pair[0], reverse=True)
    # bound the cache to the pool's working set plus churn
    if len(_vector_cache) > 200:
        for key in list(_vector_cache)[:100]:
            del _vector_cache[key]
    return [e for _, e in scored]


async def get_discovery_pool_block(
    memory: NamespaceMemory | None,
    seed: str = "",
    embedder: Embedder | None = None,
) -> str:
    embedder = embedder or memory
    ranked_run = bool(seed.strip() and embedder is not None)
    now = time.monotonic()
    if (
        not ranked_run
        and _block_cache["text"]
        and now - _block_cache["fetched_at"] < _BLOCK_TTL_SECONDS
    ):
        return _block_cache["text"]
    entries = await get_filtered_pool(memory, browse=not ranked_run)
    if not entries:
        return ""

    if ranked_run and embedder is not None:
        try:
            ranked = await _rank_by_relevance(entries, seed, embedder)
        except Exception as exc:
            logger.warning("Discovery ranking failed (%s)", type(exc).__name__)
            return await _render_hydrated(
                entries, ranked=False, samples=BROWSE_SAMPLE_LIMIT
            )
        return await _render_hydrated(
            ranked[:RELEVANT_N], ranked=True, samples=SAMPLE_LIMIT
        )

    block = await _render_hydrated(entries, ranked=False, samples=BROWSE_SAMPLE_LIMIT)
    _block_cache.update(text=block, fetched_at=now)
    return block
