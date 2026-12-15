from datetime import UTC, datetime, timedelta
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, Mock

import pytest

from bot.core import atproto_client
from bot.tools import posting
from bot.tools._helpers import PhiDeps

DID = "did:plc:phi"
URI = f"at://{DID}/app.bsky.feed.post/one"
PARENT = "at://did:plc:invited/app.bsky.feed.post/parent"


@pytest.fixture
def edit(monkeypatch):
    tools = {}
    posting.register(NS(tool=lambda f: tools.setdefault(f.__name__, f)))
    deps = PhiDeps(
        author_handle="",
        notifications_context={
            PARENT: {
                "reason": "mention",
                "author_handle": "friend.test",
                "cid": "parent",
                "post_text": "Any news?",
            }
        },
    )
    ctx = NS(deps=deps)
    old = NS(
        uri=URI,
        cid="original",
        record=NS(text="before"),
        indexed_at=datetime.now(UTC).isoformat(),
        author=NS(created_at=None),
    )
    new = NS(uri=URI, cid="new", record=NS(text="after"))
    record = {
        "$type": "app.bsky.feed.post",
        "text": "before",
        "createdAt": "2025-01-01T00:00:00Z",
        "langs": ["en"],
    }
    prior = {"uri": URI, "cid": old.cid, "value": record}
    client = Mock()
    client.me.did = DID
    put = client.com.atproto.repo.put_record
    put.return_value = new
    bot = NS(
        client=client,
        authenticate=AsyncMock(),
        create_post=AsyncMock(return_value=old),
        get_posts=AsyncMock(side_effect=[NS(posts=[old]), NS(posts=[new])]),
        require_unmuted_thread=AsyncMock(),
    )
    bot.replace_post_text = atproto_client.BotClient.replace_post_text.__get__(bot)
    monkeypatch.setattr(atproto_client, "record_local_write", Mock())
    monkeypatch.setattr(
        atproto_client,
        "asyncio",
        NS(to_thread=atproto_client.asyncio.to_thread, sleep=AsyncMock()),
    )
    judge = AsyncMock(return_value=(None, ""))
    override = AsyncMock(return_value={"active": False})
    for name, value in {
        "_policy_gate": judge,
        "bot_client": bot,
        "get_override": override,
        "fetch_record": AsyncMock(return_value=prior),
        "coverage_note": AsyncMock(return_value=""),
        "reply_coverage": AsyncMock(return_value=""),
        "_thread_participants": AsyncMock(return_value=set()),
        "_build_allowed_handles": AsyncMock(return_value=set()),
        "bot_status": Mock(),
    }.items():
        monkeypatch.setattr(posting, name, value)
    posting._receipt(deps, old, "before", False)
    return NS(
        post=tools["post"],
        ctx=ctx,
        bot=bot,
        put=put,
        judge=judge,
        prior=prior,
        old=old,
        override=override,
    )


@pytest.mark.parametrize("reply", [False, True])
async def test_edit_uses_actual_receipt_preserves_record_and_rechecks_policy(
    edit, reply
):
    edit.ctx.deps.run_cache.clear()
    if reply:
        ref = {"uri": PARENT, "cid": "parent"}
        edit.prior["value"]["reply"] = {"parent": ref, "root": ref}
    await edit.post(edit.ctx, "before", in_reply_to=PARENT if reply else "")
    result = await edit.post(edit.ctx, "after", edit=URI)
    assert "edited:" in result and "cid: new" in result
    assert edit.judge.await_count == 2
    assert bool(edit.judge.await_args.kwargs["contacts"]) == reply
    assert "before" in edit.judge.await_args.args[1]
    edit.bot.require_unmuted_thread.assert_awaited_once()
    edit.put.assert_called_once_with(
        {
            "repo": DID,
            "collection": "app.bsky.feed.post",
            "rkey": "one",
            "swap_record": "original",
            "record": {**edit.prior["value"], "text": "after"},
        }
    )
    await edit.post(edit.ctx, "again", edit=URI)
    assert edit.put.call_count == 1
    edit.bot.create_post.assert_awaited_once()


@pytest.mark.parametrize(
    "case",
    [
        "no receipt",
        "foreign",
        "expired",
        "recent account",
        "already edited",
        "changed",
        "rich",
        "mention",
        "link",
        "long",
        "muted",
        "policy",
        "override",
        "stale view",
        "parent",
    ],
)
async def test_refused_edit_never_creates_or_changes_a_post(edit, case):
    text = "after"
    options = {}
    if case == "no receipt":
        edit.ctx.deps.run_cache.clear()
    if case == "foreign":
        edit.bot.client.me.did = "someone else"
    if case == "expired":
        edit.old.indexed_at = (datetime.now(UTC) - timedelta(minutes=6)).isoformat()
    if case == "recent account":
        edit.old.author.created_at = datetime.now(UTC).isoformat()
    if case == "already edited":
        edit.old.editedAt = "now"
    if case == "changed":
        edit.prior["cid"] = "different"
    if case == "rich":
        edit.prior["value"]["facets"] = [{}]
    if case == "mention":
        text = "@other.test hello"
    if case == "link":
        text = "https://example.org"
    if case == "long":
        text = "x" * 301
    if case == "muted":
        edit.bot.require_unmuted_thread.side_effect = ValueError("muted")
    if case == "policy":
        edit.judge.return_value = ("blocked", "")
    if case == "override":
        edit.override.side_effect = [
            {"active": False},
            {"active": True, "message": "pause"},
        ]
    if case == "stale view":
        edit.bot.get_posts.side_effect = [NS(posts=[])]
    if case == "parent":
        options["in_reply_to"] = PARENT
    result = await edit.post(edit.ctx, text, edit=URI, **options)
    assert "edited:" not in result
    edit.put.assert_not_called()
    edit.bot.create_post.assert_not_called()


async def test_pds_success_alone_is_not_a_confirmed_edit(edit):
    edit.bot.get_posts.side_effect = [NS(posts=[edit.old])] + [NS(posts=[])] * 15
    assert "unconfirmed" in await edit.post(edit.ctx, "after", edit=URI)
    edit.put.assert_called_once()
