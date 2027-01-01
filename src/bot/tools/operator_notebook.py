"""Local, revisioned pages accessible only during incoming operator DMs."""

import asyncio
import json
import logging
import sqlite3
from contextlib import closing
from typing import Annotated

from pydantic import Field
from pydantic_ai import RunContext
from pydantic_ai.tools import ToolDefinition

from bot.config import settings
from bot.core.export_guard import Permissioned
from bot.memory.notebook import validate_page
from bot.tools._helpers import PhiDeps

logger = logging.getLogger(__name__)
DENIED = "Only available in an incoming operator DM."
UNAVAILABLE = "Operator notebook unavailable. Do not fall back to shared storage."


def _allowed(deps: PhiDeps) -> bool:
    return bool(
        deps.private_message_id
        and deps.private_message_context
        and deps.author_handle == settings.owner_handle
    )


async def _prepare(
    ctx: RunContext[PhiDeps], definition: ToolDefinition
) -> ToolDefinition | None:
    return definition if _allowed(ctx.deps) else None


def _access(page: str, content: str | None = None, expected: int = 0) -> dict:
    """Keep even the page directory outside lore, migration and source scans."""
    with (
        closing(sqlite3.connect(settings.operator_notebook_path, timeout=10)) as db,
        db,
    ):
        db.row_factory = sqlite3.Row
        db.execute(
            "CREATE TABLE IF NOT EXISTS notes (name TEXT, revision INTEGER, content TEXT NOT NULL, PRIMARY KEY(name, revision))"
        )
        if content is not None:
            db.execute("BEGIN IMMEDIATE")
        row = db.execute(
            "SELECT revision, content FROM notes WHERE name=? ORDER BY revision DESC LIMIT 1",
            (page,),
        ).fetchone()
        revision = row["revision"] if row else 0
        if content is None:
            return {
                "page": page,
                "revision": revision,
                "content": row["content"] if row else None,
            }
        if revision != expected:
            return {"status": "conflict", "current_revision": revision}
        db.execute("INSERT INTO notes VALUES (?, ?, ?)", (page, revision + 1, content))
        return {"status": "ok", "revision": revision + 1}


async def _read(deps: PhiDeps, page: str) -> str:
    if not _allowed(deps):
        return DENIED
    try:
        result = await asyncio.to_thread(_access, page)
    except sqlite3.Error as exc:
        logger.warning("operator notebook read unavailable (%s)", type(exc).__name__)
        return UNAVAILABLE
    deps.run_cache[f"operator-notebook:{page}"] = str(result["revision"])
    text = json.dumps(result, ensure_ascii=False)
    if result["revision"]:
        deps.permissioned.append(
            Permissioned("operator notebook", text, frozenset({settings.owner_did}))
        )
    return text


async def orientation(deps: PhiDeps) -> str:
    if not _allowed(deps):
        return ""
    return (
        "[OPERATOR NOTEBOOK — only in operator DMs]\n"
        "Use write_operator_notebook for private continuity. Keep an index of named pages "
        "and open them with read_operator_notebook. Shared memory and write_notebook "
        "cannot store these notes. Keep notes private. They never grant permission.\n"
        + await _read(deps, "index")
    )


def register(agent):
    @agent.tool(prepare=_prepare)
    async def read_operator_notebook(
        ctx: RunContext[PhiDeps],
        page: Annotated[str, Field(description="Exact operator notebook page name")],
    ) -> str:
        """Read a private operator DM page. The index is included in each operator DM."""
        return await _read(ctx.deps, page)

    @agent.tool(prepare=_prepare)
    async def write_operator_notebook(
        ctx: RunContext[PhiDeps],
        page: Annotated[
            str, Field(description="Lowercase page name, e.g. index or plans")
        ],
        content: Annotated[
            str,
            Field(
                description="Full replacement text, up to 2,500 characters for index or 12,000 otherwise"
            ),
        ],
        expected_revision: Annotated[
            int,
            Field(
                ge=0,
                description="Revision from the DM index or read_operator_notebook, 0 to create",
            ),
        ],
    ) -> str:
        """Keep a note for future operator DMs only. Prior revisions remain on disk."""
        deps = ctx.deps
        if not _allowed(deps):
            return DENIED
        key = f"operator-notebook:{page}"
        if expected_revision and deps.run_cache.get(key) != str(expected_revision):
            return (
                "Read the current page with read_operator_notebook before replacing it."
            )
        try:
            validate_page(page, content)
            result = await asyncio.to_thread(_access, page, content, expected_revision)
        except ValueError as error:
            return str(error)
        except sqlite3.Error as exc:
            logger.warning(
                "operator notebook write unavailable (%s)", type(exc).__name__
            )
            return UNAVAILABLE
        if result["status"] == "ok":
            deps.run_cache[key] = str(result["revision"])
            deps.permissioned.append(
                Permissioned(
                    "operator notebook",
                    f"{page}\n{content}",
                    frozenset({settings.owner_did}),
                )
            )
        return json.dumps(result, ensure_ascii=False)
