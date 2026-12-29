import asyncio
import random
from datetime import UTC, datetime
from types import SimpleNamespace

import httpx
import pytest

from bot.config import settings
from bot.memory import notebook
from bot.tools import notebook as notebook_tools
from bot.tools._helpers import PhiDeps


@pytest.fixture(autouse=True)
def notebook_path(tmp_path, monkeypatch):
    monkeypatch.setattr(
        settings, "memory_notebook_path", str(tmp_path / "memory.sqlite3")
    )


async def test_revisions_keep_original_evidence():
    original = "Asked about the river. at://alice/app.bsky.feed.post/first"
    await notebook.write_page("people/alice", original, 0)
    await notebook.write_page(
        "people/alice", "Answered: at://phi/app.bsky.feed.post/reply", 1
    )
    assert (await notebook.read_page("people/alice", 1))["page"]["content"] == original
    assert (await notebook.read_page("people/alice"))["page"]["revision"] == 2
    assert (await notebook.read_page("people/alice", 9))["status"] == "not_found"


async def test_concurrent_edits_do_not_overwrite_each_other():
    await notebook.write_page("index", "first", 0)
    results = await asyncio.gather(
        *(notebook.write_page("index", text, 1) for text in ["a", "b"])
    )
    assert sorted(r["status"] for r in results) == ["conflict", "ok"]
    assert (await notebook.read_page("index"))["page"]["revision"] == 2
    assert (await notebook.read_page("index", 1))["page"]["content"] == "first"


async def test_generated_stale_edits_preserve_every_accepted_revision():
    rng = random.Random(20261116)
    history: dict[str, list[str]] = {}
    for step in range(250):
        name = rng.choice(["index", "people/a", "questions/b"])
        revisions = history.setdefault(name, [])
        expected_revision = rng.randrange(len(revisions) + 2)
        content = f"record {step}"
        result = await notebook.write_page(name, content, expected_revision)
        if expected_revision == len(revisions):
            assert result["status"] == "ok"
            revisions.append(content)
        else:
            assert result["status"] == "conflict"
        current = (await notebook.read_page(name))["page"]
        assert (current["content"] if current else None) == (
            revisions[-1] if revisions else None
        )
        for revision, text in enumerate(revisions, 1):
            assert (await notebook.read_page(name, revision))["page"]["content"] == text


async def test_index_limit_rejects_without_clipping_or_replacing():
    await notebook.write_page("index", "read people/alice", 0)
    with pytest.raises(ValueError, match="exceeds"):
        await notebook.write_page("index", "x" * (notebook.INDEX_LIMIT + 1), 1)
    assert (await notebook.read_page("index"))["page"]["content"] == "read people/alice"


async def test_search_paginates_current_pages_and_treats_query_literally():
    for name in ["a", "b", "c"]:
        await notebook.write_page(name, "needle", 0)
    await notebook.write_page("a", "replaced", 1)
    first = await notebook.find_pages("needle", limit=1)
    assert [p["name"] for p in first["pages"]] == ["b"]
    assert first["next_after"] == "b"
    second = await notebook.find_pages("needle", first["next_after"], limit=1)
    assert [p["name"] for p in second["pages"]] == ["c"]
    assert second["next_after"] is None
    assert (await notebook.find_pages("%_"))["pages"] == []


async def test_archiving_preserves_history():
    await notebook.write_page("old", "a settled question", 0)
    await notebook.write_page("old", "", 1)
    assert (await notebook.find_pages())["pages"] == []
    assert (await notebook.read_page("old", 1))["page"][
        "content"
    ] == "a settled question"


async def test_orientation_distinguishes_absence_and_failure(lore_host):
    assert "No index yet" in await notebook.orientation()
    await notebook.write_page("index", "Check the river source", 0)
    assert "Check the river source" in await notebook.orientation()

    lore_host.down = True
    block = await notebook.orientation()
    assert "unavailable" in block
    assert "No index yet" not in block


@pytest.fixture
def tools():
    registered = {}

    def tool(fn):
        registered[fn.__name__] = fn
        return fn

    notebook_tools.register(SimpleNamespace(tool=tool))
    return registered


async def test_tool_requires_current_read_and_refuses_stale_edits(tools):
    ctx = SimpleNamespace(deps=PhiDeps(author_handle="alice"))
    write = tools["write_notebook"]
    assert '"status": "ok"' in await write(ctx, "index", "new", 0)
    other = SimpleNamespace(deps=PhiDeps(author_handle="alice"))
    assert '"status": "conflict"' in await write(other, "index", "overwrite", 0)
    assert "Read this page" in await write(other, "index", "overwrite", 1)
    await notebook.write_page("index", "another run", 1)
    assert '"status": "conflict"' in await write(ctx, "index", "stale", 1)
    assert (await notebook.read_page("index"))["page"]["content"] == "another run"


