"""Shared types and utilities for phi's tools."""

import logging
from dataclasses import dataclass, field
from datetime import date

import httpx
from pydantic_ai import RunContext

from bot.config import settings
from bot.core.export_guard import Permissioned
from bot.core.identity import pds_for
from bot.core.inbound import ChannelCapability, ReactionCapability
from bot.memory import NamespaceMemory
from bot.utils.thread import post_line

logger = logging.getLogger("bot.tools")


# --- deps ---


@dataclass(frozen=True)
class WebSourceCapture:
    """Exact extraction retained for continuation reads within one run."""

    requested_url: str
    url: str
    captured_at: str
    content_sha256: str
    content: str
    notebook_cue: str = ""


@dataclass
class PhiDeps:
    """Typed dependencies passed to every tool via RunContext."""

    author_handle: str
    memory: NamespaceMemory | None = None
    # batch-of-notifications context: maps notification post URI -> per-notif data
    # populated by the message handler before calling agent.run; consumed by the
    # post and reaction guards to look up cids,
    # parent/root refs, author handles, and post text. Dynamic system prompts
    # use notification_input to preserve distinct event participants.
    notifications_context: dict | None = None
    # Distinct received events; targets above remain keyed by replyable URI.
    notification_events: list[dict] | None = None
    # per-run memo for the dynamic instruction blocks: pydantic-ai re-evaluates
    # @agent.instructions on every model request in the tool loop, but these
    # blocks must render once per run (stable text keeps the message-history
    # cache prefix intact; several blocks hit the network).
    run_cache: dict[str, str] = field(default_factory=dict)
    # Set only by the scheduled cycle and daily reflection entry points.
    goal_review: bool = False
    library_revision: int | None = None
    web_sources: dict[str, WebSourceCapture] = field(default_factory=dict)
    include_notebook_cues: bool = True
    private_message_id: str = ""
    private_message_context: str = ""
    dm_reactions: ReactionCapability | None = None
    # Set only when a group channel message woke this run (tools/channel.py).
    channel: ChannelCapability | None = None
    # Everything this run loaded that only some people may read. Appended by
    # the code that loads it; see core/export_guard.py.
    permissioned: list[Permissioned] = field(default_factory=list)
    # the prompt that started this run. memory recall is keyed to this and
    # nothing else — the task cues the memory, the way a person's does.
    run_prompt: str = ""
    # the content of the event that woke this run, when something happened
    # rather than a clock firing — an alert's first matched row. It is to an event wake what a notification's post
    # text is to a batch: the material recall keys on (episodic memory,
    # prior coverage), so the run starts as rich as a notification run.
    event_material: str = ""


def notification_input(deps) -> dict:
    """Render/recall every event while retaining separately expanded citations."""
    targets = getattr(deps, "notifications_context", None) or {}
    events = getattr(deps, "notification_events", None)
    if events is None:
        return targets
    return {
        **{f"event:{i}": event for i, event in enumerate(events)},
        **{
            uri: entry
            for uri, entry in targets.items()
            if entry.get("reason") == "cited"
        },
    }


def notification_recall(deps) -> str:
    """Cue memory with received text and its exact immediate reply subject."""
    parts = []
    for uri, event in notification_input(deps).items():
        if parent := event.get("reply_parent"):
            parts.append(
                f"Quoted reply parent {parent['uri']} by @{parent['author_handle']}: "
                + parent["text"]
            )
        if text := event.get("post_text") or event.get("embed_desc"):
            parts.append(f"Received {event.get('uri') or uri}: {text}")
    return "\n".join(parts)


def _is_owner(ctx: RunContext[PhiDeps]) -> bool:
    """Check if the bot's owner is participating in this interaction.

    Single-message mode: direct author_handle check.

    Batch mode (author_handle is empty): unlock only when the owner liked
    or reposted one of phi's posts AND no other authors are present in
    the batch. The "no other authors" guard eliminates the cross-request
    exploit where a stranger's owner-gated request would inherit
    authorization from an unrelated owner like in the same poll window.
    If a stranger is in the batch, likes don't authorize — just re-like
    after the batch clears.
    """
    if ctx.deps.author_handle == settings.owner_handle:
        return True
    if not notification_input(ctx.deps):
        return False

    authors = {e.get("author_handle") for e in notification_input(ctx.deps).values()}
    # any author other than the owner or phi itself means batch is mixed
    if authors - {settings.owner_handle, settings.bluesky_handle}:
        return False

    return any(
        e.get("author_handle") == settings.owner_handle
        and e.get("reason") in ("like", "repost")
        for e in notification_input(ctx.deps).values()
    )


