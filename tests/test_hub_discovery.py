from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from pydantic import SecretStr

from bot.config import settings
from bot.core import discovery_pool as pool
from bot.memory import NamespaceMemory, notebook


async def test_read_only_hub_connection(monkeypatch):
    monkeypatch.setattr(settings, "recovery_mcp_url", "http://100.64.0.1:9012/phi/mcp")
    monkeypatch.setattr(settings, "recovery_mcp_token", SecretStr("test"))
    with patch.object(pool.context_pipeline, "Client") as client:
        read = client.return_value.__aenter__.return_value.call_tool
        read.return_value = SimpleNamespace(
            data={"authors": [{"handle": "example.test"}]}
        )
        assert await pool._fetch_pool() == [{"handle": "example.test"}]
        client.assert_called_once_with(
            "http://100.64.0.1:9012/hub/mcp", auth="test", timeout=10
        )
        read.assert_awaited_once_with("read_hub_asset", {"asset": "discovery_pool"})
        read.side_effect = RuntimeError("unavailable")
        assert await pool._fetch_pool() == []
        monkeypatch.setattr(
            settings, "recovery_mcp_url", "http://external.test/phi/mcp"
        )
        assert await pool._fetch_pool() == []
        assert client.call_count == 2


async def test_browse_backfills_only_unfamiliar_people(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "memory_notebook_path", str(tmp_path / "notebook.db"))
    did = "did:plc:" + "a" * 24
    await notebook.write_page("people/group", "@new.test", 0)
    await notebook.write_page(
        "people/group", f"@filed.test. at://{did}/app.bsky.feed.post/a", 1
    )
    await notebook.write_page("other", "@new.test", 0)
    rows = [
        {"handle": h, "did": did if h == "renamed.test" else h}
        for h in [
            settings.bluesky_handle,
            "filed.test",
            "renamed.test",
            "met.test",
            "new.test",
            "next.test",
        ]
    ]
    monkeypatch.setattr(pool, "_fetch_pool", AsyncMock(return_value=rows))
    memory = NamespaceMemory.__new__(NamespaceMemory)

    def namespace(handle):
        ns = Mock()

        def query(**kwargs):
            assert kwargs["filters"] == ("kind", "Eq", "interaction")
            return SimpleNamespace(rows=[{}] if handle == "met.test" else [])

        ns.query = query
        return ns

    monkeypatch.setattr(memory, "get_user_namespace", namespace)
    assert await pool.get_filtered_pool(memory, 2, browse=True) == rows[-2:]
    assert await pool.get_filtered_pool(memory, 2) == rows[1:3]


async def test_browse_cache_does_not_fetch_again_or_leak_into_ranked_runs(monkeypatch):
    monkeypatch.setattr(pool, "_block_cache", {"text": "", "fetched_at": 0})
    fetch = AsyncMock(return_value=[{"handle": "a.test", "sample_posts": []}])
    monkeypatch.setattr(pool, "get_filtered_pool", fetch)
    assert await pool.get_discovery_pool_block(None)
    assert await pool.get_discovery_pool_block(None)
    fetch.assert_awaited_once_with(None, browse=True)
    fetch.return_value = []
    assert not await pool.get_discovery_pool_block(None, "seed", AsyncMock())
    fetch.assert_awaited_with(None, browse=False)


async def test_interaction_failure_is_not_a_stranger(monkeypatch):
    memory = NamespaceMemory.__new__(NamespaceMemory)
    ns = Mock()
    ns.query.side_effect = RuntimeError("invalid filter")
    monkeypatch.setattr(memory, "get_user_namespace", lambda handle: ns)
    monkeypatch.setattr(
        pool, "_fetch_pool", AsyncMock(return_value=[{"handle": "a.test", "did": "a"}])
    )
    assert await pool.get_filtered_pool(memory) == []


def test_embedding_order_is_independent_of_render_order():
    assert (
        pool._entry_text(
            {
                "handle": "a.test",
                "did": "did:plc:a",
                "last_liked_at": "2026-12-02",
                "likes_in_window": 2,
                "sample_posts": [
                    {"uri": "a", "text": "more words", "liked_at": "2026-12-01"},
                    {"uri": "b", "text": "short", "liked_at": "2026-12-02"},
                ],
            }
        )
        == "@a.test short more words"
    )
