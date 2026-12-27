"""[TYPEAHEAD SEARCH] — how the operator's typeahead has been answering searches.

A record of observations for Phi to read. It holds no opinion on whether an
episode deserves words: the first version (2026-12-26) sent canned DMs from
thresholds and was removed the same night, for the reason the July workflow
alerts were. See docs/patterns.md, "prescription accumulates where nothing
inspects it".

Typeahead counts every search answer and publishes the counts with its own
label (ok, failing, down). The label only opens and closes an episode here.
"""

import logging
import re
import time
from datetime import datetime, timedelta
from html import unescape
from typing import Literal, NamedTuple
from zoneinfo import ZoneInfo

import httpx
from pydantic import BaseModel, Field, ValidationError

from bot.config import settings
from bot.core import operator_reports
from bot.utils.time import humanize_duration

logger = logging.getLogger("bot.typeahead-health")

HEALTH_URL = "https://typeahead.waow.tech/health/search"
SEARCH_URL = "https://typeahead.waow.tech/xrpc/tech.waow.typeahead.searchActors"
CHANGES_URL = "https://tangled.org/zzstoatzz.io/typeahead/feed.atom"
RECENT_SECONDS = 24 * 3600
"""An episode that ended stays in view for a day, as in [ALERT WATCH]."""
KEEP_SECONDS = 90 * 24 * 3600
TREND_SECONDS = 3 * 3600
TREND_STEP = 600
KEY_PREFIX = "note:typeahead-"

State = Literal["ok", "failing", "down", "no answer"]


class Counts(BaseModel):
    answered: int = Field(ge=0)
    failed: int = Field(ge=0)


class SearchHealth(BaseModel):
    state: Literal["ok", "failing", "down"]
    last_10_minutes: Counts
    last_hour: Counts


async def read_health() -> SearchHealth | None:
    """None without a usable answer. A 503 that carries the counts is an answer."""
    try:
        async with httpx.AsyncClient(timeout=15) as http:
            response = await http.get(HEALTH_URL)
        return SearchHealth.model_validate_json(response.content)
    except (httpx.HTTPError, ValidationError):
        return None


async def read_server() -> str:
    """The machine and engine build that answer searches now; empty if unknown."""
    try:
        async with httpx.AsyncClient(timeout=15) as http:
            response = await http.get(
                SEARCH_URL,
                params={"q": "phi", "limit": 1},
                headers={"X-Client": "phi.zzstoatzz.io"},
            )
    except httpx.HTTPError:
        return ""
    machine = response.headers.get("x-typeahead-machine-id", "")
    build = response.headers.get("x-typeahead-binary-sha256", "")[:8]
    return f"machine {machine}, engine {build}" if machine and build else ""


async def read_changes() -> list[tuple[float, str]] | None:
    """Commits and release tags on typeahead's repository; None if unreadable."""
    try:
        async with httpx.AsyncClient(timeout=15) as http:
            response = await http.get(CHANGES_URL)
            response.raise_for_status()
        return [
            (datetime.fromisoformat(updated).timestamp(), unescape(title))
            for title, updated in re.findall(
                r"<entry>.*?<title[^>]*><!\[CDATA\[(.*?)\]\]></title>"
                r".*?<updated>(.*?)</updated>",
                response.text,
                re.DOTALL,
            )
        ]
    except (httpx.HTTPError, ValueError) as exc:
        logger.warning("Typeahead change feed unreadable (%s)", type(exc).__name__)
        return None


def _db():
    return operator_reports.connect()


def create_tables(db) -> None:
    db.execute(
        "CREATE TABLE IF NOT EXISTS typeahead_samples (at REAL PRIMARY KEY, "
        "state TEXT, answered INTEGER, failed INTEGER, hour_answered INTEGER, "
        "hour_failed INTEGER)"
    )
    db.execute(
        "CREATE TABLE IF NOT EXISTS typeahead_servers (at REAL PRIMARY KEY, server TEXT)"
    )
    db.execute(
        "CREATE TABLE IF NOT EXISTS typeahead_episodes (opened INTEGER PRIMARY KEY, "
        "ended REAL, worst TEXT, peak_answered INTEGER, peak_failed INTEGER, "
        "seen_state TEXT, look_at REAL, seen_failed INTEGER, "
        "peak_share REAL, seen_share REAL)"
    )


def record_server(server: str, now: float) -> None:
    """Keep each change of the answering machine or build, not each reading."""
    if not server:
        return
    with _db() as db:
        create_tables(db)
        last = db.execute(
            "SELECT server FROM typeahead_servers ORDER BY at DESC LIMIT 1"
        ).fetchone()
        if not last or last["server"] != server:
            db.execute("INSERT INTO typeahead_servers VALUES (?,?)", (now, server))


