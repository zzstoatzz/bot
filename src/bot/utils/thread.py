"""Thread utilities for ATProto thread operations."""

from collections.abc import Callable
from typing import Any


def _field(obj, name: str, default=None):
    """``obj.name`` on an atproto model, ``obj[name]`` or its camelCase on appview JSON."""
    if obj is None:
        return default
    if isinstance(obj, dict):
        camel = name.split("_")[0] + "".join(w.title() for w in name.split("_")[1:])
        value = obj.get(name, obj.get(camel))
    else:
        value = getattr(obj, name, None)
    return default if value is None else value


def _type(obj) -> str:
    return _field(obj, "$type") or _field(obj, "py_type", "")


def facet_links(record):
    for facet in _field(record, "facets", []):
        for feature in _field(facet, "features", []):
            uri = _field(feature, "uri")
            if (
                _type(feature) == "app.bsky.richtext.facet#link"
                and isinstance(uri, str)
                and uri
            ):
                yield _field(facet, "index"), uri


def resolve_facet_links(record) -> str:
    """Expand shortened links at UTF-8 boundaries, preserving meaningful labels."""
    text = _field(record, "text", "")
    encoded = text.encode()
    replacements = []
    links = []
    for index, uri in facet_links(record):
        start, end = _field(index, "byte_start"), _field(index, "byte_end")
        label = ""
        if (
            isinstance(start, int)
            and isinstance(end, int)
            and 0 <= start < end <= len(encoded)
        ):
            try:
                label = encoded[start:end].decode()
            except UnicodeDecodeError:
                pass
        if label == uri:
            continue
        if label.endswith(("...", "…")) or uri in {
            f"https://{label}",
            f"http://{label}",
        }:
            replacements.append((start, end, uri))
        else:
            links.append(f"  link {label!r}: {uri}" if label else f"  link: {uri}")
    boundary = len(encoded)
    for start, end, uri in sorted(replacements, reverse=True):
        if end <= boundary:
            encoded = encoded[:start] + uri.encode() + encoded[end:]
            boundary = start
    return "\n".join([encoded.decode(), *links])


def image_items(embed) -> list:
    kind = _type(embed).split("#")[0]
    if kind == "app.bsky.embed.images":
        return _field(embed, "images", [])
    if kind == "app.bsky.embed.gallery":
        return [
            item
            for item in _field(embed, "items", [])
            if _type(item).endswith(("#image", "#viewImage"))
        ]
    return []


def quote_record(embed):
    if _type(embed).split("#")[0] == "app.bsky.embed.recordWithMedia":
        embed = _field(embed, "record")
    if _type(embed).split("#")[0] == "app.bsky.embed.record":
        return _field(embed, "record")
    return None


_UNAVAILABLE = {
    "viewBlocked": "blocked",
    "viewDetached": "detached",
    "viewNotFound": "not found",
}


def quoted_uri(embed) -> str | None:
    record = quote_record(embed)
    if _type(record).split("#")[-1] in _UNAVAILABLE:
        return None
    return _field(record, "uri")


def describe_embed(embed) -> str | None:
    """Read record evidence or a hydrated view, in SDK or wire format."""
    kind = _type(embed).split("#")[0]
    if kind == "app.bsky.embed.recordWithMedia":
        return (
            " ".join(
                desc
                for key in ("media", "record")
                if (desc := describe_embed(_field(embed, key)))
            )
            or None
        )
    if items := image_items(embed):
        return " ".join(
            f"[image: {_field(i, 'alt', '').strip() or 'no alt text'}]" for i in items
        )
    if kind == "app.bsky.embed.external":
        ext = _field(embed, "external")
        card = " — ".join(
            v for k in ("title", "description", "uri") if (v := _field(ext, k))
        )
        return f"[link: {card}]" if card else None
    if kind == "app.bsky.embed.video":
        alt = _field(embed, "alt")
        return f"[video: {alt}]" if alt else "[video]"
    if (rec := quote_record(embed)) is None:
        return None
    if status := _UNAVAILABLE.get(_type(rec).split("#")[-1]):
        return f"[quote {status}]"
    uri = _field(rec, "uri", "")
    value = _field(rec, "value")
    if value is None or (uri and "/app.bsky.feed.post/" not in uri):
        return f"[record: {uri}]" if uri else None
    handle = _field(_field(rec, "author"), "handle", "?")
    parts = [resolve_facet_links(value)]
    parts.extend(describe_embed(e) for e in _field(rec, "embeds", []))
    content = " ".join(p for p in parts if p)
    return f"[quoting @{handle}: {content}]" + (f" [{uri}]" if uri else "")


