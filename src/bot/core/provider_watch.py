"""phi tells the operator when a hosting provider's incident reaches their checks.

On 2026-10-16 pds.zzstoatzz.io went down during Fly.io's platform-wide rolling
host reboots. Fly posted 28 minutes before the reboots began, and nothing told
the operator that the outage was Fly's and not theirs. Evergreen's /providers
already reads Fly's status page and lists the operator's checks each event
reaches; this watch turns each such event into one private DM.

The operator wants to hear about provider events that reach his services, but
in phi's words, with what she knows about those services, not as a courier
message. Each event is offered to her once (services/signals.py); she decides
what to tell him. A scheduled maintenance gets its own key, so the heads-up and
a later incident are separate signals. The operator override and pause still
silence it.
"""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any

import httpx

from bot.config import settings
from bot.core import operator_reports
from bot.services import signals

logger = logging.getLogger("bot.provider_watch")

PROVIDER_NAMESPACE = "provider:"
SERVICE_LIMIT = 6

_LEAD = {
    "incident": "fly.io incident",
    "maintenance": "fly.io maintenance in progress",
    "scheduled": "fly.io maintenance scheduled",
}


def _when(iso: str | None) -> str:
    if not iso:
        return ""
    stamp = datetime.fromisoformat(iso)
    return stamp.strftime("%b %-d %H:%M UTC")


def provider_notices(report: Any) -> list[tuple[str, str]]:
    """(journal key, DM text) for each Fly event that reaches a check. Pure.

    Events that reach none of the operator's checks are not news to them.
    """
    if not isinstance(report, dict):
        return []
    events = (report.get("fly") or {}).get("events") or []
    notices = []
    for event in events:
        if event.get("kind") not in _LEAD:
            logger.warning(f"unknown provider event kind {event.get('kind')!r}")
            continue
        services = event.get("services") or []
        if not services:
            continue
        names = sorted({f"{s['project']} {s['name']}" for s in services})
        shown = ", ".join(names[:SERVICE_LIMIT])
        if len(names) > SERVICE_LIMIT:
            shown += f" and {len(names) - SERVICE_LIMIT} more"
        window = ""
        if event["kind"] != "incident" and event.get("startsAt"):
            window = f" {_when(event['startsAt'])}"
            if event.get("endsAt"):
                window += f" to {_when(event['endsAt'])}"
        scope = (
            "all regions"
            if event.get("fleetWide")
            else ", ".join(event.get("regions") or [])
        )
        impact = (
            f" ({event['impact'].replace('_', ' ')})" if event.get("impact") else ""
        )
        text = (
            f"{_LEAD[event['kind']]}{window}: {event['name']}{impact}. "
            f"reaches {len(names)} of your checks ({scope}): {shown}. "
            f"if one is down, it is probably Fly's. {event['url']}"
        )
        notices.append(
            (f"{PROVIDER_NAMESPACE}fly:{event['kind']}:{event['id']}", text[:1000])
        )
    return notices


async def fetch_provider_report() -> dict[str, Any] | None:
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            resp = await client.get(settings.provider_status_url)
            resp.raise_for_status()
            return resp.json()
    except Exception as exc:
        logger.warning(f"provider status fetch failed: {exc}")
        return None


async def check_provider_watch(agent) -> None:
    """Offer each new provider notice to Phi once. Silent while paused or overridden."""
    if not await signals.available():
        return
    for key, text in provider_notices(await fetch_provider_report()):
        if operator_reports.delivery_record(key)["state"] != "not-sent":
            continue
        state = signals.offer(
            agent,
            key=f"note:{key.replace(':', '-')}",
            source="provider status",
            material=text
            + "\nThe operator asked to hear about provider events that reach his checks.",
        )
        if state == "accepted":
            logger.info(f"provider watch offered {key} to phi")
