"""Quote-with-image embeds keep both the image and the quoted post.

describe_embed and extract_image_urls checked for `record_with_media` in
py_type, but the SDK view's $type is `app.bsky.embed.recordWithMedia#view`.
A quote + image post rendered with no embed line (image alt and quoted text
both gone), and notification hydration carried no image URLs.
"""

from atproto_client import models

from bot.core.inbound import _embed_parts
from bot.utils.thread import describe_embed, extract_image_urls, post_line

EMBED: dict = {
    "$type": "app.bsky.embed.recordWithMedia#view",
    "media": {
        "$type": "app.bsky.embed.images#view",
        "images": [
            {
                "thumb": "https://cdn.test/thumb.jpg",
                "fullsize": "https://cdn.test/full.jpg",
                "alt": "a chicken in a suit",
            }
        ],
    },
    "record": {
        "$type": "app.bsky.embed.record#view",
        "record": {
            "$type": "app.bsky.embed.record#viewRecord",
            "uri": "at://did:plc:quoted/app.bsky.feed.post/q",
            "cid": "bafyreiquoted",
            "author": {"did": "did:plc:quoted", "handle": "quoted.test"},
            "value": {
                "$type": "app.bsky.feed.post",
                "text": "the quoted post",
                "createdAt": "2026-12-15T00:00:00Z",
            },
            "indexedAt": "2026-12-15T00:00:00Z",
        },
    },
}


def _embed():
    return models.AppBskyEmbedRecordWithMedia.View.model_validate(EMBED)


def test_record_with_media_describes_image_and_quote():
    embed = _embed()
    assert embed.py_type == "app.bsky.embed.recordWithMedia#view"
    described = describe_embed(embed)
    assert described is not None
    assert "[image: a chicken in a suit]" in described
    assert "[quoting @quoted.test: the quoted post]" in described


def test_record_with_media_exposes_image_urls():
    assert extract_image_urls(_embed()) == ["https://cdn.test/full.jpg"]


def test_thread_line_keeps_the_image_under_the_post():
    post = models.AppBskyFeedDefs.PostView.model_validate(
        {
            "$type": "app.bsky.feed.defs#postView",
            "uri": "at://did:plc:a/app.bsky.feed.post/1",
            "cid": "bafyreipost",
            "author": {"did": "did:plc:a", "handle": "a.test"},
            "record": {
                "$type": "app.bsky.feed.post",
                "text": "look",
                "createdAt": "2026-12-15T00:00:00Z",
            },
            "embed": EMBED,
            "indexedAt": "2026-12-15T00:00:00Z",
        }
    )
    line = post_line(post)
    assert "a chicken in a suit" in line
    assert "quoting @quoted.test: the quoted post" in line


def test_raw_and_sdk_views_preserve_gallery_and_nested_link_once():
    uri = "https://example.org/full"
    item = {
        "$type": "app.bsky.embed.gallery#viewImage",
        "alt": "a bird",
        "aspectRatio": {"width": 1, "height": 1},
        "fullsize": "https://cdn.test/f",
        "thumbnail": "https://cdn.test/t",
    }
    media = {"$type": "app.bsky.embed.gallery#view", "items": [item]}
    rec = EMBED["record"]["record"]
    value = {
        **rec["value"],
        "text": "🐦 link...",
        "facets": [
            {
                "index": {"byteStart": 5, "byteEnd": 12},
                "features": [{"$type": "app.bsky.richtext.facet#link", "uri": uri}],
            }
        ],
    }
    raw = {
        **EMBED,
        "media": media,
        "record": {**EMBED["record"], "record": {**rec, "value": value}},
    }
    sdk = models.AppBskyEmbedRecordWithMedia.View.model_validate(raw)
    assert describe_embed(raw) == describe_embed(sdk)
    line = post_line({"embed": raw, "record": {"text": ""}})
    assert "a bird" in line and rec["uri"] in line
    assert line.count(uri) == 1 and "link..." not in line
    assert extract_image_urls(sdk) == [item["fullsize"]]
    refs, attachments = _embed_parts(sdk)
    assert refs[0].uri == rec["uri"]
    assert attachments[0].alt == "a bird"


def test_raw_blobs_are_not_remote_image_attachments():
    raw = {**EMBED["media"], "$type": "app.bsky.embed.images"}
    assert "chicken" in (describe_embed(raw) or "")
    assert extract_image_urls(raw) == []