async def test_private_runs_can_read_but_cannot_write_shared_pages(tools):
    await notebook.write_page("index", "public-source notes", 0)
    ctx = SimpleNamespace(
        deps=PhiDeps(
            author_handle="operator", private_message_context="private decision"
        )
    )
    assert "public-source notes" in await tools["read_notebook"](ctx, "index")
    assert "Not written" in await tools["write_notebook"](
        ctx, "index", "private decision", 1
    )
    assert (await notebook.read_page("index"))["page"][
        "content"
    ] == "public-source notes"


async def test_historical_read_does_not_authorize_write(tools):
    await notebook.write_page("index", "first", 0)
    ctx = SimpleNamespace(deps=PhiDeps(author_handle="alice"))
    await tools["read_notebook"](ctx, "index", revision=1)
    assert "Read this page" in await tools["write_notebook"](ctx, "index", "second", 1)


async def test_returning_source_cues_current_pages_without_copying_old_claims():
    url = "https://tangled.org/tangled.org/core/issues/60"
    await notebook.write_page("index", url, 0)
    await notebook.write_page("protocol/other", url + "0", 0)
    await notebook.write_page("protocol/archived", url, 0)
    await notebook.write_page("protocol/archived", "", 1)
    await notebook.write_page("protocol/spaces", "old claim " + url, 0)
    await notebook.write_page("protocol/spaces", f"({url}, 200) corrected claim", 1)
    cue = notebook.source_cue("revisit " + url)
    assert "protocol/spaces (revision 2)" in cue
    assert "claim " not in cue and "corrected claim" not in cue
    assert "protocol/other" not in cue and "archived" not in cue
    await notebook.write_page("protocol/spaces", "new source", 2)
    assert notebook.source_cue(url) == ""


async def test_goal_decision_survives_a_new_index_and_a_correction():
    key = "example-goal"
    page = "decisions/reach"
    await notebook.write_page(page, f"{key} Dec 1: wait for the weekly count", 0)
    await notebook.write_page(
        page, f"{key} Dec 3: declined until month end, see revision 1", 1
    )
    await notebook.write_page("index", "An unrelated question", 0)
    assert key not in await notebook.orientation()
    matches = (await notebook.find_pages(key))["pages"]
    assert [(p["name"], p["revision"]) for p in matches] == [(page, 2)]
    assert "declined" in matches[0]["excerpt"]
    assert "weekly" in (await notebook.read_page(page, 1))["page"]["content"]


async def test_injected_index_is_a_revision_scoped_read(tools):
    ctx = SimpleNamespace(deps=PhiDeps(author_handle="alice"))
    await notebook.write_page("index", "🌊", 0)
    assert "1/2500" in await notebook.orientation(ctx.deps.run_cache)
    write = tools["write_notebook"]
    assert "exceeds 2500 characters by 2" in await write(ctx, "index", "x" * 2502, 1)
    assert '"status": "ok"' in await write(ctx, "index", "new", 1)
    other = SimpleNamespace(deps=PhiDeps(author_handle="alice"))
    await notebook.orientation(other.deps.run_cache)
    await notebook.write_page("index", "concurrent", 2)
    assert '"status": "conflict"' in await write(other, "index", "stale", 2)
    assert "Read this page" in await write(other, "other", "wrong page", 2)


def _old_page(name: str, revisions: list[str]) -> None:
    """Seed the read-only SQLite notebook the way phi wrote it before lore."""
    with notebook.connect() as db:
        for n, text in enumerate(revisions, 1):
            db.execute(
                "INSERT INTO pages VALUES (?, ?, ?, ?)",
                (name, n, text, f"2026-12-0{n}T12:00:00+00:00"),
            )
        db.commit()


async def test_pages_live_on_lore_with_every_revision(lore_host):
    await notebook.write_page("people/alice.bsky.social", "met at the river", 0)
    await notebook.write_page("people/alice.bsky.social", "met twice", 1)
    keys = {(c, k) for (_, c, k) in lore_host.records}
    assert ("tech.waow.lore.file", "people:alice.bsky.social") in keys
    assert ("tech.waow.lore.revision", "people:alice.bsky.social~1") in keys
    assert ("tech.waow.lore.revision", "people:alice.bsky.social~2") in keys
    (space,) = lore_host.spaces
    assert space.endswith("/tech.waow.lore.memory/notebook")
    assert lore_host.members[space] == [
        {"did": settings.owner_did, "read": True, "write": False}
    ]
    page = (await notebook.read_page("people/alice.bsky.social"))["page"]
    assert page["source"] == "lore" and page["revision"] == 2


