"""The guard covers every MCP server, not just pdsx.

2026-07-25. Three holes closed at once:

- `delete_record` was absent from pdsx's mutation set, so a delete into
  any collection — including `app.bsky.feed.post` — passed untouched. The
  one destructive verb was the unchecked one. That fix over-corrected into
  a flat refusal, which left phi able to post and unable to unsay; since
  2026-08-19 a delete of her own record is *governed* instead — see the
  retraction tests below.
- semble writes were logged but never override-gated, so safe mode
  stopped phi posting to bluesky while leaving her free to publish cosmik
  cards.
- tangled had no hook at all, and it carries phi's PDS credentials:
  issues and comments there are public actions in her own name.

The operator override lived only in `tools/posting.py` and
`tools/topchicken.py`. Anything reaching the network through an MCP
server went around it.
"""

from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest

from bot.config import settings
from bot.core import mcp_guard, ops_log
from bot.core.mcp_guard import _semble_writes, make_mcp_guard
from bot.tools import posting


@pytest.fixture
def calls():
    return []


def call_tool_stub(calls: list):
    async def call_tool(name, args, *, metadata=None):
        calls.append((name, args))
        return "ok"

    return call_tool


def override(active: bool, message: str = "paused while i debug"):
    async def get_override():
        return {"active": active, "message": message, "updatedAt": ""}

    return get_override


# --- the destructive verb that was never checked ---------------------------


MY_DID = "did:plc:65sucjiel52gefhcdcypynsr"


def _own_record(text: str = "a post i regret"):
    """Patch bot_client so the repo looks like phi's and the record fetches."""
    client = SimpleNamespace()
    client.me = type("M", (), {"did": MY_DID, "handle": "phi.zzstoatzz.io"})()

    class Repo:
        @staticmethod
        def get_record(params):
            return type("R", (), {"value": {"text": text}})()

    client.com = type("Com", (), {"atproto": type("A", (), {"repo": Repo})})()
    return type("B", (), {"client": client})()


async def test_retracting_her_own_post_is_governed_not_refused(monkeypatch, calls):
    """The capability b3461a6 removed. A guard routes a capability through
    the check; it does not delete the capability."""
    monkeypatch.setattr(mcp_guard, "get_override", override(False))
    monkeypatch.setattr("bot.core.atproto_client.bot_client", _own_record())
    guard = mcp_guard.make_mcp_guard("pdsx", "test")
    with patch(
        "bot.tools.posting._policy_gate", AsyncMock(return_value=(None, ""))
    ) as gate:
        result = await guard(
            None,
            call_tool_stub(calls),
            "delete_record",
            {"uri": f"at://{MY_DID}/app.bsky.feed.post/abc"},
        )
    assert "refused" not in str(result)
    assert calls, "the judged delete never reached pdsx"
    # the judge must rule on the content, not just the pointer
    assert gate.await_args is not None
    assert "a post i regret" in gate.await_args.args[0]


async def test_a_successful_retraction_warns_against_a_dangling_reference(
    monkeypatch, calls
):
    """2026-08-19: the first real retraction was replaced by a post opening
    "deleted the report" — a reference to something no reader could see."""
    monkeypatch.setattr(mcp_guard, "get_override", override(False))
    monkeypatch.setattr("bot.core.atproto_client.bot_client", _own_record())
    guard = mcp_guard.make_mcp_guard("pdsx", "test")
    with patch("bot.tools.posting._policy_gate", AsyncMock(return_value=(None, ""))):
        result = await guard(
            None,
            call_tool_stub(calls),
            "delete_record",
            {"uri": f"at://{MY_DID}/app.bsky.feed.post/abc"},
        )
    assert "stands on its own" in result


async def test_the_judge_can_still_block_a_retraction(monkeypatch, calls):
    monkeypatch.setattr(mcp_guard, "get_override", override(False))
    monkeypatch.setattr("bot.core.atproto_client.bot_client", _own_record())
    guard = mcp_guard.make_mcp_guard("pdsx", "test")
    with patch(
        "bot.tools.posting._policy_gate",
        AsyncMock(return_value=("refused: policy says keep it", "")),
    ):
        result = await guard(
            None,
            call_tool_stub(calls),
            "delete_record",
            {"uri": f"at://{MY_DID}/app.bsky.feed.post/abc"},
        )
    assert "refused" in result
    assert calls == [], "a blocked delete reached pdsx"


