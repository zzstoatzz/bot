"""query_traces — phi reads her own execution traces (logfire).

One read-only tool over logfire's query API. The traces are the ground
truth of phi's behavior: every tool call, argument, and swallowed error
across all her runs. The self-traces skill carries the wayfinding (span
shapes, recipes, discipline); this module is just the pipe.
"""

import json
import logging
from datetime import datetime
from typing import Annotated

import httpx
from pydantic import Field

from bot.config import settings
from bot.core.archive import read_archive_page

logger = logging.getLogger("bot.tools.traces")

_QUERY_URL = "https://logfire-us.pydantic.dev/v1/query"
_MAX_OUTPUT_CHARS = 6000


def _render_columnar(payload: dict) -> str:
    """Transpose logfire's columnar response into readable rows."""
    columns = payload.get("columns") or []
    if not columns:
        return "no rows"
    names = [c["name"] for c in columns]
    values = [c.get("values") or [] for c in columns]
    n_rows = max((len(v) for v in values), default=0)
    if n_rows == 0:
        return "no rows"
    lines = [" | ".join(names)]
    for i in range(n_rows):
        lines.append(" | ".join(str(v[i]) if i < len(v) else "" for v in values))
    out = "\n".join(lines)
    if len(out) > _MAX_OUTPUT_CHARS:
        out = out[:_MAX_OUTPUT_CHARS] + f"\n... truncated ({n_rows} rows total)"
    return out


async def read_traces(sql: str, start: datetime, end: datetime | None = None) -> str:
    token = settings.logfire.read_token
    if not token:
        return "trace access is not configured (no read token)"
    if sql.lstrip().split(None, 1)[0].lower() not in ("select", "with"):
        return "only SELECT queries are supported"
    params = {"sql": sql, "min_timestamp": start.isoformat()}
    if end:
        params["max_timestamp"] = end.isoformat()
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.get(
                _QUERY_URL,
                params=params,
                headers={
                    "Authorization": f"Bearer {token}",
                    "Accept": "application/json",
                },
            )
        if resp.status_code >= 400:
            return f"query failed ({resp.status_code}): {resp.text[:300]}"
        return _render_columnar(resp.json())
    except Exception as e:
        logger.warning(f"query_traces failed: {e}")
        return f"trace query unavailable right now ({type(e).__name__})"


def register(agent):
    @agent.tool_plain
    async def query_traces(
        sql: Annotated[
            str,
            Field(
                description=(
                    "SQL SELECT over the `records` table (DataFusion engine, "
                    "postgres-like). The table is shared with other "
                    "services: filter service_name = 'phi'. Always include a "
                    "LIMIT and only the columns you need."
                )
            ),
        ],
        start: Annotated[
            datetime,
            Field(
                description=(
                    "ISO 8601 start of the time window, e.g. "
                    "'2026-07-16T00:00:00Z'. Required — the database holds "
                    "weeks of history and unbounded queries flood context."
                )
            ),
        ],
        end: Annotated[
            datetime | None,
            Field(description="ISO 8601 end of the window. Defaults to now."),
        ] = None,
    ) -> str:
        """Read Logfire execution records for behavior audits and incident analysis.

        Use self-traces for tool-call and error queries, or phi-prompt-inspect
        for recorded prompts. Bound the time window, select only needed fields,
        and include LIMIT. Output is capped at 6,000 characters; large fields
        need SQL substring slices. Redacted or missing telemetry is incomplete
        evidence, not proof that an event did not occur.
        """
        return await read_traces(sql, start, end)

    @agent.tool_plain
    async def read_archive(
        did: Annotated[
            str,
            Field(
                description="Repository DID to inspect (resolve handles first).",
                pattern=r"^did:[a-z]+:[A-Za-z0-9._:%-]+$",
            ),
        ],
        collection: Annotated[
            str,
            Field(
                description="Exact collection, e.g. app.bsky.feed.post. Other authors require their own read.",
                pattern=r"^[A-Za-z][A-Za-z0-9.-]+\.[A-Za-z][A-Za-z0-9]+$",
            ),
        ],
        after_seq: Annotated[
            int,
            Field(
                ge=0,
                description="Exclusive stream.waow.tech sequence cursor; 0 begins retained archive. Use returned next_after_seq to continue.",
            ),
        ] = 0,
        through_seq: Annotated[
            int | None,
            Field(
                ge=0,
                description="Keep the first page's through_seq to pin the sealed snapshot across pages.",
            ),
        ] = None,
        contains: Annotated[
            str,
            Field(
                max_length=200,
                description="Optional literal substring in record JSON; filters matches, not archive download work.",
            ),
        ] = "",
        limit: Annotated[
            int,
            Field(ge=1, le=20, description="Maximum matching records in this page."),
        ] = 10,
    ) -> str:
        """Read a bounded page of public historical repository records from Jetstream V2.

        Load self-traces for coverage and thread reconstruction. Returns original
        record data, archive times, and continuation state. No memory writes or
        public actions. An incomplete page with no matches is not an empty history.
        """
        if not settings.jetstream_api_key:
            return "archive access is not configured"
        if through_seq is not None and through_seq < after_seq:
            return "through_seq must be at least after_seq"
        result = await read_archive_page(
            settings.jetstream_api_key,
            did=did,
            collection=collection,
            after_seq=after_seq,
            through_seq=through_seq,
            contains=contains,
            limit=limit,
        )
        return json.dumps(result, ensure_ascii=False)
