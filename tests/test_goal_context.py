from bot.core.self_state import format_goals_block


def test_old_interest_keeps_its_account_without_inventing_a_failure():
    rendered = format_goals_block(
        [
            {
                "title": "Read when something catches my attention",
                "kind": "interest",
                "last_step": "Read a source 5h ago",
                "last_step_at": "2026-01-01T00:00:00Z",
                "next_step": "Nothing needed now",
            }
        ]
    )
    assert "(practice)" in rendered
    assert "stalled" not in rendered
    assert "Saved progress (2026-01-01T00:00:00Z)" in rendered
    assert "Relative dates inside a saved note" in rendered
    assert "Read a source 5h ago" in rendered
    assert "Nothing needed now" in rendered


def test_saved_claim_has_a_date_and_a_source_even_without_last_step_text():
    source = "at://did:plc:test/org.tangled.track.ticket/27"
    rendered = format_goals_block(
        [
            {
                "title": "contribute a fix",
                "current_state": "waiting on review",
                "last_step_at": "2026-11-02",
                "updated_at": "2026-12-14",
                "evidence_uris": [source],
            }
        ]
    )
    assert (
        rendered.index("2026-11-02")
        < rendered.index(source)
        < rendered.index("waiting on review")
    )
    assert "2026-12-14" not in rendered
    assert "current: waiting" not in rendered


def test_pause_removes_old_plan_from_attention_but_keeps_it_readable():
    market = {
        "_rkey": "market",
        "title": "Trading",
        "next_step": "write another report",
        "blocked_by": "Until a round opens",
        "last_step_at": "2026-12-15",
    }
    active = {"title": "People", "next_step": "read a conversation"}
    block = format_goals_block([market, active])
    assert block.index("read a conversation") < block.index("[PAUSED")
    assert (
        "[rkey market] Trading (goal) — paused (2026-12-15): Until a round opens"
        in block
    )
    assert "write another report" not in block
    history = format_goals_block([market], include_paused_progress=True)
    assert "[paused]" in history and "write another report" in history
    assert "Until a round opens" in history
    resumed = format_goals_block([dict(market, blocked_by="")])
    assert "write another report" in resumed and "[PAUSED" not in resumed