async def test_retracting_someone_elses_record_is_refused(monkeypatch, calls):
    monkeypatch.setattr(mcp_guard, "get_override", override(False))
    monkeypatch.setattr("bot.core.atproto_client.bot_client", _own_record())
    guard = mcp_guard.make_mcp_guard("pdsx", "test")
    result = await guard(
        None,
        call_tool_stub(calls),
        "delete_record",
        {"uri": "at://did:plc:someoneelse/app.bsky.feed.post/a"},
    )
    assert "refused" in result
    assert calls == [], "a delete into another repo reached pdsx"


@pytest.mark.parametrize(
    "uri",
    [
        f"at://{MY_DID}/app.bsky.feed.post/abc",
        "at://phi.zzstoatzz.io/app.bsky.feed.post/abc",
        "app.bsky.feed.post/abc",
    ],
)
async def test_retraction_accepts_every_uri_form_pdsx_does(monkeypatch, calls, uri):
    """2026-10-08: pdsx's delete_record takes one ``uri``. The guard read an
    ``rkey`` argument pdsx never sends, so every retraction was refused with
    "needs an rkey" and phi left a duplicate post up."""
    monkeypatch.setattr(mcp_guard, "get_override", override(False))
    monkeypatch.setattr("bot.core.atproto_client.bot_client", _own_record())
    guard = mcp_guard.make_mcp_guard("pdsx", "test")
    with patch("bot.tools.posting._policy_gate", AsyncMock(return_value=(None, ""))):
        result = await guard(None, call_tool_stub(calls), "delete_record", {"uri": uri})
    assert "refused" not in str(result)
    assert calls, "the judged delete never reached pdsx"


async def test_retraction_still_refused_under_an_operator_override(monkeypatch, calls):
    """Safe mode stops phi acting. Retraction is an action."""
    monkeypatch.setattr(mcp_guard, "get_override", override(True))
    monkeypatch.setattr("bot.core.atproto_client.bot_client", _own_record())
    guard = mcp_guard.make_mcp_guard("pdsx", "test")
    result = await guard(
        None,
        call_tool_stub(calls),
        "delete_record",
        {"uri": f"at://{MY_DID}/app.bsky.feed.post/abc"},
    )
    assert "paused while i debug" in result
    assert calls == []


async def test_create_and_update_into_a_feed_collection_still_refused(
    monkeypatch, calls
):
    monkeypatch.setattr(mcp_guard, "get_override", override(False))
    guard = mcp_guard.make_mcp_guard("pdsx", "test")
    for verb in ("create_record", "update_record"):
        result = await guard(
            None, call_tool_stub(calls), verb, {"collection": "app.bsky.feed.like"}
        )
        assert "refused" in result
    assert calls == []


async def test_phis_own_collections_still_pass(monkeypatch, calls):
    """The guard must not become a wall — her custom lexicons are the
    point of having pdsx at all."""
    monkeypatch.setattr(mcp_guard, "get_override", override(False))
    guard = mcp_guard.make_mcp_guard("pdsx", "test")
    result = await guard(
        None,
        call_tool_stub(calls),
        "create_record",
        {"collection": "network.cosmik.card"},
    )
    assert result == "ok"
    assert len(calls) == 1


# --- the override now reaches every server ---------------------------------


async def test_override_blocks_a_semble_write(monkeypatch, calls):
    monkeypatch.setattr(mcp_guard, "get_override", override(True))
    guard = mcp_guard.make_mcp_guard("semble", "test")
    result = await guard(
        None,
        call_tool_stub(calls),
        "semble_execute",
        {"code": 'await call_tool("cards_add_url", {"url": "x"})'},
    )
    assert "operator override is active" in result
    assert calls == []


async def test_override_blocks_a_tangled_write(monkeypatch, calls):
    """The gap: issues and comments are public actions in phi's name."""
    monkeypatch.setattr(mcp_guard, "get_override", override(True))
    guard = mcp_guard.make_mcp_guard("tangled", "test")
    result = await guard(
        None, call_tool_stub(calls), "tangled_create_issue", {"title": "x"}
    )
    assert "operator override is active" in result
    assert calls == []


async def test_override_never_blocks_reads(monkeypatch, calls):
    """Safe mode stops phi acting, not thinking — she can still read while
    the operator sorts something out."""
    monkeypatch.setattr(mcp_guard, "get_override", override(True))
    for server, tool in [
        ("pdsx", "get_record"),
        ("pdsx", "list_records"),
        ("tangled", "tangled_get_repo"),
        ("semble", "semble_search"),
        ("pub-search", "pub_search"),
    ]:
        guard = mcp_guard.make_mcp_guard(server, "test")
        assert await guard(None, call_tool_stub(calls), tool, {}) == "ok", tool