# --- formatting ---


def _relative_age(timestamp: str, today: date) -> str:
    """Turn an ISO timestamp into a human-readable age like '2y ago' or '3d ago'."""
    try:
        post_date = date.fromisoformat(timestamp[:10])
    except (ValueError, TypeError):
        return ""
    delta = today - post_date
    days = delta.days
    if days < 0:
        return ""
    if days == 0:
        return "today"
    if days == 1:
        return "1d ago"
    if days < 30:
        return f"{days}d ago"
    months = days // 30
    if months < 12:
        return f"{months}mo ago"
    years = days // 365
    remaining_months = (days % 365) // 30
    if remaining_months:
        return f"{years}y {remaining_months}mo ago"
    return f"{years}y ago"


def _format_feed_posts(feed_posts, limit: int = 20) -> str:
    """Format feed posts into a readable summary."""
    today = date.today()
    lines = []
    for item in feed_posts[:limit]:
        post = item.post
        likes = post.like_count or 0
        age = _relative_age(post.indexed_at, today) if post.indexed_at else ""
        lines.append(post_line(post, extras=[f"{likes} likes", age], limit=200))
    return "\n\n".join(lines)


def _short_date(iso: str) -> str:
    """Extract YYYY-MM-DD from an ISO timestamp, or return '' if missing."""
    return iso[:10] if iso and len(iso) >= 10 else ""


def _format_user_results(results: list[dict], handle: str) -> list[str]:
    parts = []
    for r in results:
        kind = r.get("kind", "unknown")
        content = r.get("content", "")
        tags = r.get("tags", [])
        tag_str = f"[{', '.join(tags)}]" if tags else ""
        date = _short_date(r.get("created_at", ""))
        date_str = f" ({date})" if date else ""
        parts.append(f"[{kind}]{tag_str}{date_str} {content}")
        parts.extend(f"  source: {uri}" for uri in r.get("source_uris", []))
    return parts


def _format_episodic_results(results: list[dict]) -> list[str]:
    parts = []
    for r in results:
        tags = f" [{', '.join(r['tags'])}]" if r.get("tags") else ""
        date = _short_date(r.get("created_at", ""))
        date_str = f" ({date})" if date else ""
        parts.append(
            f"[note {r.get('id', 'unknown ID')}]{tags}{date_str} {r['content']}"
        )
        parts.extend(f"  source: {uri}" for uri in r.get("source_uris", []))
    return parts


def _format_unified_results(results: list[dict], handle: str) -> list[str]:
    parts = []
    for r in results:
        source = r.get("_source", "")
        content = r.get("content", "")
        tags = r.get("tags", [])
        tag_str = f" [{', '.join(tags)}]" if tags else ""
        date = _short_date(r.get("created_at", ""))
        date_str = f" ({date})" if date else ""
        if source == "user":
            kind = r.get("kind", "unknown")
            parts.append(f"[@{handle} {kind}]{tag_str}{date_str} {content}")
        else:
            parts.append(
                f"[note {r.get('id', 'unknown ID')}]{tag_str}{date_str} {content}"
            )
        parts.extend(f"  source: {uri}" for uri in r.get("source_uris", []))
    return parts


# --- infrastructure ---

# the n8@zzstoatzz.io account is the only one that matters — this is the
# worker `evergreen/worker` deploys to. phi previously called an identically
# named worker under an unrelated org whose allowlist had drifted from that
# source; it was still refusing hub.waow.tech, which is what took these
# checks down for six days.
EVERGREEN_PROXY = "https://evergreen-proxy.n8-3e9.workers.dev"
SERVICE_CHECKS = [
    {"url": "https://api.plyr.fm/health", "name": "plyr api"},
    {"url": "https://plyr.fm", "name": "plyr frontend"},
    {"url": "https://prefect-server.waow.tech/api/health", "name": "prefect"},
    {"url": "https://prefect-metrics.waow.tech/api/health", "name": "grafana"},
    {"url": "https://relay.waow.tech/xrpc/_health", "name": "indigo relay"},
    {"url": "https://zlay.waow.tech/_health", "name": "zlay"},
    # the operator's jetstream v2 instance (docs: stream.waow.tech/llms.txt).
    # /status is the scriptable field report — there is no /health. note this
    # proves the http server answers, NOT that the live tail is advancing;
    # a stalled tail still returns 200. relay-eval is meant to cover it later.
    {"url": "https://stream.waow.tech/status", "name": "stream (jetstream v2)"},
    {"url": "https://coral.fly.dev/health", "name": "trending"},
    {
        "url": "https://leaflet-search-backend.fly.dev/health",
        "name": "standard.site backend",
    },
    {"url": "https://pub-search.waow.tech", "name": "pub-search"},
    # the discovery pool feeds [DISCOVERY POOL]. it was absent from this list,
    # so when hub went behind Cloudflare Access the block silently rendered
    # empty and nothing reported it. anything a context block depends on
    # belongs here.
    {
        "url": "https://hub.waow.tech/api/agents/discovery-pool",
        "name": "discovery pool (hub)",
    },
    {"url": "https://notes.zzstoatzz.io/llms.txt", "name": "operator notes index"},
    {"url": "https://typeahead.waow.tech/stats", "name": "typeahead"},
    {"url": "https://zig-bsky-feed.fly.dev/health", "name": "music-feed"},
    {"url": "https://pollz-backend.fly.dev/health", "name": "pollz"},
]