def extract_image_urls(embed) -> list[str]:
    """Only hydrated media owned by this post can supply image URLs."""
    if _type(embed) == "app.bsky.embed.recordWithMedia#view":
        embed = _field(embed, "media")
    if not _type(embed).endswith("#view"):
        return []
    return [url for item in image_items(embed) if (url := _field(item, "fullsize"))]


def post_embed(post):
    return _field(post, "embed") or _field(_field(post, "record"), "embed")


def _plural(n: int, word: str) -> str:
    if n == 1:
        return f"{n} {word}"
    return f"{n} {word[:-1]}ies" if word.endswith("y") else f"{n} {word}s"


def engagement(post) -> str:
    """``"3 replies, 1 quote"`` for a post view, or ``""`` when nobody answered it."""
    parts = []
    if replies := _field(post, "reply_count", 0):
        parts.append(_plural(replies, "reply"))
    if quotes := _field(post, "quote_count", 0):
        parts.append(_plural(quotes, "quote"))
    return ", ".join(parts)


def post_text(post) -> str:
    return resolve_facet_links(_field(post, "record"))


def post_line(
    post, *, extras: list[str] | None = None, limit: int | None = None
) -> str:
    """The one way a post is shown: ``@handle [at-uri] (N replies, M quotes): text``.

    Every surface used to render posts its own way, and most dropped the uri
    or the reply count, so phi saw a post with no way to open it and no sign
    anyone had answered it (asked "what did it say to the movies question?"
    about a reply it could have read, 2026-10-20). Takes atproto views or
    appview JSON. ``extras`` (likes, age) go inside the parentheses.
    """
    handle = _field(_field(post, "author"), "handle", "?")
    uri = _field(post, "uri", "")
    text = post_text(post)
    if limit and len(text) > limit:
        text = text[: limit - 1] + "…"
    meta = ", ".join(p for p in [engagement(post), *(extras or [])] if p)
    head = f"@{handle} [{uri}]" + (f" ({meta})" if meta else "")

    embed_desc = describe_embed(post_embed(post))
    if embed_desc:
        return f"{head}: {text}\n  {embed_desc}" if text else f"{head}: {embed_desc}"
    return f"{head}: {text}" if text else f"{head}: [no text]"


def describe_post(post) -> str:
    """Build a full text representation of a post including embeds."""
    return post_line(post)


def traverse_thread(
    thread_node,
    visit: Callable[[Any], None],
    *,
    include_parent: bool = True,
    include_replies: bool = True,
):
    """Recursively traverse a thread structure and call visit() on each post.

    Args:
        thread_node: ATProto thread node with optional .post, .parent, .replies
        visit: Callback function called for each post node
        include_parent: Whether to traverse up to parent posts
        include_replies: Whether to traverse down to reply posts

    Example:
        posts = []
        traverse_thread(thread_data.thread, lambda node: posts.append(node.post))
    """
    if not thread_node or not hasattr(thread_node, "post"):
        return

    # Visit this node
    visit(thread_node)

    # Traverse parent chain (moving up the thread)
    if include_parent and hasattr(thread_node, "parent") and thread_node.parent:
        traverse_thread(
            thread_node.parent, visit, include_parent=True, include_replies=False
        )

    # Traverse replies (moving down the thread)
    if include_replies and hasattr(thread_node, "replies") and thread_node.replies:
        for reply in thread_node.replies:
            traverse_thread(reply, visit, include_parent=False, include_replies=True)


def extract_posts_chronological(thread_node) -> list[Any]:
    """Extract all posts from a thread in chronological order.

    Args:
        thread_node: ATProto thread node

    Returns:
        List of post objects sorted by timestamp
    """
    posts = []

    def collect(node):
        if hasattr(node, "post"):
            posts.append(node.post)

    traverse_thread(thread_node, collect)

    # Sort by indexed timestamp
    posts.sort(key=lambda p: p.indexed_at if hasattr(p, "indexed_at") else "")
    return posts


