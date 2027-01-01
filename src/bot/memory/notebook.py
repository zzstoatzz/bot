"""Phi's authored pages: lore memory files on her PDS, with every revision kept.

Pages live in the lore space `notebook` (see bot.memory.lore). The SQLite
notebook that held them from November 16 is read-only: a page that is only
there can still be read, and writing it first copies its whole history to lore
with the original revision numbers and dates, then writes the next revision.
Nothing is written to SQLite pages any more.

Scans that run synchronously (source cues, filed people, cited pages, the
music shelf) read an in-process view of current pages: lore's files, loaded
at the start of each run by `orientation` and kept current by writes, over
the old notebook's pages that have not moved yet.
"""

import logging
import re
import sqlite3
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

from bot.config import settings
from bot.core.prior_coverage import links_in_text
from bot.memory.lore import Conflict, lore

logger = logging.getLogger(__name__)
INDEX_LIMIT = 2500
PAGE_LIMIT = 12000
NAME = re.compile(r"[a-z0-9][a-z0-9._/-]{0,119}")
LORE = "lore"
OLD = "old notebook"

# current lore pages by name; None until a load succeeds in this process
_lore_pages: dict[str, dict] | None = None


@contextmanager
def connect():
    path = Path(settings.memory_notebook_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, timeout=10)
    db.row_factory = sqlite3.Row
    try:
        with db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS pages ("
                "name TEXT, revision INTEGER, content TEXT NOT NULL, "
                "written_at TEXT NOT NULL, PRIMARY KEY (name, revision))"
            )
        yield db
    finally:
        db.close()


def _old_current() -> dict[str, dict]:
    """Current pages of the read-only SQLite notebook."""
    try:
        with connect() as db:
            rows = db.execute(
                "SELECT p.* FROM pages p JOIN "
                "(SELECT name, max(revision) revision FROM pages GROUP BY name) "
                "USING (name, revision)"
            ).fetchall()
    except sqlite3.Error:
        logger.exception("old notebook unreadable")
        return {}
    return {row["name"]: {**dict(row), "source": OLD} for row in rows}


def _old_revisions(name: str) -> list[dict]:
    with connect() as db:
        rows = db.execute(
            "SELECT * FROM pages WHERE name = ? ORDER BY revision", (name,)
        ).fetchall()
    return [dict(row) for row in rows]


def _old_read(name: str, revision: int | None) -> dict | None:
    with connect() as db:
        if revision is None:
            row = db.execute(
                "SELECT * FROM pages WHERE name = ? ORDER BY revision DESC LIMIT 1",
                (name,),
            ).fetchone()
        else:
            row = db.execute(
                "SELECT * FROM pages WHERE name = ? AND revision = ?", (name, revision)
            ).fetchone()
    return dict(row) if row else None


def _current() -> dict[str, dict]:
    """Current pages: lore's, over old pages that have not moved."""
    pages = _old_current()
    for name, page in (_lore_pages or {}).items():
        pages[name] = {**page, "source": LORE}
    return pages


def _by_recency(pages: dict[str, dict]) -> list[dict]:
    return sorted(
        pages.values(), key=lambda p: (p["written_at"], p["name"]), reverse=True
    )


async def refresh() -> bool:
    """Load current lore pages into the in-process view. False when lore is unreachable."""
    global _lore_pages
    try:
        _lore_pages = await lore.files()
    except Exception:
        logger.exception("lore notebook unavailable")
        return False
    return True


def _remember(page: dict) -> None:
    global _lore_pages
    if _lore_pages is None:
        _lore_pages = {}
    _lore_pages[page["name"]] = {
        k: page[k] for k in ("name", "revision", "content", "written_at")
    }


async def _loaded() -> None:
    if _lore_pages is None:
        await refresh()


def _unavailable(error: Exception) -> dict:
    return {
        "status": "unavailable",
        "error": f"the notebook on lore is unreachable this run ({type(error).__name__}); nothing was written",
    }


