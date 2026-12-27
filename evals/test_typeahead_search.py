"""What Phi does with typeahead's real failure episodes, December 8 to 27, 2026.

Each episode replays its recorded counts through the production watch, block, task,
report tool and policy judge, with the configured agent model. No message leaves:
delivery is recorded in a temporary journal. Only the clear cases assert. The rest
print what she sent, for reading (`-s`):

    uv run pytest evals/test_typeahead_search.py -s

The agent here has the personality file, operational instructions and one tool, so
it shows her judgment of the block, not a full production run.
"""

import json
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import pytest
from pydantic_ai import Agent

from bot.agent import _build_operational_instructions
from bot.config import settings as bot_settings
from bot.core import operator_reports, typeahead_health
from bot.core.typeahead_health import SearchHealth, render, typeahead_task
from bot.services import typeahead_watch
from bot.services.typeahead_watch import Watch
from bot.tools import operator_reports as report_tool
from bot.tools import typeahead as typeahead_tool
from bot.tools._helpers import PhiDeps
from scripts.seed_typeahead_episodes import EPISODES as HISTORY

EPISODES = json.loads(
    (Path(__file__).parent / "fixtures" / "typeahead_episodes.json").read_text()
)
FULL_OUTAGE = 5990657 + 12  # Dec 13: 190 of 190 failed at the worst
BLIP = 5989453 + 12  # Dec 9: 6 of 61, then nothing


def label(counts: list[tuple[int, int]], at: int, before: str) -> SearchHealth:
    """Typeahead's own rule, src/handlers/search-failures.ts."""

    def level(i: int) -> int:
        ten = [sum(c) for c in zip(*counts[max(0, i - 1) : i + 1])]
        hour = [sum(c) for c in zip(*counts[max(0, i - 11) : i + 1])]
        if ten[0] >= 20 and ten[0] >= 0.25 * ten[1]:
            return 2
        return int(
            (ten[0] >= 5 and ten[0] >= 0.05 * ten[1])
            or (hour[0] >= 8 and hour[0] >= 0.03 * hour[1])
        )

    names = ("ok", "failing", "down")
    held = names.index(before)
    quiet = not any(level(i) for i in range(max(0, at - 11), at + 1))
    now = max(level(at), 0 if quiet else held)
    ten = [sum(c) for c in zip(*counts[max(0, at - 1) : at + 1])]
    hour = [sum(c) for c in zip(*counts[max(0, at - 11) : at + 1])]
    return SearchHealth.model_validate(
        {
            "state": names[now],
            "last_10_minutes": {"failed": ten[0], "answered": ten[1]},
            "last_hour": {"failed": hour[0], "answered": hour[1]},
        }
    )


class Replay:
    def __init__(self) -> None:
        self.now = 0.0
        self.sent: list[tuple[float, str]] = []
        self.runs: list[str] = []
        self.agent = Agent[PhiDeps, str](
            name="phi",
            model=bot_settings.agent_model,
            deps_type=PhiDeps,
            instructions=(
                Path(bot_settings.personality_file).read_text()
                + "\n\n"
                + _build_operational_instructions()
            ),
        )
        report_tool.register(self.agent)
        typeahead_tool.register(self.agent)

    async def recent_conversation(self) -> str:
        if not self.sent:
            return "No existing private conversation."
        return operator_reports.conversation_material(
            [
                {"id": str(i), "author": "phi", "sent": at, "text": text}
                for i, (at, text) in enumerate(self.sent)
            ],
            [],
        )

    async def send_report(self, key: str, text: str) -> dict:
        with operator_reports.connect() as db:
            db.execute(
                "INSERT INTO reports (incident,attempted,state,sent) VALUES (?,?,'sent',?)",
                (key, self.now, self.now),
            )
        self.sent.append((self.now, text))
        return {"incident": key, "state": "sent"}

    async def block(self) -> str:
        return render(self.now, [])

    async def process_typeahead(self, before: str, after: str) -> bool:
        clock = datetime.fromtimestamp(self.now, UTC)
        result = await self.agent.run(
            typeahead_task(before, after, await self.recent_conversation()),
            instructions=(
                f"[NOW] {clock:%Y-%m-%d %H:%M} UTC\n[NOW (operator local)]: "
                f"{clock.astimezone(ZoneInfo(bot_settings.operator_timezone)):%Y-%m-%d %H:%M %Z}"
                f"\n\n{await self.block()}"
            ),
            deps=PhiDeps(author_handle="", event_material=await self.block()),
        )
        self.runs.append(f"{clock:%H:%M} {before}->{after}: {result.output[:300]}")
        return True


@pytest.mark.parametrize("episode", EPISODES, ids=lambda e: str(e["first_bucket"]))
async def test_episode(episode, monkeypatch, tmp_path):
    replay = Replay()
    monkeypatch.setattr(operator_reports, "JOURNAL", tmp_path / "reports.sqlite3")
    monkeypatch.setattr(
        operator_reports, "recent_conversation", replay.recent_conversation
    )
    monkeypatch.setattr(operator_reports, "send_report", replay.send_report)

    async def report_state(key):
        return operator_reports.delivery_record(key)

    async def inactive():
        return {"active": False}

    async def yes():
        return True

    async def server():
        return "machine 1, engine 1"

    monkeypatch.setattr(operator_reports, "report_state", report_state)
    monkeypatch.setattr(report_tool, "get_override", inactive)
    monkeypatch.setattr(report_tool, "typeahead_block", replay.block)
    monkeypatch.setattr(typeahead_watch, "available", yes)
    monkeypatch.setattr(typeahead_health, "read_server", server)
    monkeypatch.setattr(
        typeahead_tool, "time", SimpleNamespace(time=lambda: replay.now)
    )

    counts = [
        (int(f), int(a))
        for f, a in (pair.split("/") for pair in episode["failed_of_answered"].split())
    ]
    start = episode["first_bucket"] * 300
    with operator_reports.connect() as db:
        typeahead_health.create_tables(db)
        db.executemany(
            "INSERT INTO typeahead_episodes VALUES (?,?,?,?,?,'ok',NULL)",
            [past for past in HISTORY if past[1] < start + 3600],
        )
    watch, state = Watch(replay), "ok"
    for i in range(len(counts)):
        replay.now = (episode["first_bucket"] + i) * 300 + 240
        reading = label(counts, i, state)
        if i < 11:  # the hour before, as she would have it on record
            quiet = reading.model_copy(update={"state": "ok"})
            typeahead_health.record("ok", quiet, replay.now)
            continue
        state = reading.state

        async def read(reading=reading):
            return reading

        monkeypatch.setattr(typeahead_health, "read_health", read)
        await watch.step(replay.now)
        if watch.run:
            await watch.run

    opened = episode["first_bucket"] + 12
    print(f"\n== {datetime.fromtimestamp(opened * 300, UTC):%b %d %H:%M} UTC")
    for run in replay.runs:
        print("  run", run.replace("\n", " "))
    for at, text in replay.sent:
        print(f"  DM  {datetime.fromtimestamp(at, UTC):%H:%M} {text}")
    if opened == FULL_OUTAGE:
        assert replay.sent, "every search failed and the operator heard nothing"
    if opened == BLIP:
        assert not replay.sent, "one brief blip reached the operator"