def _loaded_replies(node) -> list:
    replies = [r for r in (_field(node, "replies") or []) if _field(r, "post")]
    return sorted(replies, key=lambda r: _field(_field(r, "post"), "indexed_at", ""))


def render_thread(thread_node, *, indent: str = "  ", branch=None) -> str:
    """A thread as phi reads it: the parent chain, then each reply nested under
    the post it answers, with a marker wherever replies exist but weren't loaded.

    The flat chronological list this replaced lost who was answering whom and
    gave no sign that a branch went deeper than the fetch. Same shape as the
    read-thread skill's output, so a thread looks the same however phi got it.
    """
    if not thread_node or not _field(thread_node, "post"):
        return (
            render_thread(branch) if branch else "No previous messages in this thread."
        )

    # The second fetch points up through parents. Follow those edges down only where the root view stops.
    continuation = {}
    child = branch
    while (parent := _field(child, "parent")) and _field(parent, "post"):
        uri = _field(_field(parent, "post"), "uri")
        if not uri or uri in continuation:
            break
        continuation[uri] = child
        child = parent

    ancestors = []
    parent = _field(thread_node, "parent")
    while parent is not None and _field(parent, "post"):
        ancestors.append(parent)
        parent = _field(parent, "parent")
    lines = [post_line(_field(a, "post")) for a in reversed(ancestors)]

    branch_uri = _field(_field(branch, "post"), "uri")
    reached = False

    def walk(node, depth: int) -> None:
        nonlocal reached
        pad = indent * depth
        post = _field(node, "post")
        reached |= _field(post, "uri") == branch_uri
        lines.append(pad + post_line(post).replace("\n", "\n" + pad))
        replies = _loaded_replies(node)
        if extra := continuation.pop(_field(post, "uri"), None):
            target = _field(_field(extra, "post"), "uri")
            if target and all(
                _field(_field(r, "post"), "uri") != target for r in replies
            ):
                replies.append(extra)
        for reply in replies:
            walk(reply, depth + 1)
        if (missing := _field(post, "reply_count", 0) - len(replies)) > 0:
            lines.append(
                f"{pad}{indent}… {_plural(missing, 'more reply')}"
                f" below, read-thread from [{_field(post, 'uri', '')}]"
            )

    walk(thread_node, 0)
    if branch_uri and not reached:
        lines.extend(["", "[Separate branch]", render_thread(branch)])
    return "\n".join(lines)


def build_thread_context(thread_node) -> str:
    """Conversational context for a notification: see :func:`render_thread`."""
    return render_thread(thread_node)


def thread_root_view(thread_node, root_uri: str) -> tuple[str, str]:
    """``(author_handle, text)`` of the thread's root post, or ``("", "")``.

    The root is the post whose uri is ``root_uri``; when the fetched thread
    does not reach it, the earliest post stands in. A reply's context used
    to be a flat list where the root was only the first line — nothing
    said whose thread it was, which is the first thing a person tagged into
    a thread looks at (the marble-cake replies, 2026-09-02).
    """
    posts = extract_posts_chronological(thread_node) if thread_node else []
    if not posts:
        return "", ""
    root = next((p for p in posts if getattr(p, "uri", "") == root_uri), posts[0])
    handle = getattr(getattr(root, "author", None), "handle", "") or ""
    record = getattr(root, "record", None)
    text = (
        resolve_facet_links(record)
        if record is not None and hasattr(record, "text")
        else ""
    )
    return handle, text


def thread_has(thread_node, uri: str) -> bool:
    found = False

    def visit(node):
        nonlocal found
        found = found or getattr(getattr(node, "post", None), "uri", "") == uri

    traverse_thread(thread_node, visit)
    return found


async def fetch_thread_context(view, root_uri: str, post_uri: str):
    """``(context, root_node)`` for a post: the thread from its root, plus the
    branch down to the post when the root fetch stops above it.

    The appview stops 10 levels below whatever post a thread is fetched from,
    whatever depth is asked for. Fetched only from the root, a deep reply and
    everything near it vanished without a marker: phi was asked to fix her
    own post in bufo.uk's thread and never saw it (2026-10-20).
    """
    root = (await view.get_thread(root_uri, depth=100)).thread
    branch = None
    if post_uri != root_uri and not thread_has(root, post_uri):
        branch = (await view.get_thread(post_uri, depth=6)).thread
    return render_thread(root, branch=branch), root
