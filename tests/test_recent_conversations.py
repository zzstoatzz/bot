"""[RECENT CONVERSATIONS] — the stale-botnana regression.

phi reported on 2026-08-20 that the block kept re-presenting two botnana
threads from 07-22 as if still open; she had re-verified them via search_memory
five times. Two defects, both here:

1. turbopuffer lists namespaces 100 per page and the readers took only
   ``page.namespaces`` from the first page — 167 user namespaces, cut at
   "museical", so the operator, the devlog, and every n–z handle were invisible
   to recall *and* observation extraction. botnana (b) was on page 1.
2. the render cut each row at 150 chars (inside the user's half) with no date,
   so an answered month-old exchange read as an undated open question.
"""

from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

from bot.agent import PhiAgent, render_recent_conversations
from bot.memory.namespace_memory import NamespaceMemory


class _Page:
    """Mimics turbopuffer's SyncCursorPage: ``.namespaces`` is one page,
    iteration paginates through everything."""

    def __init__(self, ids: list[str], page_size: int = 100):
        self.namespaces = [SimpleNamespace(id=i) for i in ids[:page_size]]
        self._all = [SimpleNamespace(id=i) for i in ids]

    def __iter__(self):
        return iter(self._all)


def _mem_with_namespaces(ids: list[str]) -> NamespaceMemory:
    mem = NamespaceMemory.__new__(NamespaceMemory)
    mem.client = Mock()
    mem.client.namespaces = Mock(return_value=_Page(ids))
    return mem


def test_user_namespace_ids_spans_every_page():
    prefix = f"{NamespaceMemory.NAMESPACES['users']}-"
    ids = [f"{prefix}h{i:03d}" for i in range(167)]
    mem = _mem_with_namespaces(ids)
    assert len(mem._user_namespace_ids()) == 167
    assert isinstance(mem.client, Mock)
    mem.client.namespaces.assert_called_once_with(prefix=prefix)


async def test_recent_interactions_sees_handles_past_the_first_page(monkeypatch):
    prefix = f"{NamespaceMemory.NAMESPACES['users']}-"
    ids = [f"{prefix}a{i:03d}" for i in range(100)] + [f"{prefix}zzstoatzz_io"]
    mem = _mem_with_namespaces(ids)

    def namespace(ns_id):
        ns = Mock()
        if ns_id.endswith("zzstoatzz_io"):
            rows = [
                SimpleNamespace(
                    content="user: hi\nbot: hello", created_at="2026-08-20T10:00:00"
                )
            ]
        else:
            rows = [
                SimpleNamespace(
                    content="user: old\nbot: older", created_at="2026-07-22T10:00:00"
                )
            ]
        ns.query = Mock(return_value=SimpleNamespace(rows=rows))
        return ns

    monkeypatch.setattr(mem.client, "namespace", namespace)
    recent = await mem.get_recent_interactions(top_k=3)
    assert recent[0]["handle"] == "zzstoatzz.io"
    assert recent[0]["created_at"].startswith("2026-08-20")


def test_render_shows_date_and_both_halves():
    recent = [
        {
            "handle": "botnana.bsky.social",
            "created_at": "2026-07-22T22:25:13",
            "content": (
                "user: does one clean pass at that margin move your confidence on "
                "12b alone, or do you want to see it repeat a few times before "
                "you'd size a 12b-only trade?\n"
                "bot: one pass moves it a little. i'd want two more before sizing."
            ),
        }
    ]
    block = render_recent_conversations(recent)
    assert "a record, not open threads" in block
    assert "2026-07-22 @botnana.bsky.social" in block
    assert 'you replied "one pass moves it a little' in block
    assert "no reply recorded" not in block


def test_render_marks_missing_reply_instead_of_hiding_it():
    block = render_recent_conversations(
        [{"handle": "x.bsky.social", "created_at": "", "content": "user: hello?"}]
    )
    assert "undated @x.bsky.social" in block
    assert "no reply recorded" in block


def test_render_empty():
    assert "no recent interactions" in render_recent_conversations([])


def test_account_directory_never_reads_person_memory():
    prefix = f"{NamespaceMemory.NAMESPACES['users']}-"
    mem = _mem_with_namespaces([f"{prefix}h{i:03d}_bsky_social" for i in range(179)])
    handles = mem.list_user_handles()
    assert len(handles) == 179
    assert handles[-1] == "h178.bsky.social"
    assert isinstance(mem.client, Mock)
    mem.client.namespace.assert_not_called()


async def test_scheduled_prompts_include_completed_reply(monkeypatch):
    phi = PhiAgent.__new__(PhiAgent)
    phi.memory = Mock()
    phi.memory.get_recent_interactions = AsyncMock(
        return_value=[
            {
                "handle": "zzstoatzzdevlog.bsky.social",
                "created_at": "2026-09-14T19:50:21Z",
                "content": "user: explain the subscript\nbot: the trick is unicode subscript modifier letters",
                "source_uris": ["at://example/app.bsky.feed.post/answered"],
            }
        ]
    )
    phi._run_agent = AsyncMock(return_value="done")
    monkeypatch.setattr(
        "bot.agent.get_workflow_state_block", AsyncMock(return_value="")
    )
    monkeypatch.setattr(
        "bot.agent.get_recent_flow_mentions_block", AsyncMock(return_value="")
    )
    monkeypatch.setattr("bot.agent._check_services_impl", AsyncMock(return_value=""))
    for method in (phi.process_cycle, phi.process_reflection, phi.process_people):
        await method()
        assert phi._run_agent.call_args.kwargs["deps"].goal_review == (
            method != phi.process_people
        )
        prompt = phi._run_agent.call_args.kwargs["prompt"]
        assert "[RECENT CONVERSATIONS — exchanges you already had" in prompt
        assert 'you replied "the trick is unicode subscript modifier letters"' in prompt
        assert "at://example/app.bsky.feed.post/answered" in prompt