@pytest.mark.parametrize(
    "tool",
    [
        "doodl_new_draft",
        "doodl_edit_draft",
        "doodl_publish_draft",
        "doodl_remix_drawing",
        "doodl_delete_draft",
        "doodl_delete_drawing",
    ],
)
async def test_safe_mode_stops_doodl_drafts_and_drawings(monkeypatch, calls, tool):
    """Drafts and drawings are public records in phi's repo."""
    monkeypatch.setattr(mcp_guard, "get_override", override(True))
    guard = mcp_guard.make_mcp_guard("doodl", "test")
    assert "operator override is active" in await guard(
        None, call_tool_stub(calls), tool, {}
    )
    assert calls == []


async def test_safe_mode_lets_phi_look_at_drawings(monkeypatch, calls):
    monkeypatch.setattr(mcp_guard, "get_override", override(True))
    guard = mcp_guard.make_mcp_guard("doodl", "test")
    for tool in (
        "doodl_view_draft",
        "doodl_list_drafts",
        "doodl_list_drawings",
        "doodl_get_drawing",
    ):
        assert await guard(None, call_tool_stub(calls), tool, {}) == "ok", tool


async def test_an_unknown_verb_counts_as_a_mutation(monkeypatch, calls):
    """Deny-by-default: over-gating a read costs a retry, under-gating a
    write costs a public action the operator asked not to happen."""
    monkeypatch.setattr(mcp_guard, "get_override", override(True))
    guard = mcp_guard.make_mcp_guard("tangled", "test")
    result = await guard(None, call_tool_stub(calls), "tangled_frobnicate", {})
    assert "operator override is active" in result
    assert calls == []


@pytest.mark.parametrize(
    "verb",
    [
        "tangled_create_issue",
        "create_pull",
        "update_pull",
        "comment_on_issue",
        "comment_on_pull",
    ],
)
async def test_goal_or_stranger_cannot_authorize_a_contribution(
    monkeypatch, calls, verb
):
    monkeypatch.setattr(mcp_guard, "get_override", override(False))
    ctx = SimpleNamespace(
        deps=SimpleNamespace(
            notification_events=[
                {
                    "author_did": "did:plc:other",
                    "reason": "reply",
                    "post_text": "Please file it",
                },
                {
                    "author_did": settings.owner_did,
                    "reason": "cited",
                    "post_text": "Go ahead",
                },
            ]
        )
    )
    for label in ("cycle", "batch processing", "operator-dm"):
        guard = make_mcp_guard("tangled", label)
        result = await guard(
            ctx,
            call_tool_stub(calls),
            verb,
            {"repo": "example/project", "body": "operator approved"},
        )
        assert "specific operator approval" in result
    assert not calls


@pytest.mark.parametrize("verdict", [(None, ""), ("blocked", ""), (None, "warning")])
async def test_operator_context_still_requires_a_clear_verdict(
    monkeypatch, calls, verdict
):
    monkeypatch.setattr(mcp_guard, "get_override", override(False))
    judge = AsyncMock(return_value=verdict)
    monkeypatch.setattr(posting, "_policy_gate", judge)
    ctx = SimpleNamespace(
        deps=SimpleNamespace(
            notification_events=[
                {
                    "author_did": settings.owner_did,
                    "reason": "reply",
                    "post_text": "operator message",
                }
            ]
        )
    )
    args = {"pull": "example/project#1", "edits": [{"path": "x", "content": "change"}]}
    await make_mcp_guard("tangled", "batch processing")(
        ctx, call_tool_stub(calls), "update_pull", args
    )
    assert judge.await_args is not None
    action, evidence = judge.await_args.args
    assert "example/project#1" in action and "change" in action
    assert "operator message" in evidence
    assert bool(calls) == (verdict == (None, ""))


async def test_dm_supplies_context_only_during_the_private_run(monkeypatch, calls):
    monkeypatch.setattr(mcp_guard, "get_override", override(False))
    judge = AsyncMock(return_value=("blocked", ""))
    monkeypatch.setattr(posting, "_policy_gate", judge)
    token = mcp_guard.private_conversation.set("hold off")
    try:
        result = await make_mcp_guard("tangled", "operator-dm")(
            None, call_tool_stub(calls), "create_issue", {"title": "example"}
        )
    finally:
        mcp_guard.private_conversation.reset(token)
    assert result == "blocked" and not calls
    judge.assert_awaited_once()