async def _service_checks() -> list[dict[str, str]]:
    """SERVICE_CHECKS plus the operator's PDS, wherever the DID document says it is."""
    checks = list(SERVICE_CHECKS)
    try:
        pds = await pds_for(settings.owner_did)
    except ValueError as e:
        logger.warning(f"operator PDS is unresolvable, so it goes unchecked: {e}")
    else:
        checks.append({"url": f"{pds}/xrpc/_health", "name": "operator PDS"})
    return checks


def _blocked_hosts(response: httpx.Response) -> list[str]:
    """URLs the proxy named in a 403, or [] if it wasn't that shape."""
    try:
        body = response.json()
    except Exception:
        return []
    if not isinstance(body, dict) or body.get("error") != "blocked hosts":
        return []
    blocked = body.get("blocked")
    return (
        [u for u in blocked if isinstance(u, str)] if isinstance(blocked, list) else []
    )


async def _check_services_impl() -> str:
    """Hit the evergreen proxy with all service checks. Returns formatted status.

    The proxy enforces its own host allowlist and rejects a batch containing
    any disallowed host with a 403 naming them — so one unlisted host takes
    down every check. That happened for six days (hub was added here on
    2026-07-24, to the proxy only on 2026-07-30) and nothing noticed, because
    the failure was returned to phi as a string and never logged. Now: drop
    the named hosts, retry the rest, and report the dropped ones as
    unmonitored rather than losing the whole picture. Failures log at warning
    so a monitor that stops monitoring is visible in telemetry.
    """
    unmonitored: list[str] = []
    requested = await _service_checks()
    async with httpx.AsyncClient(timeout=30) as client:
        checks = list(requested)
        try:
            r = await client.post(EVERGREEN_PROXY, json={"checks": checks})
            if r.status_code == 403 and (blocked := _blocked_hosts(r)):
                unmonitored = blocked
                logger.warning(
                    f"evergreen proxy refuses {len(blocked)} host(s) — not on its "
                    f"allowlist, so they go unchecked: {', '.join(blocked)}"
                )
                checks = [c for c in checks if c["url"] not in set(blocked)]
                r = await client.post(EVERGREEN_PROXY, json={"checks": checks})
            r.raise_for_status()
            results = r.json()
        except Exception as e:
            logger.warning(f"evergreen proxy unreachable: {e}")
            return f"evergreen proxy unreachable: {e}"

    failures: list[str] = []
    healthy: list[str] = []

    checks = results if isinstance(results, list) else results.get("results", [])
    # build name lookup from our request
    name_by_url = {c["url"]: c["name"] for c in requested}

    for check in checks:
        url = check.get("url", "")
        name = name_by_url.get(url, url)
        status = check.get("status")
        ms = check.get("ms", "?")
        ok = check.get("ok", False)

        if ok:
            healthy.append(f"{name}: ok ({ms}ms)")
        else:
            error = check.get("error", f"status {status}")
            failures.append(f"{name}: DOWN ({error})")

    parts: list[str] = []
    if failures:
        parts.append("FAILURES:\n" + "\n".join(failures))
    parts.append(f"{len(healthy)}/{len(healthy) + len(failures)} services healthy")
    if unmonitored:
        names = ", ".join(name_by_url.get(u, u) for u in unmonitored)
        parts.append(
            f"UNMONITORED ({len(unmonitored)}): {names} — the proxy's allowlist "
            "does not cover these, so their status is unknown, not healthy."
        )
    if not failures:
        parts.append("\n".join(healthy))

    return "\n".join(parts)