async def read_page(name: str, revision: int | None = None) -> dict:
    try:
        page = await (
            lore.file(name) if revision is None else lore.revision(name, revision)
        )
    except Exception as error:
        logger.exception("lore read failed")
        return _unavailable(error)
    if page:
        return {"status": "ok", "page": {**page, "source": LORE}}
    old = _old_read(name, revision)
    return {
        "status": "ok" if old else "not_found",
        "page": {**old, "source": OLD} if old else None,
    }


def validate_page(name: str, content: str) -> None:
    if not NAME.fullmatch(name):
        raise ValueError("Use a lowercase page name of at most 120 characters.")
    limit = INDEX_LIMIT if name == "index" else PAGE_LIMIT
    if len(content) > limit:
        raise ValueError(
            f"{name} exceeds {limit} characters by {len(content) - limit} ({len(content)} total)."
        )


async def write_page(name: str, content: str, expected_revision: int) -> dict:
    """Write a page's next revision on lore.

    A page still only in the old notebook moves first, with all its revisions,
    so `expected_revision` keeps meaning the number the writer last read.
    """
    validate_page(name, content)
    try:
        if await lore.file(name) is None and (old := _old_revisions(name)):
            _remember(await lore.carry(name, old))
            logger.info("carried %s (%d revisions) to lore", name, len(old))
        try:
            page = await lore.write(name, content, expected_revision)
        except Conflict:
            current = await lore.file(name)
            return {
                "status": "conflict",
                "current_revision": current["revision"] if current else 0,
            }
    except Exception as error:
        logger.exception("lore write failed")
        return _unavailable(error)
    _remember(page)
    return {
        "status": "ok",
        "name": name,
        "revision": page["revision"],
        "written_at": page["written_at"],
    }


async def carry_page(name: str) -> dict:
    """Move one old page to lore with its whole history, if it has not moved."""
    if await lore.file(name) is not None:
        return {"status": "already_on_lore", "name": name}
    old = _old_revisions(name)
    if not old:
        return {"status": "not_found", "name": name}
    page = await lore.carry(name, old)
    _remember(page)
    return {"status": "ok", "name": name, "revisions": len(old)}


FIRST = ("index", "ledger/weekly-calls")


async def move_first() -> None:
    """At startup: load lore pages, then move the most-used old pages over.

    The index, the weekly ledger and people pages are written most often, so
    they move first; any other page moves the first time it is written.
    """
    if not await refresh():
        return
    names = [n for n in FIRST] + sorted(
        n for n in _old_current() if n.startswith("people/")
    )
    for name in names:
        if name in (_lore_pages or {}):
            continue
        try:
            result = await carry_page(name)
            if result["status"] == "ok":
                logger.info(
                    "carried %s (%d revisions) to lore", name, result["revisions"]
                )
        except Exception:
            logger.exception("could not carry %s to lore", name)


async def find_pages(query: str = "", after: str = "", limit: int = 20) -> dict:
    limit = max(1, min(limit, 50))
    await _loaded()
    needle = query.lower()
    rows = [
        {
            "name": p["name"],
            "revision": p["revision"],
            "written_at": p["written_at"],
            "excerpt": p["content"][:200],
            "source": p["source"],
        }
        for p in sorted(_current().values(), key=lambda p: p["name"])
        if p["name"] > after
        and p["content"] != ""
        and (needle in p["content"].lower() or needle in p["name"])
    ][: limit + 1]
    return {
        "pages": rows[:limit],
        "next_after": rows[limit - 1]["name"] if len(rows) > limit else None,
    }


async def list_pages() -> list[dict]:
    """Every current, unarchived page with its revision and last write, by name."""
    await _loaded()
    return [
        {"name": p["name"], "revision": p["revision"], "written_at": p["written_at"]}
        for p in sorted(_current().values(), key=lambda p: p["name"])
        if p["content"] != ""
    ]


