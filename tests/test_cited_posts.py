"""Regression tests for cited-post extraction.

When a notification references another bluesky post — via a link facet, a
quote-embed, or a record_with_media embed — the message handler surfaces it
as a structured citation so post(in_reply_to=...) can target it directly. These tests
exercise the extractor that pulls those references out of the post record.
"""

from types import SimpleNamespace

from atproto_client import models

from bot.utils.cited_posts import extract_cited_references, resolve_cited_entry


def _make_link_facet(uri):
    return SimpleNamespace(
        index=SimpleNamespace(byte_start=0, byte_end=10),
        features=[SimpleNamespace(py_type="app.bsky.richtext.facet#link", uri=uri)],
    )


def _make_mention_facet(did):
    return SimpleNamespace(
        index=SimpleNamespace(byte_start=0, byte_end=10),
        features=[SimpleNamespace(py_type="app.bsky.richtext.facet#mention", did=did)],
    )


def _make_record(text="", facets=None, embed=None):
    return SimpleNamespace(text=text, facets=facets, embed=embed)


def test_no_facets_no_embed():
    assert extract_cited_references(_make_record()) == []


def test_link_facet_to_bsky_post():
    """The trigger trace from 2026-05-13 — pdsx-style link facet to a bsky post URL."""
    facet = _make_link_facet(
        "https://bsky.app/profile/deepfates.com.deepfates.com.deepfates.com.deepfates.com.deepfates.com/post/3mlo4lmh3j22k"
    )
    refs = extract_cited_references(_make_record(facets=[facet]))
    assert len(refs) == 1
    assert (
        refs[0]["handle_or_did"]
        == "deepfates.com.deepfates.com.deepfates.com.deepfates.com.deepfates.com"
    )
    assert refs[0]["rkey"] == "3mlo4lmh3j22k"
    assert refs[0]["source"] == "facet"


def test_link_facet_with_did_in_url():
    """bsky URLs can also use DID in the profile slug."""
    facet = _make_link_facet("https://bsky.app/profile/did:plc:abc123/post/abcdef")
    refs = extract_cited_references(_make_record(facets=[facet]))
    assert len(refs) == 1
    assert refs[0]["handle_or_did"] == "did:plc:abc123"
    assert refs[0]["rkey"] == "abcdef"


def test_mention_facet_ignored():
    refs = extract_cited_references(
        _make_record(facets=[_make_mention_facet("did:plc:abc")])
    )
    assert refs == []


def test_non_bsky_link_facet_ignored():
    """Links to non-bsky URLs aren't citations of bsky posts."""
    refs = extract_cited_references(
        _make_record(facets=[_make_link_facet("https://example.com/article")])
    )
    assert refs == []


def test_embed_record_quote_post():
    """Quote post: embed.record.uri is the cited at-uri."""
    embed = SimpleNamespace(
        py_type="app.bsky.embed.record",
        record=SimpleNamespace(uri="at://did:plc:xyz/app.bsky.feed.post/zzz123"),
    )
    refs = extract_cited_references(_make_record(embed=embed))
    assert len(refs) == 1
    assert refs[0]["handle_or_did"] == "did:plc:xyz"
    assert refs[0]["rkey"] == "zzz123"
    assert refs[0]["source"] == "embed"


def test_embed_record_with_media():
    embed = models.AppBskyEmbedRecordWithMedia.Main.model_validate(
        {
            "$type": "app.bsky.embed.recordWithMedia",
            "record": {
                "$type": "app.bsky.embed.record",
                "record": {
                    "uri": "at://did:plc:xyz/app.bsky.feed.post/m1",
                    "cid": "bafyreiquoted",
                },
            },
            "media": {
                "$type": "app.bsky.embed.external",
                "external": {
                    "uri": "https://example.org",
                    "title": "test",
                    "description": "",
                },
            },
        }
    )
    refs = extract_cited_references(_make_record(embed=embed))
    assert len(refs) == 1
    assert refs[0]["handle_or_did"] == "did:plc:xyz"
    assert refs[0]["rkey"] == "m1"


def test_embed_non_post_collection_ignored():
    """Embed of a non-post record (e.g. a list) shouldn't show as a cited post."""
    embed = SimpleNamespace(
        py_type="app.bsky.embed.record",
        record=SimpleNamespace(uri="at://did:plc:xyz/app.bsky.graph.list/abc"),
    )
    refs = extract_cited_references(_make_record(embed=embed))
    assert refs == []


def test_dedup_across_facet_and_embed():
    """If the same post is both linked and quoted, surface it once."""
    facet = _make_link_facet("https://bsky.app/profile/did:plc:xyz/post/zzz123")
    embed = SimpleNamespace(
        py_type="app.bsky.embed.record",
        record=SimpleNamespace(uri="at://did:plc:xyz/app.bsky.feed.post/zzz123"),
    )
    refs = extract_cited_references(_make_record(facets=[facet], embed=embed))
    assert len(refs) == 1


