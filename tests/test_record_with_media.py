"""Quote-with-image embeds keep both the image and the quoted post.

describe_embed and extract_image_urls checked for `record_with_media` in
py_type, but the SDK view's $type is `app.bsky.embed.recordWithMedia#view`.
A quote + image post rendered with no embed line (image alt and quoted text
both gone), and notification hydration carried no image URLs.
"""

from atproto_client import models

from bot.utils.thread import describe_embed, extract_image_urls, post_line

EMBED = {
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
