"""Operator-owned direction and Phi-owned progress share one PDS record."""

from datetime import UTC, datetime

from bot.core.atproto_client import BotClient

GOAL_COLLECTION = "io.zzstoatzz.phi.goal"

# Hard caps for the phi-writable goal fields. These are states and steps —
# on 2026-08-07 the chicken goal's `current` was a 1,600-char trading
# journal (per-position marks, EV math, doctrine citations) rendered into
# every run's context. The reasoning belongs in a greengale report or a
# memory; the field carries the conclusion. Enforced at the tool
# (update_goal_progress rejects over-cap writes) and clamped at render for
# values written before the cap existed.
FIELD_CAPS = {
    "current_state": 400,
    "next_step": 250,
    "last_step": 250,
    "progress_signal": 300,
}


async def list_goals(client: BotClient) -> list[dict]:
    """Keep both actionable and paused goals available until retirement."""
    await client.authenticate()
    if not client.client.me:
        return []
    repo = client.client.com.atproto.repo
    cursor = None
    out = []
    while True:
        page = repo.list_records(
            {
                "repo": client.client.me.did,
                "collection": GOAL_COLLECTION,
                "limit": 100,
                "cursor": cursor,
            }
        )
        for rec in page.records:
            value = dict(rec.value)
            if not value.get("retired_at"):
                out.append({**value, "_rkey": rec.uri.split("/")[-1]})
        if not page.cursor:
            return out
        cursor = page.cursor


async def get_goal(client: BotClient, rkey: str) -> tuple[dict, str]:
    await client.authenticate()
    assert client.client.me is not None
    response = client.client.com.atproto.repo.get_record(
        params={
            "repo": client.client.me.did,
            "collection": GOAL_COLLECTION,
            "rkey": rkey,
        }
    )
    record = dict(response.value)
    if record.get("retired_at"):
        raise ValueError(f"goal {rkey!r} is retired")
    if not response.cid:
        raise ValueError("missing goal revision")
    return record, response.cid


def _replace(client: BotClient, rkey: str, record: dict, cid: str) -> str:
    assert client.client.me is not None
    return client.client.com.atproto.repo.put_record(
        data={
            "repo": client.client.me.did,
            "collection": GOAL_COLLECTION,
            "rkey": rkey,
            "record": record,
            "swap_record": cid,
        }
    ).uri


async def upsert_goal(
    client: BotClient,
    rkey: str | None,
    title: str,
    description: str,
    metabolism: str,
    kind: str = "goal",
    *,
    retire: bool = False,
) -> str:
    now = datetime.now(UTC).isoformat()
    if retire:
        if not rkey or title or description or metabolism:
            raise ValueError("retirement takes only an existing rkey and retire=true")
        record, cid = await get_goal(client, rkey)
        record.update(retired_at=now, updated_at=now)
        return _replace(client, rkey, record, cid)

    if kind not in ("goal", "interest") or not all(
        v.strip() for v in (title, description, metabolism)
    ):
        raise ValueError("a goal or interest needs a title, description and metabolism")
    scope = {
        "title": title,
        "description": description,
        "metabolism": metabolism,
        "kind": kind,
        "updated_at": now,
    }
    if rkey is not None:
        record, cid = await get_goal(client, rkey)
        record.update(scope)
        return _replace(client, rkey, record, cid)

    await client.authenticate()
    assert client.client.me is not None
    return client.client.com.atproto.repo.create_record(
        data={
            "repo": client.client.me.did,
            "collection": GOAL_COLLECTION,
            "record": {**scope, "created_at": now},
        }
    ).uri


async def update_goal_progress(
    client: BotClient,
    rkey: str,
    current_state: str,
    next_step: str,
    last_step: str,
    blocked_by: str | None = None,
    evidence_uris: list[str] | None = None,
    progress_signal: str | None = None,
) -> str | None:
    """Update a goal's OPERATIONAL fields, preserving its constitutional ones.

    A corrected reference or measure counts as progress. Rephrasing the
    last step alone does not refresh the date of the saved state.
    """
    existing, cid = await get_goal(client, rkey)
    blocked_by = (
        (existing.get("blocked_by") or "") if blocked_by is None else blocked_by.strip()
    )
    if (
        existing.get("current_state") == current_state
        and existing.get("next_step") == next_step
        and (existing.get("blocked_by") or "") == blocked_by
        and (not evidence_uris or existing.get("evidence_uris") == evidence_uris)
        and (
            progress_signal is None
            or existing.get("progress_signal") == progress_signal
        )
    ):
        return None
    now = datetime.now(UTC).isoformat()
    record = dict(existing)
    record.update(
        current_state=current_state,
        next_step=next_step,
        last_step=last_step,
        last_step_at=now,
        blocked_by=blocked_by,
        updated_at=now,
    )
    if evidence_uris:
        record["evidence_uris"] = evidence_uris
    if progress_signal is not None:
        record["progress_signal"] = progress_signal
    return _replace(client, rkey, record, cid)
