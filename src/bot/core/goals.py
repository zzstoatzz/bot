"""Operator-owned direction and Phi-owned progress share one PDS record."""

from datetime import UTC, datetime, timedelta

from atproto import AtUri

from bot.config import settings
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


PERIODS = {"daily": timedelta(days=1), "weekly": timedelta(days=7)}


def status(record: dict) -> str:
    if record.get("retired_at"):
        return "retired"
    if record.get("status") in ("retired", "completed"):
        return record["status"]
    if record.get("status") == "paused" or (record.get("blocked_by") or "").strip():
        return "paused"
    return "active"


def instant(value: str) -> datetime:
    stamp = datetime.fromisoformat(value)
    if stamp.tzinfo is None:
        raise ValueError("Include the timezone in the timestamp")
    return stamp.astimezone(UTC)


def expiration(record: dict, rkey: str) -> str:
    """The December goal predates expires_at. Only its original scope qualifies."""
    if record.get("kind") != "goal":
        return ""
    if "expires_at" in record:
        return record["expires_at"]
    if (
        rkey == "3n22t2p5gju2o"
        and record.get("scope_set_at") == "2026-12-29T23:37:45.803319+00:00"
    ):
        return "2027-01-01T00:00:00Z"
    return ""


def review_label(record: dict, now: datetime) -> str:
    due = record.get("next_review_at")
    if not due or status(record) != "active":
        return ""
    try:
        ready = instant(due) <= now
    except (TypeError, ValueError):
        return "invalid review time"
    return f"{record.get('cadence')} review {'DUE since' if ready else 'next'} {due}"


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
            if status(value) in ("active", "paused"):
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
    if status(record) in ("retired", "completed"):
        raise ValueError(f"goal {rkey!r} is {status(record)}")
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
    complete: bool = False,
    cadence: str = "event",
    next_review_at: str = "",
    proposed_by: str = "",
    expires_at: str = "",
    autonomous: bool = False,
) -> str:
    now = datetime.now(UTC).isoformat()
    if autonomous and not retire:
        raise ValueError("Only retirement of an expired goal is autonomous")
    if retire or complete:
        if (
            (retire and complete)
            or not rkey
            or any(
                (
                    title,
                    description,
                    metabolism,
                    next_review_at,
                    proposed_by,
                    expires_at,
                    cadence != "event",
                )
            )
        ):
            raise ValueError("Supply only a key and one terminal action")
        record, cid = await get_goal(client, rkey)
        if complete and record.get("kind") != "goal":
            raise ValueError("Only a finite goal can complete. Retire a practice.")
        end = "completed" if complete else "retired"
        actor = settings.owner_did
        if autonomous:
            deadline = expiration(record, rkey)
            if not deadline or instant(deadline) > instant(now):
                raise ValueError("This goal has no elapsed deadline")
            assert client.client.me is not None
            actor = client.client.me.did
            record["expires_at"] = deadline
            record["closure_reason"] = "Time window ended"
        record.update(status=end, updated_at=now, closed_by=actor)
        record[f"{end}_at"] = now
        record.pop("next_review_at", None)
        return _replace(client, rkey, record, cid)

    if kind not in ("goal", "practice") or not all(
        v.strip() for v in (title, description, metabolism)
    ):
        raise ValueError(
            "a goal or practice needs a title, description and working plan"
        )
    if cadence not in (*PERIODS, "event") or bool(next_review_at) != (
        cadence in PERIODS
    ):
        raise ValueError(
            "Daily and weekly reviews require next_review_at. Event plans omit it."
        )
    scope = {
        "title": title,
        "description": description,
        "metabolism": metabolism,
        "kind": kind,
        "cadence": cadence,
        "set_by": settings.owner_did,
        "scope_set_at": now,
        "updated_at": now,
    }
    if expires_at:
        if kind != "goal":
            raise ValueError("Only a finite goal may have a deadline")
        scope["expires_at"] = instant(expires_at).isoformat()
    if next_review_at:
        scope["next_review_at"] = instant(next_review_at).isoformat()
    if rkey is not None:
        if proposed_by:
            raise ValueError("Original proposer cannot be changed")
        record, cid = await get_goal(client, rkey)
        record.pop("next_review_at", None)
        record.pop("expires_at", None)
        record.update(scope, status=status(record))
        return _replace(client, rkey, record, cid)

    scope["status"] = "active"
    if proposed_by:
        if proposed_by not in ("phi", "operator"):
            raise ValueError("Unknown proposer")
        scope["proposed_by"] = proposed_by
    await client.authenticate()
    assert client.client.me is not None
    return client.client.com.atproto.repo.create_record(
        data={
            "repo": client.client.me.did,
            "collection": GOAL_COLLECTION,
            "record": {"$type": GOAL_COLLECTION, **scope, "created_at": now},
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
    activity_at: str = "",
    reviewed: bool = False,
    checked_at: str = "",
    check_result: str = "",
) -> str | None:
    """Update a goal's OPERATIONAL fields, preserving its constitutional ones.

    A corrected reference or measure counts as progress. Rephrasing the
    last step alone does not refresh the date of the saved state.
    """
    existing, cid = await get_goal(client, rkey)
    preserve_pause = blocked_by is None and status(existing) == "paused"
    blocked_by = (
        (existing.get("blocked_by") or "") if blocked_by is None else blocked_by.strip()
    )
    now = datetime.now(UTC)
    record = dict(existing)
    if any(
        len(value) > FIELD_CAPS[name]
        for name, value in (
            ("current_state", current_state),
            ("next_step", next_step),
            ("last_step", last_step),
            ("progress_signal", progress_signal or ""),
        )
    ):
        raise ValueError("Progress exceeds the goal field limits")
    if blocked_by != (existing.get("blocked_by") or ""):
        record.pop("checked_at", None)
        record.pop("check_result", None)
    if checked_at or check_result:
        if not blocked_by or not check_result.strip() or not checked_at:
            raise ValueError(
                "A paused check needs a condition, checked_at and check_result"
            )
        check = instant(checked_at)
        if check > now or (
            record.get("checked_at") and check < instant(record["checked_at"])
        ):
            raise ValueError("A check cannot be in the future or replace a newer check")
        record.update(checked_at=check.isoformat(), check_result=check_result.strip())
    if activity_at:
        when = instant(activity_at)
        if when > now or (
            existing.get("activity_at") and when < instant(existing["activity_at"])
        ):
            raise ValueError(
                "Work must be no later than now and no earlier than the last activity"
            )
        if not last_step.strip():
            raise ValueError("Describe the work that happened at activity_at")
        record.update(activity_at=when.isoformat(), last_step=last_step)
    if reviewed:
        period = PERIODS.get(existing.get("cadence", ""))
        if not period or not existing.get("next_review_at") or not activity_at:
            raise ValueError(
                "A scheduled review requires a due date and actual activity_at"
            )
        due = instant(existing["next_review_at"])
        work = instant(activity_at)
        if status(existing) != "active" or blocked_by or work < due:
            raise ValueError("Review is paused or not due at that time")
        record["next_review_at"] = (
            due + ((work - due) // period + 1) * period
        ).isoformat()
        record["reviewed_at"] = work.isoformat()
    if evidence_uris:
        for source in evidence_uris:
            uri = AtUri.from_str(source)
            if not (
                source.startswith("at://") and uri.host and uri.collection and uri.rkey
            ):
                raise ValueError("Evidence needs a full AT record URI")
        record["evidence_uris"] = evidence_uris
    if progress_signal is not None:
        record["progress_signal"] = progress_signal
    if (
        record == existing
        and existing.get("current_state") == current_state
        and existing.get("next_step") == next_step
        and (existing.get("blocked_by") or "") == blocked_by
    ):
        return None
    if not activity_at and not existing.get("activity_at"):
        record["last_step"] = last_step
    record.update(
        current_state=current_state,
        next_step=next_step,
        last_step_at=now.isoformat(),
        blocked_by=blocked_by,
        status="paused" if blocked_by or preserve_pause else "active",
        updated_at=now.isoformat(),
    )
    return _replace(client, rkey, record, cid)