def record(state: State, health: SearchHealth | None, now: float) -> None:
    recent = health.last_10_minutes if health else Counts(answered=0, failed=0)
    hour = health.last_hour if health else recent
    with _db() as db:
        create_tables(db)
        db.execute(
            "INSERT OR REPLACE INTO typeahead_samples VALUES (?,?,?,?,?,?)",
            (
                now,
                state,
                recent.answered,
                recent.failed,
                hour.answered,
                hour.failed,
            ),
        )
        db.execute("DELETE FROM typeahead_samples WHERE at < ?", (now - KEEP_SECONDS,))
        episode = db.execute(
            "SELECT * FROM typeahead_episodes WHERE ended IS NULL"
        ).fetchone()
        if state == "ok":
            if episode:
                db.execute(
                    "UPDATE typeahead_episodes SET ended=? WHERE opened=?",
                    (now, episode["opened"]),
                )
            return
        if not episode:
            db.execute(
                "INSERT INTO typeahead_episodes VALUES (?,NULL,?,?,?,'ok',NULL,0,?,0)",
                (int(now), state, recent.answered, recent.failed, _share(recent)),
            )
            return
        order = ("failing", "down", "no answer")
        worst = max(state, episode["worst"], key=order.index)
        peak = max(
            (recent.failed, recent.answered),
            (episode["peak_failed"], episode["peak_answered"]),
        )
        db.execute(
            "UPDATE typeahead_episodes SET worst=?, peak_failed=?, peak_answered=?, "
            "peak_share=MAX(peak_share, ?) WHERE opened=?",
            (worst, *peak, _share(recent), episode["opened"]),
        )


def _share(counts: Counts) -> float:
    """The failed share, or 0 when too few searches ran to call it one."""
    return counts.failed / counts.answered if counts.answered >= 20 else 0.0


class News(NamedTuple):
    """Why Phi has reason to look, and what a finished run will have seen."""

    text: str
    episode: int
    state: str
    failed: int
    share: float


def unseen(now: float) -> News | None:
    """The label or the failures changed a lot, or the time she chose came.

    Doubling is about her attention, not about whether it matters: in the replay
    of December 26 she looked at 0 of 1078 and at 6 of 872, and the 102 failures
    between those looks were old by the time she read about them. The count alone
    misses an outage that empties the service: on December 13 a busy 166 of 1177
    came before a quiet 153 of 153, so half as many searches working counts too.
    """
    with _db() as db:
        create_tables(db)
        episode = db.execute(
            "SELECT * FROM typeahead_episodes ORDER BY opened DESC LIMIT 1"
        ).fetchone()
        sample = db.execute(
            "SELECT state FROM typeahead_samples ORDER BY at DESC LIMIT 1"
        ).fetchone()
    if not episode or not sample:
        return None
    seen, state = episode["seen_state"], sample["state"]
    if seen != state:
        text = f"typeahead's searches went from {seen} to {state}"
    elif state != "ok" and episode["peak_failed"] >= 2 * max(episode["seen_failed"], 1):
        text = "typeahead's failures at least doubled since you last looked"
    elif state != "ok" and (
        episode["peak_share"] > episode["seen_share"]
        and 1 - episode["peak_share"] <= (1 - episode["seen_share"]) / 2
    ):
        text = "the share of typeahead's searches that work at least halved since you last looked"
    elif episode["look_at"] is not None and now >= episode["look_at"]:
        text = "you asked to look at typeahead's searches again"
    else:
        return None
    return News(
        text,
        episode["opened"],
        state,
        episode["peak_failed"],
        episode["peak_share"],
    )


def mark_seen(news: News, started: float) -> None:
    """Record what a finished run saw, keeping a time it set for itself."""
    with _db() as db:
        db.execute(
            "UPDATE typeahead_episodes SET seen_state=?, seen_failed=?, seen_share=?, "
            "look_at=CASE WHEN look_at > ? THEN look_at END WHERE opened=?",
            (news.state, news.failed, news.share, started, news.episode),
        )


def set_look(at: float) -> bool:
    with _db() as db:
        create_tables(db)
        return bool(
            db.execute(
                "UPDATE typeahead_episodes SET look_at=? "
                "WHERE opened=(SELECT MAX(opened) FROM typeahead_episodes)",
                (at,),
            ).rowcount
        )


TITLE = "[TYPEAHEAD SEARCH"
HEADER = (
    f"{TITLE} — the operator's search service, observed once a minute. "
    "Counts are typeahead's own and cover every search, without rate-limited ones. "
    "'failing' and 'down' are its labels for a share of failed searches over the last "
    "10 minutes or the last hour, so a label can stay on after failures stop, or "
    "follow from a drop in traffic. The counts say whether it is still happening. "
    "A change listed near an episode is not its cause. "
    "The operator doesn't read the other alert channels, so what you leave out he won't "
    "know. On 2026-12-26 searches failed on and off for three hours and he wished he "
    "had heard; the same night he called a DM about failures already over spammy. Most "
    "episodes are a few failures that end by themselves. Which kind this is, and "
    "whether he should hear about it now, later or not at all, is your call. "
    f"Times are his, {settings.operator_timezone}.]"
)


