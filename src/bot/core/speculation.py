"""[SPECULATION] — pairs from Phi's own curation, put in front of her by code.

Phi finds her cards by searching, so she never looks along her own shelves.
Twice a week the 3am slot shows her a few pairs she didn't ask for: things
that sit next to each other in what she has already gathered (a collection,
a person, a cited source), one pair from far apart, and something new from
the last day. Nothing here asks for output.

Trust decides what comes up: people she has pages on, her influences, posts
the operator liked and her own cards come before other material. Things she
hasn't touched lately come up more.

The loop is named and closed. Her speculation pages never enter the pool;
the only way her earlier speculation comes back is the single look-back
revision, as something to judge. A night with nothing new from outside shows
no block, which is the answer to the library job that once fed on itself.

Every pick is logged with a uniformly random pair from the same pool on the
same day. That baseline is for comparing later and never reaches Phi.
"""

from __future__ import annotations

import logging
import random
import re
from collections import defaultdict
from collections.abc import Awaitable, Callable, Iterable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any, Protocol

import logfire

logger = logging.getLogger(__name__)

LOOK_BACK_NEWEST = timedelta(days=28)
LOOK_BACK_OLDEST = timedelta(days=56)
FRESH = timedelta(hours=24)
ADJACENT_PAIRS = 2
SPECULATION_PAGES = ("ledger/weekly-calls",)
SPECULATION_PREFIX = "speculations"

TRUST = {"person": 3.0, "influence": 3.0, "liked": 2.0, "card": 2.0, "page": 1.0}

_DID = re.compile(r"\bdid:plc:[a-z2-7]{24}\b", re.IGNORECASE)
_HANDLE = re.compile(
    r"(?:(?<=@)|(?<=/profile/))[a-z0-9-]+(?:\.[a-z0-9-]+)+", re.IGNORECASE
)
_URL = re.compile(r"https?://[^\s)>\]]+")


class PageStore(Protocol):
    async def list_pages(self) -> list[dict]: ...
    async def read_page(self, name: str, revision: int | None = None) -> dict: ...
    async def page_at(self, name: str, when: datetime) -> dict: ...


@dataclass(frozen=True)
class Item:
    key: str
    kind: str
    title: str
    link: str
    touched: datetime | None = None
    groups: frozenset[str] = field(default_factory=frozenset)


@dataclass
class Picks:
    adjacent: list[tuple[Item, Item, str]]
    far: tuple[Item, Item] | None
    outside: list[Item]
    look_back: dict | None
    baseline: tuple[Item, Item] | None


def is_speculation_page(name: str) -> bool:
    return name in SPECULATION_PAGES or name.startswith(SPECULATION_PREFIX)


def references(text: str) -> frozenset[str]:
    """Actors and sources a piece of text cites, as adjacency keys."""
    keys = {f"actor:{m.lower()}" for m in _DID.findall(text)}
    keys |= {f"actor:{m.lower()}" for m in _HANDLE.findall(text)}
    for url in _URL.findall(text):
        url = url.rstrip(".,;:!?/").split("://", 1)[-1].lower()
        if not url.startswith("bsky.app/profile/"):
            keys.add(f"url:{url}")
    return frozenset(keys)


def parse_time(value: Any) -> datetime | None:
    try:
        t = datetime.fromisoformat(str(value))
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=UTC)


def weight(item: Item, now: datetime) -> float:
    """Trust first; things untouched for longer come up more, up to 3x."""
    days = (now - item.touched).days if item.touched else 60
    return TRUST.get(item.kind, 1.0) * (1 + min(max(days, 0), 60) / 30)


def _weighted(
    rng: random.Random, items: list[Item], now: datetime, k: int
) -> list[Item]:
    chosen: list[Item] = []
    pool = list(items)
    while pool and len(chosen) < k:
        pick = rng.choices(pool, [weight(i, now) for i in pool])[0]
        chosen.append(pick)
        pool = [i for i in pool if i.key != pick.key]
    return chosen


def sample(
    inside: list[Item],
    orbit: list[Item],
    wide: list[Item],
    *,
    now: datetime,
    rng: random.Random,
    look_back: dict | None = None,
) -> Picks | None:
    """Choose what the block shows, or None when nothing new came in."""
    outside = [i for i in orbit if i.touched and now - i.touched <= FRESH]
    outside = (_weighted(rng, outside, now, 1) if outside else []) + (
        [rng.choice(wide)] if wide else []
    )
    if not outside:
        return None
    by_group: dict[str, list[Item]] = defaultdict(list)
    for item in inside:
        for group in item.groups:
            by_group[group].append(item)
    used: set[str] = set()
    adjacent: list[tuple[Item, Item, str]] = []
    groups = sorted(g for g, members in by_group.items() if len(members) > 1)
    while groups and len(adjacent) < ADJACENT_PAIRS:
        group = rng.choices(
            groups, [sum(weight(i, now) for i in by_group[g]) for g in groups]
        )[0]
        groups.remove(group)
        members = [i for i in by_group[group] if i.key not in used]
        pair = _weighted(rng, members, now, 2)
        if len(pair) == 2:
            adjacent.append((pair[0], pair[1], group))
            used.update(i.key for i in pair)
    rest = [i for i in inside if i.key not in used]
    far = None
    if first := _weighted(rng, rest, now, 1):
        strangers = [
            i for i in rest if i.key != first[0].key and not i.groups & first[0].groups
        ]
        if second := _weighted(rng, strangers, now, 1):
            far = (first[0], second[0])
    baseline = None
    if len(inside) > 1:
        a, b = random.Random(f"baseline:{now.date()}").sample(inside, 2)
        baseline = (a, b)
    return Picks(adjacent, far, outside, look_back, baseline)