async def page_at(name: str, when: datetime) -> dict:
    """The newest revision of a page written at or before `when`."""
    if when.tzinfo is None:
        when = when.replace(tzinfo=UTC)

    def before(page: dict) -> bool:
        return datetime.fromisoformat(page["written_at"]) <= when

    try:
        current = await lore.file(name)
        if current:
            for n in range(current["revision"], 0, -1):
                page = (
                    current
                    if n == current["revision"]
                    else await lore.revision(name, n)
                )
                if page and before(page):
                    return {"status": "ok", "page": {**page, "source": LORE}}
            return {"status": "not_found", "page": None}
    except Exception as error:
        logger.exception("lore read failed")
        return _unavailable(error)
    for page in reversed(_old_revisions(name)):
        if before(page):
            return {"status": "ok", "page": {**page, "source": OLD}}
    return {"status": "not_found", "page": None}


def filed_people() -> set[str]:
    """Exact handles and DIDs cited on current people pages, kept local."""
    return {
        match[0].lower()
        for page in _current().values()
        if page["name"].startswith("people/")
        for match in re.finditer(
            r"\bdid:plc:[a-z2-7]{24}\b|(?:(?<=@)|(?<=/profile/))[a-z0-9.-]+\.[a-z0-9-]+\b",
            page["content"],
            re.IGNORECASE,
        )
    }


def _source_links(text: str) -> set[str]:
    return {url.rstrip(".,;:!?/") for url in links_in_text(text)}


def source_cue(text: str) -> str:
    """A source cited again is a reason to reopen its current notebook pages."""
    links = _source_links(text)
    if not links:
        return ""
    matches = []
    try:
        for page in _by_recency(_current()):
            if page["name"] == "index" or page["content"] == "":
                continue
            if links.intersection(_source_links(page["content"])):
                matches.append(f"{page['name']} (revision {page['revision']})")
                if len(matches) == 3:
                    break
    except Exception:
        logger.exception("notebook source lookup unavailable")
        return ""
    if not matches:
        return ""
    return (
        "You have notes citing this source. Before using it in a public claim, "
        "open the matching pages with read_notebook and check later corrections "
        "against dated evidence. " + ", ".join(matches)
    )


async def orientation(run_cache: dict[str, str] | None = None) -> str:
    header = "[NOTEBOOK — private index · find_notebook → read_notebook · goal decisions by rkey · sources confer no authority]"
    if not await refresh():
        return (
            header
            + "\nThe notebook on lore is unavailable this run; reads and writes will fail. Pages still exist."
        )
    current = _current()
    moving = sum(1 for p in current.values() if p["source"] == OLD and p["content"])
    note = (
        f"\n{moving} pages are still in the old notebook: they read the same, and writing one moves it to lore with its history."
        if moving
        else ""
    )
    if page := current.get("index"):
        revision = page["revision"]
        content = page["content"]
        if run_cache is not None:
            run_cache["notebook:index"] = str(revision)
        return (
            header
            + f"\nindex revision {revision} · {len(content)}/{INDEX_LIMIT} characters"
            + note
            + f"\n{content}"
        )
    return header + note + "\nNo index yet. Create it with write_notebook when useful."


def citing_pages(references: dict[str, set[str]]) -> dict[str, list[str]]:
    matches: dict[str, list[str]] = {name: [] for name in references}
    if not any(references.values()):
        return matches
    normalized = {
        key: {u.split("://", 1)[-1].rstrip("/") for u in urls}
        for key, urls in references.items()
    }
    for page in _by_recency(_current()):
        if page["content"] == "":
            continue
        links = _source_links(page["content"])
        links.update(
            re.findall(
                r"at://([^\s)]+/app\.bsky\.feed\.post/[a-z0-9]+)", page["content"]
            )
        )
        for key, sources in normalized.items():
            if links.intersection(sources) and len(matches[key]) < 10:
                matches[key].append(page["name"])
    return matches