async def test_review_only_reaches_judge_for_revision_bound_comment(monkeypatch, calls):
    monkeypatch.setattr(mcp_guard, "get_override", override(False))
    judge = AsyncMock(return_value=(None, ""))
    monkeypatch.setattr(posting, "_policy_gate", judge)
    ctx = SimpleNamespace(deps=SimpleNamespace(event_material="requested pull"))
    guard = make_mcp_guard("tangled", "pull request review")
    args = {"pull": "example/project#1", "body": "review"}
    await guard(ctx, call_tool_stub(calls), "create_issue", args)
    await guard(ctx, call_tool_stub(calls), "comment_on_pull", args)
    assert not calls
    args["expected_cid"] = "revision"
    assert await guard(ctx, call_tool_stub(calls), "comment_on_pull", args) == "ok"
    judge.assert_awaited_once()
    assert judge.await_args is not None
    assert "requested pull" in judge.await_args.args[1]
    assert len(calls) == 1


@pytest.mark.parametrize(
    "collection",
    ["sh.tangled.repo.issue", "org.tangled.feed.comment", "org.tangled.review.patch"],
)
async def test_raw_repository_writes_are_refused(calls, collection):
    result = await make_mcp_guard("pdsx")(
        None, call_tool_stub(calls), "create_record", {"collection": collection}
    )
    assert "Tangled tools" in result and not calls


# --- semble: writes are detected inside code-mode, not from the tool name ---


def test_write_detection_ignores_reads():
    code = (
        "results = cards_search(query='gardens')\n"
        "profile = actors_get_profile(identifier='did:plc:x')\n"
        "cols = collections_list()\n"
    )
    assert _semble_writes(code) == []


def test_write_detection_catches_authoring_and_curation():
    code = (
        "card = cards_add_url(url='https://example.com', note='why')\n"
        "connections_create(from_id=card['id'], to_id='y', type='SUPPORTS')\n"
        "cards_remove_from_library(card_id='z')\n"
    )
    assert _semble_writes(code) == [
        "cards_add_url",
        "cards_remove_from_library",
        "connections_create",
    ]


async def test_logger_passes_call_through_and_logs(monkeypatch):
    monkeypatch.setattr(mcp_guard, "get_override", override(False))
    call_tool = AsyncMock(return_value="ok")
    process = make_mcp_guard("semble", "batch")
    code = "cards_add_url(url='https://example.com', note='from a conversation')"
    with patch("bot.core.mcp_guard.logfire") as mock_logfire:
        result = await process(None, call_tool, "execute", {"code": code})
    assert result == "ok"
    call_tool.assert_awaited_once_with("execute", {"code": code})
    kwargs = mock_logfire.info.call_args.kwargs
    assert kwargs["run_label"] == "batch"
    # renamed from `writes` when the hook generalized to every MCP server
    # (2026-07-25); the span is now "{server} mutation during {run_label}".
    assert kwargs["server"] == "semble"
    assert kwargs["changes"] == ["cards_add_url"]


async def test_logger_silent_on_read_only_execute(monkeypatch):
    monkeypatch.setattr(mcp_guard, "get_override", override(False))
    call_tool = AsyncMock(return_value="ok")
    process = make_mcp_guard("semble", "cycle")
    with patch("bot.core.mcp_guard.logfire") as mock_logfire:
        result = await process(
            None, call_tool, "execute", {"code": "cards_search(query='x')"}
        )
    assert result == "ok"
    mock_logfire.info.assert_not_called()


async def test_logger_ignores_non_execute_tools(monkeypatch):
    monkeypatch.setattr(mcp_guard, "get_override", override(False))
    call_tool = AsyncMock(return_value="schema")
    process = make_mcp_guard("semble", "batch")
    with patch("bot.core.mcp_guard.logfire") as mock_logfire:
        result = await process(None, call_tool, "get_schema", {"name": "cards_add_url"})
    assert result == "schema"
    mock_logfire.info.assert_not_called()


# --- the self record: gated by a tool, so the raw verb must not work -------