def _clock(ts: float, now: float) -> str:
    """Operator-local, since he is who would read a time repeated from here."""
    tz = ZoneInfo(settings.operator_timezone)
    then = datetime.fromtimestamp(ts, tz)
    same_day = then.date() == datetime.fromtimestamp(now, tz).date()
    return then.strftime("%H:%M" if same_day else "%b %-d %H:%M")


def _span(seconds: float) -> str:
    return humanize_duration(timedelta(seconds=max(60 * round(seconds / 60), 60)))


def render(now: float, changes: list[tuple[float, str]] | None) -> str:
    """The block, or empty when no episode is open or ended within a day."""
    with _db() as db:
        create_tables(db)
        episodes = db.execute(
            "SELECT * FROM typeahead_episodes ORDER BY opened DESC LIMIT 9"
        ).fetchall()
        if not episodes:
            return ""
        current = episodes[0]
        if current["ended"] and now - current["ended"] > RECENT_SECONDS:
            return ""
        end = current["ended"] or now
        trend = db.execute(
            "SELECT * FROM typeahead_samples WHERE at BETWEEN ? AND ? ORDER BY at DESC",
            (current["opened"] - TREND_SECONDS / 3, end),
        ).fetchall()
        latest = db.execute(
            "SELECT * FROM typeahead_samples ORDER BY at DESC LIMIT 1"
        ).fetchone()
        servers = db.execute(
            "SELECT * FROM typeahead_servers ORDER BY at DESC LIMIT 4"
        ).fetchall()
        first = db.execute("SELECT MIN(at) FROM typeahead_servers").fetchone()[0]
        told = db.execute(
            "SELECT incident, state, attempted FROM reports WHERE incident LIKE ? "
            "AND attempted >= ? ORDER BY attempted",
            (KEY_PREFIX + "%", now - 14 * 24 * 3600),
        ).fetchall()
    lines = [HEADER]
    if current["ended"]:
        lines.append(
            f"episode: {_clock(current['opened'], now)} to {_clock(end, now)}, "
            f"over for {_span(now - end)}; label reached '{current['worst']}'"
        )
    else:
        lines.append(
            f"episode: open since {_clock(current['opened'], now)} "
            f"({_span(now - current['opened'])}); label now '{latest['state']}', "
            f"worst '{current['worst']}'. You are woken when the label changes, "
            "failures double or the share that works halves"
            + (
                f" and at {_clock(current['look_at'], now)}, as you asked"
                if (current["look_at"] or 0) > now
                else ", and not before unless you set look_again"
            )
        )
    if latest["state"] == "no answer":
        lines.append(
            f"latest reading ({_clock(latest['at'], now)}): the health page gives no "
            "usable answer, so failures are unknown"
        )
    else:
        lines.append(
            f"latest reading ({_clock(latest['at'], now)}): "
            f"{latest['failed']} of {latest['answered']} searches failed in 10 minutes, "
            f"{latest['hour_failed']} of {latest['hour_answered']} in an hour"
        )
    points, before = [], float("inf")
    for row in trend:
        if before - row["at"] < TREND_STEP - 30 or end - row["at"] > TREND_SECONDS:
            continue
        before = row["at"]
        reading = (
            "no answer"
            if row["state"] == "no answer"
            else f"{row['failed']}/{row['answered']}"
        )
        points.append(f"{_clock(row['at'], now)} {reading}")
    lines.append(
        "failed/answered per 10 minutes, oldest first: " + ", ".join(reversed(points))
    )
    changed = [
        f"{_clock(row['at'], now)} searches moved to {row['server']}"
        for row in reversed(servers)
        if row["at"] >= current["opened"] - 6 * 3600 and row["at"] != first
    ]
    if changes is None:
        changed.append("repository changes unavailable")
    else:
        changed += [
            f"{_clock(at, now)} {title}"
            for at, title in sorted(changes)
            if current["opened"] - 6 * 3600 <= at <= now
        ][-8:]
    lines.append("changes around it: " + ("; ".join(changed) or "none seen"))
    past = [
        f"{_clock(e['opened'], now)} for {_span((e['ended'] or now) - e['opened'])}, "
        f"'{e['worst']}', at most {e['peak_failed']} of {e['peak_answered']} failed in "
        "10 minutes"
        for e in episodes[1:]
    ]
    lines.append("earlier episodes: " + ("; ".join(past) or "none"))
    lines.append(
        "private reports about typeahead in 14 days: "
        + (
            "; ".join(
                f"{r['incident']} {r['state']} {_clock(r['attempted'], now)}"
                for r in told
            )
            or "none"
        )
        + f". This episode's report_operator key is {KEY_PREFIX}{current['opened']}; "
        "a later message with different news needs its own suffix."
    )
    return "\n".join(lines)


async def typeahead_block(now: float | None = None) -> str:
    now = time.time() if now is None else now
    if not render(now, []):
        return ""
    return render(now, await read_changes())


def typeahead_task(news: str, conversation: str) -> str:
    return (
        f"{news} — see [TYPEAHEAD SEARCH]."
        "\n\n[PRIVATE CONVERSATION — your recent messages with the operator. "
        "None are new; this run is not a reply.]\n" + conversation
    )
