import random
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, Mock
from zoneinfo import ZoneInfo

import pytest

from bot.agent import PhiAgent
from bot.core import speculation
from bot.core.speculation import Item, page_items, render, sample, speculation_block

NOW = datetime(2026, 12, 30, 9, tzinfo=UTC)


class Store:
    def __init__(self, pages: dict[str, list[tuple[str, datetime]]]):
        self.pages = pages

    async def list_pages(self):
        return [
            {"name": n, "revision": len(r), "written_at": r[-1][1].isoformat()}
            for n, r in self.pages.items()
        ]

    def _page(self, name, revision):
        content, written = self.pages[name][revision - 1]
        return {
            "name": name,
            "revision": revision,
            "content": content,
            "written_at": written.isoformat(),
        }

    async def read_page(self, name, revision=None):
        if name not in self.pages:
            return {"status": "not_found", "page": None}
        return {
            "status": "ok",
            "page": self._page(name, revision or len(self.pages[name])),
        }

    async def page_at(self, name, when):
        revisions = [
            i for i, (_, t) in enumerate(self.pages.get(name, []), 1) if t <= when
        ]
        if not revisions:
            return {"status": "not_found", "page": None}
        return {"status": "ok", "page": self._page(name, revisions[-1])}


def item(key, kind="page", groups=(), days=10):
    return Item(
        key=key,
        kind=kind,
        title=key,
        link=key,
        touched=NOW - timedelta(days=days),
        groups=frozenset(groups),
    )


FRESH = item("encounter:new", "encounter", days=0)


def test_nothing_new_shows_nothing():
    pool = [item("a", groups={"actor:x"}), item("b", groups={"actor:x"})]
    stale = item("encounter:old", "encounter", days=3)
    assert sample(pool, [stale], [], now=NOW, rng=random.Random(1)) is None
    assert sample(pool, [], [], now=NOW, rng=random.Random(1)) is None


def test_pairs_share_a_shelf_and_far_pair_shares_nothing():
    pool = [
        item("p1", "person", {"actor:x"}),
        item("c1", "card", {"actor:x", "collection:c"}),
        item("c2", "card", {"collection:c"}),
        item("c3", "card", {"collection:c"}),
        item("q", "page", {"url:example.com"}),
        item("r", "page", {"url:other.org"}),
    ]
    for seed in range(20):
        picks = sample(pool, [FRESH], [], now=NOW, rng=random.Random(seed))
        assert picks is not None
        assert picks.adjacent
        keys = [i.key for a, b, _ in picks.adjacent for i in (a, b)]
        assert len(keys) == len(set(keys))
        for a, b, group in picks.adjacent:
            assert group in a.groups & b.groups
        if picks.far:
            a, b = picks.far
            assert not a.groups & b.groups
            assert {a.key, b.key}.isdisjoint(keys)


def test_trusted_and_untouched_come_up_more():
    person = item("person", "person", days=60)
    page = item("page", "page", days=0)
    assert speculation.weight(person, NOW) > 5 * speculation.weight(page, NOW)


def test_outside_takes_one_from_orbit_and_one_from_wider():
    wide = [item("feed:1", "feed", days=0)]
    picks = sample([], [FRESH], wide, now=NOW, rng=random.Random(0))
    assert picks is not None
    assert [i.key for i in picks.outside] == ["encounter:new", "feed:1"]


def test_baseline_is_logged_not_shown():
    pool = [item(f"p{i}", groups={f"g{i % 2}"}) for i in range(6)]
    picks = sample(pool, [FRESH], [], now=NOW, rng=random.Random(0))
    assert picks is not None
    assert picks.baseline is not None
    text = render(picks, NOW)
    assert "baseline" not in text.lower()


def test_header_says_where_claims_are_seen_again():
    picks = sample([], [FRESH], [], now=NOW, rng=random.Random(0))
    assert picks is not None
    text = render(picks, NOW)
    assert "speculations/<topic>" in text
    assert speculation.is_speculation_page("speculations/absence")