def test_multiple_distinct_citations():
    facets = [
        _make_link_facet("https://bsky.app/profile/alice.bsky.social/post/aaa"),
        _make_link_facet("https://bsky.app/profile/bob.bsky.social/post/bbb"),
    ]
    refs = extract_cited_references(_make_record(facets=facets))
    assert len(refs) == 2
    assert {r["rkey"] for r in refs} == {"aaa", "bbb"}


async def test_resolved_cited_entry_keeps_image_media():
    async def get_posts(uris):
        return SimpleNamespace(posts=[post])

    image_embed = SimpleNamespace(
        py_type="app.bsky.embed.images#view",
        images=[
            SimpleNamespace(
                alt="green drawing",
                fullsize="https://cdn.bsky.app/img/feed_fullsize/plain/did/x/png",
            )
        ],
    )
    post = SimpleNamespace(
        uri="at://did:plc:xyz/app.bsky.feed.post/img1",
        cid="bafy",
        author=SimpleNamespace(handle="alice.test", did="did:plc:xyz"),
        record=_make_record(text="can you see this"),
        embed=image_embed,
        indexed_at="2026-06-02T12:00:00Z",
    )
    client = SimpleNamespace(
        get_posts=get_posts,
    )

    entry = await resolve_cited_entry(
        client,
        {"handle_or_did": "did:plc:xyz", "rkey": "img1", "source": "embed"},
        "at://did:plc:phi/app.bsky.feed.post/root",
    )

    assert entry is not None
    assert entry["embed_desc"] == "[image: green drawing]"
    assert entry["image_urls"] == [
        "https://cdn.bsky.app/img/feed_fullsize/plain/did/x/png"
    ]


def _thread_post(rkey, handle, text, reply_count=0):
    return SimpleNamespace(
        uri=f"at://did:plc:xyz/app.bsky.feed.post/{rkey}",
        cid=f"bafy{rkey}",
        author=SimpleNamespace(handle=handle, did="did:plc:xyz"),
        record=_make_record(text=text),
        embed=None,
        indexed_at=f"2026-10-20T0{len(rkey)}:00:00Z",
        reply_count=reply_count,
        quote_count=0,
    )


async def _resolve_with_thread(root, replies):
    async def get_posts(uris):
        return SimpleNamespace(posts=[root])

    async def get_thread(uri, depth=10):
        return SimpleNamespace(
            thread=SimpleNamespace(post=root, parent=None, replies=replies)
        )

    return await resolve_cited_entry(
        SimpleNamespace(get_posts=get_posts, get_thread=get_thread),
        {"handle_or_did": "did:plc:xyz", "rkey": "a", "source": "embed"},
        "at://did:plc:phi/app.bsky.feed.post/root",
    )


async def test_resolved_cited_entry_carries_its_replies():
    root = _thread_post("a", "nate.test", "what? i have been living in ignorance", 1)
    reply = _thread_post("bb", "friend.test", "and yet the bee flies anyway")

    entry = await _resolve_with_thread(root, [SimpleNamespace(post=reply, replies=[])])

    assert entry is not None
    assert entry["reply_count"] == 1
    assert (
        "  @friend.test [at://did:plc:xyz/app.bsky.feed.post/bb]: "
        "and yet the bee flies anyway"
    ) in entry["thread_context"]
    assert "more repl" not in entry["thread_context"]


async def test_cited_thread_marks_replies_below_the_depth_cut():
    """the 2026-10-20 thread's best branch ran 8 levels; a depth-6 fetch
    dropped its end silently."""
    root = _thread_post("a", "nate.test", "taylor swift air travel maxxing", 1)
    cut = _thread_post("bb", "friend.test", "so the guitarist", 2)

    entry = await _resolve_with_thread(root, [SimpleNamespace(post=cut, replies=[])])

    assert entry is not None
    assert (
        "    … 2 more replies below, read-thread from "
        "[at://did:plc:xyz/app.bsky.feed.post/bb]"
    ) in entry["thread_context"]


def test_citation_identity():
    url = "https://bsky.app/profile/example.org/post/abc"
    for bad in ["https://example.org/?next=" + url, url + "/other"]:
        assert not extract_cited_references(
            _make_record(facets=[_make_link_facet(bad)])
        )
    uri = "at://did:plc:a/app.bsky.feed.post/abc"
    record = {"embed": {"$type": "app.bsky.embed.record", "record": {"uri": uri}}}
    assert extract_cited_references(record)
    for kind in ("viewBlocked", "viewDetached", "viewNotFound"):
        view = {
            "$type": "app.bsky.embed.record#view",
            "record": {"$type": "app.bsky.embed.record#" + kind, "uri": uri},
        }
        assert not extract_cited_references(record, view)