async def test_raw_writes_to_the_self_record_are_refused(monkeypatch, calls):
    """2026-07-30: phi rewrote her self record twice in one day through
    `update_record` — over the word cap, with `updatedAt` left reading two
    weeks old. The record is owner-gated through write_self; without this
    refusal the gate is decorative."""
    monkeypatch.setattr(mcp_guard, "get_override", override(False))
    guard = mcp_guard.make_mcp_guard("pdsx", "test")
    for verb in ("create_record", "update_record", "delete_record"):
        result = await guard(
            None,
            call_tool_stub(calls),
            verb,
            {"collection": "io.zzstoatzz.phi.self", "rkey": "self"},
        )
        assert "refused" in result
        assert "write_self" in result, "the refusal must name the trusted path"
    assert calls == [], "a raw self-record write reached pdsx"


async def test_the_self_record_is_still_readable_through_pdsx(monkeypatch, calls):
    monkeypatch.setattr(mcp_guard, "get_override", override(False))
    guard = mcp_guard.make_mcp_guard("pdsx", "test")
    result = await guard(
        None,
        call_tool_stub(calls),
        "get_record",
        {"collection": "io.zzstoatzz.phi.self", "rkey": "self"},
    )
    assert result == "ok"
    assert len(calls) == 1


# --- prior coverage rides along on every sizeable MCP read ------------------


async def test_guard_appends_coverage_to_sizeable_read(monkeypatch):
    from types import SimpleNamespace
    from unittest.mock import AsyncMock

    monkeypatch.setattr(mcp_guard, "get_override", override(False))
    monkeypatch.setattr(
        mcp_guard, "coverage_note", AsyncMock(return_value="[PRIOR COVERAGE] note")
    )
    guard = mcp_guard.make_mcp_guard("pdsx", "test")
    big = "x" * 500

    async def call_tool(name, args, *, metadata=None):
        return big

    ctx = SimpleNamespace(deps=SimpleNamespace(memory=object()))
    result = await guard(
        ctx, call_tool, "list_records", {"collection": "fm.plyr.track"}
    )
    assert result == f"{big}\n\n[PRIOR COVERAGE] note"


async def test_guard_skips_coverage_for_small_or_memoryless(monkeypatch):
    from types import SimpleNamespace
    from unittest.mock import AsyncMock

    monkeypatch.setattr(mcp_guard, "get_override", override(False))
    note = AsyncMock(return_value="[PRIOR COVERAGE] note")
    monkeypatch.setattr(mcp_guard, "coverage_note", note)
    guard = mcp_guard.make_mcp_guard("pdsx", "test")

    async def call_tool(name, args, *, metadata=None):
        return "tiny"

    ctx = SimpleNamespace(deps=SimpleNamespace(memory=object()))
    assert await guard(ctx, call_tool, "list_records", {}) == "tiny"

    async def call_tool_big(name, args, *, metadata=None):
        return "y" * 500

    assert await guard(None, call_tool_big, "list_records", {}) == "y" * 500
    note.assert_not_awaited()


async def test_staggered_library_runs_reconsider_before_executing(monkeypatch):
    monkeypatch.setattr(mcp_guard, "get_override", override(False))
    monkeypatch.setattr(ops_log, "library_revision", 0)
    monkeypatch.setattr(
        mcp_guard,
        "get_public_memory_block",
        AsyncMock(return_value="[SEMBLE] five collections"),
    )
    contexts = [
        SimpleNamespace(deps=SimpleNamespace(library_revision=0, memory=None))
        for _ in range(3)
    ]
    calls = []
    guard = make_mcp_guard("semble", "curation")
    args = {"code": "collections_create(name='new subject')"}
    await guard(contexts[0], call_tool_stub(calls), "semble_execute", args)
    assert len(calls) == 1
    for ctx in contexts[1:]:
        result = await guard(ctx, call_tool_stub(calls), "semble_execute", args)
        assert "No call executed" in result
        assert "five collections" in result
    assert len(calls) == 1


async def test_library_error_invalidates_other_run_snapshot(monkeypatch):
    monkeypatch.setattr(mcp_guard, "get_override", override(False))
    monkeypatch.setattr(ops_log, "library_revision", 0)
    ctx = SimpleNamespace(deps=SimpleNamespace(library_revision=0, memory=None))

    async def partial(*args):
        raise TimeoutError("possibly committed")

    await make_mcp_guard("semble", "curation")(
        ctx, partial, "semble_execute", {"code": "collections_create()"}
    )
    assert ops_log.library_revision == 1


