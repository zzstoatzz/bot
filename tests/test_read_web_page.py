"""Source reading returns complete, pageable evidence and explicit failures."""

import json
from dataclasses import FrozenInstanceError
from hashlib import sha256
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest

from bot.memory.notebook import write_page
from bot.tools import search
from bot.tools._helpers import PhiDeps


def context():
    return SimpleNamespace(deps=PhiDeps(author_handle="test.bsky.social"))


def reader(monkeypatch, handler, name="read_web_page"):
    constructor = httpx.AsyncClient
    monkeypatch.setattr(search.settings, "tavily_api_key", "test-key")
    monkeypatch.setattr(
        search.httpx,
        "AsyncClient",
        lambda **kwargs: constructor(transport=httpx.MockTransport(handler), **kwargs),
    )
    tools = {}

    def register(tool):
        tools[tool.__name__] = tool
        return tool

    search.register(SimpleNamespace(tool=register))
    return tools[name]


async def test_read_all_pages_without_loss(monkeypatch):
    content = "é🦎 source material\n" * 1400

    def handler(request):
        assert request.url == "https://api.tavily.com/extract"
        body = json.loads(request.content)
        assert body == {
            "urls": ["https://example.org/story"],
            "format": "markdown",
            "extract_depth": "basic",
        }
        return httpx.Response(200, json={"results": [{"raw_content": content}]})

    tool = reader(monkeypatch, handler)
    parts = []
    ctx = context()
    offset = 0
    while offset is not None:
        page = json.loads(await tool(ctx, "https://example.org/story", offset))
        assert page["offset"] == offset
        assert page["total_chars"] == len(content)
        assert len(page["content"]) <= 12_000
        parts.append(page["content"])
        offset = page["next_offset"]
    assert "".join(parts) == content


async def test_continuation_keeps_exact_source_while_page_changes(monkeypatch):
    original = "é🦎\r\n  source\n\n" * 1600 + "last line without newline"
    bodies = iter([original, "replacement"])
    fetches = []

    def handler(request):
        fetches.append(request)
        return httpx.Response(
            200,
            json={
                "results": [
                    {"raw_content": next(bodies), "url": "https://example.org/resolved"}
                ]
            },
        )

    tool = reader(monkeypatch, handler)
    ctx = context()
    url = "https://example.org/story"
    first = json.loads(await tool(ctx, url))
    fresh = json.loads(await tool(ctx, url))
    assert fresh["content"] == "replacement"
    assert fresh["source_id"] != first["source_id"]
    chunks = [first["content"]]
    offset = first["next_offset"]
    while offset is not None:
        page = json.loads(await tool(ctx, offset=offset, source_id=first["source_id"]))
        assert page["source_id"] == first["source_id"]
        assert page["captured_at"] == first["captured_at"]
        assert page["content_sha256"] == sha256(original.encode()).hexdigest()
        chunks.append(page["content"])
        offset = page["next_offset"]
    assert "".join(chunks) == original
    assert len(fetches) == 2
    with pytest.raises(FrozenInstanceError):
        ctx.deps.web_sources[first["source_id"]].content = "rewritten"


async def test_invalid_capture_never_silently_fetches(monkeypatch):
    fetches = []

    def handler(request):
        fetches.append(request)
        return httpx.Response(200, json={"results": [{"raw_content": "original"}]})

    tool = reader(monkeypatch, handler)
    ctx = context()
    url = "https://example.org/story"
    first = json.loads(await tool(ctx, url))
    ref = first["source_id"]
    assert "does not match" in await tool(ctx, "https://other.org", source_id=ref)
    assert "Unknown source_id" in await tool(context(), url, source_id=ref)
    assert "Unknown source_id" in await tool(ctx, url, source_id="missing")
    assert "Provide" in await tool(ctx)
    assert len(fetches) == 1


@pytest.mark.parametrize(
    "status,payload",
    [
        (401, {}),
        (503, {}),
        (200, {"results": []}),
        (200, {"results": [{"raw_content": ""}]}),
        (200, {"results": [{"raw_content": None}]}),
    ],
)
async def test_failure_is_not_source_absence(monkeypatch, status, payload):
    tool = reader(monkeypatch, lambda r: httpx.Response(status, json=payload))
    result = await tool(None, "https://example.org/story")
    if status == 200:
        assert "no readable text" in result
        assert "web_search" in result
    else:
        assert f"extraction service returned HTTP {status}" in result
        assert "pub_search" in result