async def page_items(store: PageStore) -> list[Item]:
    items: list[Item] = []
    for entry in await store.list_pages():
        name = entry["name"]
        if name == "index" or is_speculation_page(name):
            continue
        page = (await store.read_page(name))["page"]
        if not page or not page["content"]:
            continue
        groups = set(references(page["content"]))
        kind = "page"
        if name.startswith("people/"):
            kind = "person"
            groups.add(f"actor:{name.removeprefix('people/').lower()}")
        items.append(
            Item(
                key=f"page:{name}",
                kind=kind,
                title=f"{name} (revision {page['revision']})",
                link=f"read_notebook {name}",
                touched=parse_time(page["written_at"]),
                groups=frozenset(groups),
            )
        )
    return items


async def find_look_back(
    store: PageStore, now: datetime, rng: random.Random
) -> dict | None:
    """One speculation revision from four to eight weeks ago, to judge."""
    candidates = []
    for entry in await store.list_pages():
        if not is_speculation_page(entry["name"]):
            continue
        page = (await store.page_at(entry["name"], now - LOOK_BACK_NEWEST))["page"]
        written = parse_time(page["written_at"]) if page else None
        if written and now - written <= LOOK_BACK_OLDEST:
            candidates.append(page)
    return rng.choice(candidates) if candidates else None


def _line(item: Item) -> str:
    when = f", {item.touched.date()}" if item.touched else ""
    return f"{item.title} [{item.link}{when}]"


def render(picks: Picks, now: datetime) -> str:
    header = (
        "[SPECULATION — pairs chosen by code from what you've gathered, weighted "
        "toward people and sources you already trust. Random picks, not a reading "
        "list, and not a sign that two things are related. You said a pass needs "
        "pairs pulled by something other than your own query, and a claim written "
        "as a sentence that could be wrong, dated with what would falsify it. Ways "
        "of looking, if useful: flip one, combine two, carry one into another "
        "field; or ask whether a link would join two large parts of what you know "
        "rather than add to one. If others repeat an idea after you've posted it, "
        "that isn't support. A claim touching a person belongs on their page too. "
        "Claims go on a notebook page beside ledger/weekly-calls, named "
        "speculations/<topic>; that is where you'll be shown them again in four "
        "to eight weeks, and episodic notes are not. A write that comes back not "
        "written didn't happen.]"
    )
    lines = [header]
    if picks.adjacent:
        lines.append("next to each other on your shelves:")
        for a, b, group in picks.adjacent:
            lines.append(f"- {_line(a)}\n  + {_line(b)}  (shared: {group})")
    if picks.far:
        a, b = picks.far
        lines.append(f"far apart:\n- {_line(a)}\n  + {_line(b)}")
    lines.append("new since yesterday:")
    lines.extend(f"- {_line(i)}" for i in picks.outside)
    if picks.look_back:
        page = picks.look_back
        lines.append(
            f"to judge: {page['name']} revision {page['revision']}, written "
            f"{str(page['written_at'])[:10]}. read_notebook it at that revision; "
            "what happened since?"
        )
    return "\n".join(lines)


def _log(picks: Picks, pool: int) -> None:
    def keys(items: Iterable[Item]) -> list[str]:
        return [i.key for i in items]

    logfire.info(
        "phi.speculation",
        pool=pool,
        adjacent=[keys(p[:2]) + [p[2]] for p in picks.adjacent],
        far=keys(picks.far or ()),
        outside=keys(picks.outside),
        look_back=(
            f"{picks.look_back['name']}@{picks.look_back['revision']}"
            if picks.look_back
            else None
        ),
        baseline=keys(picks.baseline or ()),
    )


Source = Callable[[], Awaitable[list[Item]]]


async def _collect(source: Source, label: str) -> list[Item]:
    try:
        return await source()
    except Exception:
        logger.exception("speculation source %s unavailable", label)
        return []


async def speculation_block(
    store: PageStore,
    *,
    now: datetime,
    inside: dict[str, Source],
    orbit: dict[str, Source],
    wide: dict[str, Source],
) -> str:
    """Render the block for one slot, or "" when there is nothing new."""
    rng = random.Random(f"speculation:{now.date()}")
    pool = await _collect(lambda: page_items(store), "notebook")
    for label, source in inside.items():
        pool += await _collect(source, label)
    fresh = [i for label, s in orbit.items() for i in await _collect(s, label)]
    far = [i for label, s in wide.items() for i in await _collect(s, label)]
    try:
        look_back = await find_look_back(store, now, rng)
    except Exception:
        logger.exception("speculation look-back unavailable")
        look_back = None
    picks = sample(pool, fresh, far, now=now, rng=rng, look_back=look_back)
    if picks is None:
        return ""
    _log(picks, len(pool))
    return render(picks, now)