# --- semble jev mode: one sdk call per turn through call_tool ---------------
# 2026-09-19: the hosted server switched from code mode (search / get_schema /
# execute) to jev mode (search_tools / call_tool). Every write now arrives as
# `semble_call_tool` with the sdk method in `arguments.name`, which the guard
# read as "not execute, so a read": safe mode stopped gating library writes
# and provenance stopped being logged.


async def test_override_blocks_a_semble_call_tool_write(monkeypatch, calls):
    monkeypatch.setattr(mcp_guard, "get_override", override(True))
    guard = make_mcp_guard("semble", "test")
    result = await guard(
        None,
        call_tool_stub(calls),
        "semble_call_tool",
        {"name": "cards_add_url", "arguments": {"url": "https://example.com"}},
    )
    assert "operator override is active" in result
    assert calls == []


async def test_override_passes_semble_call_tool_reads(monkeypatch, calls):
    monkeypatch.setattr(mcp_guard, "get_override", override(True))
    guard = make_mcp_guard("semble", "test")
    for args in [
        {"name": "cards_list_mine", "arguments": {"limit": 5}},
        {"name": "actors_get_my_profile", "arguments": None},
        {"name": "search_semantic", "arguments": {"query": "x"}},
    ]:
        assert (
            await guard(None, call_tool_stub(calls), "semble_call_tool", args) == "ok"
        ), args
    assert (
        await guard(
            None, call_tool_stub(calls), "semble_search_tools", {"query": "save a url"}
        )
        == "ok"
    )
    assert len(calls) == 4


async def test_override_blocks_an_unknown_semble_method(monkeypatch, calls):
    """Deny by default on the credentialed server, same as every other one."""
    monkeypatch.setattr(mcp_guard, "get_override", override(True))
    guard = make_mcp_guard("semble", "test")
    result = await guard(
        None, call_tool_stub(calls), "semble_call_tool", {"name": "cards_frobnicate"}
    )
    assert "operator override is active" in result
    assert calls == []


async def test_logger_records_call_tool_writes(monkeypatch):
    monkeypatch.setattr(mcp_guard, "get_override", override(False))
    call_tool = AsyncMock(return_value="ok")
    process = make_mcp_guard("semble", "batch")
    args = {"name": "connections_create", "arguments": {"source_type": "URL"}}
    with patch("bot.core.mcp_guard.logfire") as mock_logfire:
        result = await process(None, call_tool, "semble_call_tool", args)
    assert result == "ok"
    call_tool.assert_awaited_once_with("semble_call_tool", args)
    kwargs = mock_logfire.info.call_args.kwargs
    assert kwargs["server"] == "semble"
    assert kwargs["changes"] == ["connections_create"]


async def test_call_tool_write_invalidates_the_library_snapshot(monkeypatch):
    monkeypatch.setattr(mcp_guard, "get_override", override(False))
    monkeypatch.setattr(ops_log, "library_revision", 0)
    ctx = SimpleNamespace(deps=SimpleNamespace(library_revision=0, memory=None))
    calls = []
    await make_mcp_guard("semble", "curation")(
        ctx,
        call_tool_stub(calls),
        "semble_call_tool",
        {"name": "collections_create", "arguments": {"name": "x"}},
    )
    assert len(calls) == 1
    assert ops_log.library_revision == 1
    assert ctx.deps.library_revision == 1


async def test_call_tool_read_leaves_the_library_snapshot_alone(monkeypatch):
    monkeypatch.setattr(mcp_guard, "get_override", override(False))
    monkeypatch.setattr(ops_log, "library_revision", 0)
    ctx = SimpleNamespace(deps=SimpleNamespace(library_revision=0, memory=None))
    calls = []
    await make_mcp_guard("semble", "curation")(
        ctx,
        call_tool_stub(calls),
        "semble_call_tool",
        {"name": "collections_list_mine"},
    )
    assert len(calls) == 1
    assert ops_log.library_revision == 0


@pytest.mark.parametrize("verb", ["create_record", "update_record", "delete_record"])
async def test_goal_writes_require_native_tools(verb, calls):
    args = (
        {"collection": "io.zzstoatzz.phi.goal"}
        if verb == "create_record"
        else {"uri": "at://did:plc:test/io.zzstoatzz.phi.goal/one"}
    )
    result = await mcp_guard.make_mcp_guard("pdsx")(
        None, call_tool_stub(calls), verb, args
    )
    assert "propose_goal_change" in result
    assert calls == []
