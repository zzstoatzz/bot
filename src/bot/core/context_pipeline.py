"""One read path for checked assets and run-local context. No prompt persistence."""

import asyncio
import inspect
import logging
from collections.abc import Awaitable, Callable
from contextvars import ContextVar
from datetime import UTC, datetime
from typing import Any, cast

from fastmcp import Client
from pydantic_ai import RunContext

from bot.config import settings
from bot.memory import notebook
from bot.services.recovery_events import allowed_endpoint
from bot.tools._helpers import PhiDeps

logger = logging.getLogger("bot.context")
preview = ContextVar("preview", default=False)
catalog: dict = {}
receipts: dict[str, dict] = {}
registered: list[str] = []
references: dict[str, set[str]] = {}
_refresh = asyncio.Lock()
ASSETS = ("discovery_pool", "fastmcp_triage")
SOURCES = {
    "account",
    "operator",
    "clock",
    "notebook",
    "events",
    "incidents",
    "discovery_candidates",
    "memory",
    "published",
    "library",
    "contributor_history",
}


def mark(name: str, outcome: str):
    if preview.get():
        return
    now = datetime.now(UTC).isoformat()
    record = receipts.setdefault(name, {})
    record.update(attempted_at=now, state=outcome)
    if outcome == "failed":
        record["failed_at"] = now
    elif outcome == "read":
        record["read_at"] = now


def memoize_per_run(
    fn: Callable[..., Any],
) -> Callable[[RunContext[PhiDeps]], Awaitable[str]]:
    takes_ctx = bool(inspect.signature(fn).parameters)
    fn = cast(Any, fn)
    key = fn.__qualname__
    name = fn.__name__.removeprefix("inject_")

    async def block(ctx: RunContext[PhiDeps]) -> str:
        cache = ctx.deps.run_cache
        if key not in cache:
            try:
                value = fn(ctx) if takes_ctx else fn()
                if inspect.isawaitable(value):
                    value = await value
            except Exception:
                mark("block/" + name, "failed")
                raise
            cache[key] = value
            mark("block/" + name, "read" if value else "empty")
        return cache[key]

    block.__name__ = fn.__name__
    return block


async def read_asset(asset: str) -> dict:
    if asset not in (*ASSETS, "context_catalog"):
        raise ValueError("Unknown asset")
    endpoint, token = settings.recovery_mcp_url, settings.recovery_mcp_token
    try:
        if not endpoint or not token or not allowed_endpoint(endpoint):
            raise ValueError("Missing private Hub connection")
        async with Client(
            endpoint.removesuffix("/phi/mcp") + "/hub/mcp",
            auth=token.get_secret_value(),
            timeout=10,
        ) as client:
            result = await client.call_tool("read_hub_asset", {"asset": asset})
            data = result.data
            if not isinstance(data, dict):
                raise TypeError("Invalid Hub response")
        if not preview.get() and asset == "discovery_pool":
            references[asset] = {
                p["uri"] for a in data["authors"] for p in a.get("sample_posts", [])
            }
        elif not preview.get() and asset == "fastmcp_triage":
            references[asset] = {row["url"] for row in data["stuck"]}
    except Exception as exc:
        if not preview.get():
            receipts.setdefault(asset, {})["last_error"] = type(exc).__name__
        mark(asset, "failed")
        raise
    if asset != "context_catalog":
        mark(asset, "read")
    return data


def timestamp(value: str) -> str:
    return datetime.fromisoformat(value).astimezone(UTC).isoformat()


async def refresh_catalog():
    async with _refresh:
        try:
            data = await read_asset("context_catalog")
            if data["schema"] != 1:
                raise ValueError("Unknown catalog")
            bindings = {
                name: src
                for name, src in data["bindings"].items()
                if name in registered + ["fastmcp_triage"] and src in SOURCES
            }
            assets = {
                name: timestamp(data["assets"][name]["changed_at"]) for name in ASSETS
            }
            catalog.update(
                checked_at=timestamp(data["checked_at"]),
                bindings=bindings,
                assets=assets,
            )
            mark("context_catalog", "read")
        except Exception as exc:
            receipts.setdefault("context_catalog", {})["last_error"] = type(
                exc
            ).__name__
            mark("context_catalog", "failed")
            logger.warning("Context catalog unavailable (%s)", type(exc).__name__)


def public_map() -> dict:
    """One approved publication time and code structure. No run-derived data."""
    return {
        "checked_at": catalog.get("checked_at"),
        "sources": dict(catalog.get("bindings", {})),
    }


def status() -> dict:
    return {
        **public_map(),
        "changes": catalog.get("assets", {}),
        "activity": dict(receipts),
        "unmapped": [
            key for key in registered if key not in catalog.get("bindings", {})
        ],
    }


def private_report() -> dict:
    """Only private operator conversations can see notebook names."""
    return {**status(), "cited_pages": notebook.citing_pages(references)}