@pytest.mark.parametrize(
    "url,offset", [("file:///etc/passwd", 0), ("https://example.org", -1)]
)
async def test_invalid_request_does_not_fetch(monkeypatch, url, offset):
    def handler(request):
        raise AssertionError("invalid input must not fetch")

    tool = reader(monkeypatch, handler)
    assert "Provide" in await tool(None, url, offset)


async def test_bluesky_uses_native_reader_without_tavily(monkeypatch):
    def handler(request):
        raise AssertionError("Bluesky post must not reach HTML extraction")

    tool = reader(monkeypatch, handler)
    monkeypatch.setattr(search.settings, "tavily_api_key", "")
    native = AsyncMock(return_value=["native evidence"])
    monkeypatch.setattr(search, "read_post_url", native)
    url = "https://bsky.app/profile/gracekind.net/post/3lktq6zw5ec2y"
    assert await tool(None, url) == ["native evidence"]
    native.assert_awaited_once_with(
        url, "at://gracekind.net/app.bsky.feed.post/3lktq6zw5ec2y"
    )


async def test_read_posts_batches_sources_and_reports_missing(monkeypatch):
    prefix = "at://did:plc:example/app.bsky.feed.post/"
    a, b, missing = (prefix + key for key in ("a", "b", "missing"))

    def post(uri):
        return {
            "uri": uri,
            "cid": "test-cid",
            "author": {"handle": "author.bsky.social"},
            "record": {"text": "Election source", "createdAt": "2026-11-03T12:00:00Z"},
        }

    def handler(request):
        assert request.url.path == "/xrpc/app.bsky.feed.getPosts"
        assert request.url.params.get_list("uris") == [a, missing, b]
        return httpx.Response(200, json={"posts": [post(b), post(a)]})

    tool = reader(monkeypatch, handler, name="read_posts")
    result = json.loads(await tool(context(), [a, missing, b, a]))
    assert result["missing_uris"] == [missing]
    assert [post["uri"] for post in result["posts"]] == [a, b]
    assert result["posts"][0]["author"] == "author.bsky.social"
    assert result["posts"][0]["text"] == "Election source"
    assert result["posts"][0]["created_at"] == "2026-11-03T12:00:00Z"


async def test_typeahead_private_findings_only_reach_the_operator_path(monkeypatch):
    def extract(request):
        assert str(request.url) == search.STATS_URL
        assert (
            "authorization" not in request.headers and "cookie" not in request.headers
        )
        return httpx.Response(
            200,
            text='<span id="source-count">1 of 1 apps</span>\n<script>const allTraffic = [{"domain":"app.example","hits":1}];</script>',
        )

    tool = reader(monkeypatch, extract)
    direct = AsyncMock(
        return_value={
            "hits_by_label": {"app.example": 1},
            "private_findings": {"app.example": "unannounced"},
        }
    )
    monkeypatch.setattr(search, "read_sources", direct)
    ctx = context()
    assert json.loads(await tool(ctx, search.STATS_URL)) == {
        "listed": 1,
        "hits_by_label": {"app.example": 1},
    }
    assert not ctx.deps.permissioned
    direct.assert_not_awaited()
    ctx.deps.private_message_id = "operator-message"
    assert "unannounced" in await tool(ctx, search.STATS_URL)
    direct.assert_awaited_once_with(include_rows=True)
    assert "unannounced" in ctx.deps.permissioned[0].text


async def test_web_read_reopens_notes_outside_the_source_text(monkeypatch, tmp_path):
    monkeypatch.setattr(
        search.settings, "memory_notebook_path", str(tmp_path / "notes.db")
    )
    url = "https://example.org/issue/60"
    await write_page("protocol/notes", url, 0)
    tool = reader(
        monkeypatch,
        lambda req: httpx.Response(
            200, json={"results": [{"raw_content": "historical comment"}]}
        ),
    )
    result = json.loads(await tool(context(), url))
    assert result["content"] == "historical comment"
    assert "protocol/notes (revision 1)" in result["notebook_cue"]


async def test_public_research_omits_private_page_cues(monkeypatch):
    def fail(_):
        raise AssertionError("No private notebook recall during public research")

    monkeypatch.setattr(search, "source_cue", fail)
    tool = reader(
        monkeypatch,
        lambda request: httpx.Response(
            200, json={"results": [{"raw_content": "essay"}]}
        ),
    )
    ctx = context()
    ctx.deps.include_notebook_cues = False
    page = json.loads(await tool(ctx, "https://example.org/essay"))
    assert "notebook_cue" not in page
    assert ctx.deps.web_sources[page["source_id"]].content == "essay"