async def test_speculation_pages_stay_out_of_the_pool():
    store = Store(
        {
            "index": [("index", NOW)],
            "people/alice.bsky.social": [("met at did:plc:" + "a" * 24, NOW)],
            "ledger/weekly-calls": [("claim", NOW)],
            "speculations/absence": [("claim", NOW)],
            "questions/absence": [("see https://example.com/x", NOW)],
        }
    )
    items = await page_items(store)
    assert {i.key for i in items} == {
        "page:people/alice.bsky.social",
        "page:questions/absence",
    }
    alice = next(i for i in items if i.kind == "person")
    assert "actor:alice.bsky.social" in alice.groups
    assert f"actor:did:plc:{'a' * 24}" in alice.groups


async def test_look_back_picks_a_four_to_eight_week_old_revision():
    store = Store(
        {
            "ledger/weekly-calls": [
                ("too old", NOW - timedelta(days=80)),
                ("judge me", NOW - timedelta(days=40)),
                ("too new", NOW - timedelta(days=3)),
            ],
            "speculations/stale": [("ancient", NOW - timedelta(days=90))],
        }
    )
    page = await speculation.find_look_back(store, NOW, random.Random(0))
    assert page is not None
    assert page["content"] == "judge me"
    assert page["revision"] == 2


async def test_block_survives_a_failing_source_and_is_deterministic(monkeypatch):
    log = Mock()
    monkeypatch.setattr(speculation.logfire, "info", log)
    store = Store(
        {
            "people/bob.test": [("@bob.test wrote https://a.example", NOW)],
            "notes/a": [("https://a.example", NOW)],
        }
    )

    async def broken():
        raise RuntimeError("down")

    async def orbit():
        return [FRESH]

    async def block():
        return await speculation_block(
            store,
            now=NOW,
            inside={"cards": broken},
            orbit={"encounters": orbit},
            wide={"feed": broken},
        )

    first = await block()
    assert first == await block()
    assert "people/bob.test" in first
    assert "shared: url:a.example" in first
    assert "encounter:new" in first
    logged = log.call_args.kwargs
    assert logged["outside"] == ["encounter:new"]


WEDNESDAY_3AM = datetime(2026, 12, 30, 3, tzinfo=ZoneInfo("America/Chicago"))


@pytest.fixture
def cycle(monkeypatch):
    phi = PhiAgent.__new__(PhiAgent)
    phi.memory = None
    phi._run_agent = AsyncMock(return_value="done")
    phi._recent_conversations_block = AsyncMock(return_value="")
    monkeypatch.setattr(
        "bot.agent.get_workflow_state_block", AsyncMock(return_value="")
    )
    monkeypatch.setattr(
        "bot.agent.get_recent_flow_mentions_block", AsyncMock(return_value="")
    )
    block = AsyncMock(return_value="[SPECULATION — test]")
    monkeypatch.setattr("bot.agent.speculation_block", block)
    return phi, block


async def test_wednesday_3am_carries_the_block(cycle):
    phi, block = cycle
    await phi.process_cycle(slot=WEDNESDAY_3AM)
    prompt = phi._run_agent.call_args.kwargs["prompt"]
    assert "[SPECULATION — test]" in prompt
    assert "nobody has written down" in prompt
    assert "active goal" not in prompt
    assert block.call_args.kwargs["now"] == WEDNESDAY_3AM.astimezone(UTC)


@pytest.mark.parametrize(
    "slot",
    [WEDNESDAY_3AM + timedelta(days=1), WEDNESDAY_3AM + timedelta(hours=6), None],
)
async def test_other_slots_keep_the_regular_cycle(cycle, slot):
    phi, block = cycle
    await phi.process_cycle(slot=slot)
    block.assert_not_called()
    assert "active goal" in phi._run_agent.call_args.kwargs["prompt"]


async def test_nothing_new_keeps_the_regular_cycle(cycle):
    phi, block = cycle
    block.return_value = ""
    await phi.process_cycle(slot=WEDNESDAY_3AM)
    prompt = phi._run_agent.call_args.kwargs["prompt"]
    assert "active goal" in prompt
    assert "SPECULATION" not in prompt
