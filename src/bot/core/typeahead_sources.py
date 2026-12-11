"""Observe Typeahead's published caller labels on Phi's private volume."""

import asyncio
import json
import re
from datetime import UTC, datetime

import httpx

from bot.memory.notebook import connect

STATS_URL = "https://typeahead.waow.tech/stats"


def decode_sources(html: str) -> dict[str, int]:
    marker = "const allTraffic = "
    _, found, script = html.partition(marker)
    if not found:
        raise ValueError("Typeahead omitted the traffic source list")
    rows, _ = json.JSONDecoder().raw_decode(script.lstrip())
    count = re.search(r'id="source-count">\d+ of (\d+) apps<', html)
    if not isinstance(rows, list) or not count or len(rows) != int(count[1]):
        raise ValueError("Typeahead source list and rendered count disagree")
    if not rows:
        raise ValueError("Typeahead returned an empty source list")
    sources = {}
    for row in rows:
        if not isinstance(row, dict):
            raise TypeError("Malformed Typeahead source row")
        domain, hits = row.get("domain"), row.get("hits")
        if (
            not isinstance(domain, str)
            or not domain
            or type(hits) is not int
            or hits < 0
        ):
            raise ValueError("Malformed Typeahead source row")
        if domain in sources:
            raise ValueError("Duplicate Typeahead source label")
        sources[domain] = hits
    return sources


def observe(
    sources: dict[str, int], observed_at: datetime, *, include_rows: bool = False
) -> dict:
    day = observed_at.date().isoformat()
    with connect() as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute(
            "CREATE TABLE IF NOT EXISTS typeahead_source ("
            "label TEXT PRIMARY KEY, first_day TEXT NOT NULL, baseline INTEGER NOT NULL)"
        )
        db.execute(
            "CREATE TABLE IF NOT EXISTS typeahead_review (label TEXT PRIMARY KEY, "
            "checked_at TEXT NOT NULL, finding TEXT NOT NULL)"
        )
        initial = (
            db.execute("SELECT 1 FROM typeahead_source LIMIT 1").fetchone() is None
        )
        db.executemany(
            "INSERT OR IGNORE INTO typeahead_source VALUES (?, ?, ?)",
            ((label, day, initial) for label in sources),
        )
        new = [
            row["label"]
            for row in db.execute(
                "SELECT label FROM typeahead_source WHERE first_day = ? AND baseline = 0 "
                "ORDER BY label",
                (day,),
            )
        ]
        pending = [
            row["label"]
            for row in db.execute(
                "SELECT label FROM typeahead_source LEFT JOIN typeahead_review USING (label) "
                "WHERE baseline = 0 AND finding IS NULL ORDER BY first_day, label LIMIT 8"
            )
        ]
        history = {}
        findings = {}
        if include_rows:
            findings = {
                row["label"]: {
                    "checked_at": row["checked_at"],
                    "finding": row["finding"],
                }
                for row in db.execute("SELECT * FROM typeahead_review")
            }
            history = {
                row["label"]: row["first_day"]
                for row in db.execute(
                    "SELECT label, first_day FROM typeahead_source WHERE baseline = 0"
                )
            }
    report = {
        "observed_at": observed_at.isoformat(),
        "listed": len(sources),
        "possibly_capped": len(sources) >= 1000,
        "initialized": initial,
        "first_observed_today": new,
        "awaiting_review": pending,
    }
    if include_rows:
        report["private_findings"] = findings
        report["hits_by_label"] = sources
        report["first_observed_since_baseline"] = history
    return report


async def fetch_public_sources() -> dict[str, int]:
    async with httpx.AsyncClient(timeout=15) as client:
        response = await client.get(
            STATS_URL, headers={"User-Agent": "Phi-Typeahead-Watch/1"}
        )
        response.raise_for_status()
    return decode_sources(response.text)


async def read_sources(*, include_rows: bool = False) -> dict:
    sources = await fetch_public_sources()
    return await asyncio.to_thread(
        observe, sources, datetime.now(UTC), include_rows=include_rows
    )


def keep_findings(findings: dict[str, str], observed: list[str]) -> None:
    checked_at = datetime.now(UTC).isoformat()
    with connect() as db, db:
        db.executemany(
            "INSERT OR IGNORE INTO typeahead_review VALUES (?, ?, ?)",
            (
                (label, checked_at, findings[label])
                for label in observed
                if label in findings and findings[label].strip()
            ),
        )