async def test_old_pages_read_until_written_then_move_with_history(lore_host):
    _old_page("ledger/weekly-calls", ["call one", "call two", "call three"])
    old = await notebook.read_page("ledger/weekly-calls")
    assert old["page"]["source"] == "old notebook" and old["page"]["revision"] == 3
    assert "1 pages are still in the old notebook" in await notebook.orientation()
    assert (await notebook.write_page("ledger/weekly-calls", "call four", 3))[
        "revision"
    ] == 4
    for n, text in enumerate(["call one", "call two", "call three", "call four"], 1):
        page = (await notebook.read_page("ledger/weekly-calls", n))["page"]
        assert page["content"] == text and page["source"] == "lore"
    first = lore_host.records[
        (
            next(iter(lore_host.spaces)),
            "tech.waow.lore.revision",
            "ledger:weekly-calls~1",
        )
    ]
    assert first["createdAt"] == "2026-12-01T12:00:00Z"
    with notebook.connect() as db:
        assert db.execute("SELECT max(revision) FROM pages").fetchone()[0] == 3
    assert "still in the old notebook" not in await notebook.orientation()


async def test_stale_write_to_an_old_page_moves_it_but_conflicts():
    _old_page("questions/river", ["a", "b"])
    result = await notebook.write_page("questions/river", "c", 1)
    assert result == {"status": "conflict", "current_revision": 2}
    assert (await notebook.read_page("questions/river"))["page"]["source"] == "lore"


async def test_interrupted_carry_resumes(lore_host, monkeypatch):
    _old_page("people/bob", ["one", "two", "three"])
    monkeypatch.setattr("bot.memory.lore.BATCH", 1)
    real = lore_host.handle
    seen = {"applies": 0}

    def flaky(request):
        if request.url.path.endswith("applyWrites"):
            seen["applies"] += 1
            if seen["applies"] == 2:
                raise httpx.ConnectError("dropped")
        return real(request)

    lore_host.handle = flaky
    store = notebook.lore
    store._transport = httpx.MockTransport(flaky)
    with pytest.raises(httpx.ConnectError):
        await notebook.carry_page("people/bob")
    assert (await notebook.read_page("people/bob"))["page"]["source"] == "old notebook"
    assert (await notebook.carry_page("people/bob"))["status"] == "ok"
    assert (await notebook.read_page("people/bob", 1))["page"]["content"] == "one"
    assert (await notebook.read_page("people/bob"))["page"]["revision"] == 3


async def test_move_first_carries_index_ledger_and_people():
    _old_page("index", ["idx"])
    _old_page("ledger/weekly-calls", ["w"])
    _old_page("people/carol", ["c"])
    _old_page("music/idea", ["m"])
    await notebook.move_first()
    sources = {p["name"]: p["source"] for p in (await notebook.find_pages())["pages"]}
    assert sources == {
        "index": "lore",
        "ledger/weekly-calls": "lore",
        "people/carol": "lore",
        "music/idea": "old notebook",
    }


async def test_lore_outage_writes_nothing_and_says_so(lore_host):
    await notebook.write_page("index", "first", 0)
    lore_host.down = True
    result = await notebook.write_page("index", "second", 1)
    assert result["status"] == "unavailable"
    assert (await notebook.read_page("index"))["status"] == "unavailable"
    lore_host.down = False
    assert (await notebook.read_page("index"))["page"]["content"] == "first"


async def test_list_pages_and_page_at():
    _old_page("people/dana", ["old view"])
    await notebook.write_page("questions/sea", "first", 0)
    await notebook.write_page("questions/sea", "second", 1)
    await notebook.write_page("archived", "x", 0)
    await notebook.write_page("archived", "", 1)
    names = [p["name"] for p in await notebook.list_pages()]
    assert names == ["people/dana", "questions/sea"]
    assert (await notebook.page_at("people/dana", datetime(2026, 12, 5, tzinfo=UTC)))[
        "page"
    ]["content"] == "old view"
    assert (await notebook.page_at("people/dana", datetime(2026, 11, 1, tzinfo=UTC)))[
        "status"
    ] == "not_found"
    now = datetime.now(UTC)
    assert (await notebook.page_at("questions/sea", now))["page"]["content"] == "second"
    assert (await notebook.page_at("questions/sea", datetime(2026, 1, 1, tzinfo=UTC)))[
        "status"
    ] == "not_found"
