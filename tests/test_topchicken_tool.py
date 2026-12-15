"""Regression tests for the Top Chicken market tools.

check_top_chicken renders round/wallet/season sections (bisk advice relayed as
garnish); place_chicken_trade reads /api/market and writes an order
record to phi's own repo. We stub HTTP + the bot client so nothing hits the
network.
"""

import math
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest

from bot.agent import PhiAgent
from bot.tools import topchicken


async def test_market_counts_keep_post_identity_across_board_movers_and_tail():
    contenders = [
        {
            "did": f"did:plc:player{i}",
            "handle": f"player{i}.test",
            "post_uri": f"at://did:plc:player{i}/app.bsky.feed.post/source{i}",
            "likes": 100 + i,
            "p": 1 - i / 20,
            "velocity": 2 if i == 12 else 0,
        }
        for i in range(15)
    ]
    contenders[-1].pop("post_uri")
    with patch.object(
        topchicken,
        "_get_json",
        AsyncMock(
            side_effect=[{"round": {"contenders": contenders}}, {"board": contenders}]
        ),
    ):
        rendered = "\n".join(await topchicken._market_section(None))
    assert "movers outside the leaders" in rendered
    assert "tail (2 with likes)" in rendered
    for c in contenders[:-1]:
        assert f"@{c['handle']} [post: {c['post_uri']}] {c['likes']}L" in rendered
    assert "@player14.test [post: URI unavailable] 114L" in rendered


class _Recorder:
    """Captures the registered tool fns by name so we can call them directly."""

    def __init__(self):
        self.fns = {}

    def tool(self, *, defer_loading):
        return self.register

    def register(self, fn):
        self.fns[fn.__name__] = fn
        return fn


def _register():
    rec = _Recorder()
    topchicken.register(rec)
    return rec.fns


def _mock_client(json_payload=None, raise_exc=None):
    """A stand-in async client whose .get returns a response (or raises)."""
    resp = MagicMock()
    resp.raise_for_status = MagicMock()
    resp.json = MagicMock(return_value=json_payload or {})
    client = MagicMock()
    if raise_exc is not None:
        client.get = AsyncMock(side_effect=raise_exc)
    else:
        client.get = AsyncMock(return_value=resp)
    ctx = MagicMock()
    ctx.__aenter__ = AsyncMock(return_value=client)
    ctx.__aexit__ = AsyncMock(return_value=False)
    return ctx, client


OPEN_MARKET = {
    "round": {
        "id": "2026-07-02",
        "status": "open",
        "contenders": [
            {
                "did": "did:plc:goose",
                "handle": "goose.art",
                "likes": 246,
                "p": 0.34,
                "ask_subc": 3468,
                "bid_subc": 3332,
            }
        ],
    }
}


def _patch_get_json(responses):
    """Patch _get_json to answer by URL (market vs bisk recommend)."""

    async def fake(url, params=None):
        result = responses[url]
        if isinstance(result, Exception):
            raise result
        return result

    return patch("bot.tools.topchicken._get_json", side_effect=fake)


def _stub_sections(*names):
    """Patch away the sections not under test (they hit auth + network)."""
    from contextlib import ExitStack

    stack = ExitStack()
    for n in names:
        stack.enter_context(
            patch(f"bot.tools.topchicken.{n}", AsyncMock(return_value=[]))
        )
    return stack


async def test_board_comes_from_the_market_with_bisk_advice_as_garnish():
    fn = _register()["check_top_chicken"]
    rec = {
        "advice": ["Mind the 2% spread."],
        "board": [{"handle": "goose.art", "likes": 246, "ask_c": 34.7}],
    }
    with (
        _patch_get_json(
            {topchicken.MARKET_URL: OPEN_MARKET, topchicken.RECOMMEND_URL: rec}
        ),
        _stub_sections("_portfolio_section", "_season_section"),
    ):
        out = await fn(SimpleNamespace(), handle="@zzstoatzz.io")

    assert "round 2026-07-02 · open · 1 contenders" in out
    assert (
        "@goose.art [post: URI unavailable] 246L (v=0.0/hr, p=0.34, ask 34.7¢)" in out
    )
    assert "Mind the 2% spread" in out


async def test_stale_bisk_advice_is_dropped_when_market_has_contenders():
    """Regression: bisk's tracker desynced (empty board, '0 contenders' advice)
    while the real market had 129 contenders; phi relayed the fiction verbatim."""
    fn = _register()["check_top_chicken"]
    rec = {"advice": ["Wide open with 0 contenders."], "board": []}
    with (
        _patch_get_json(
            {topchicken.MARKET_URL: OPEN_MARKET, topchicken.RECOMMEND_URL: rec}
        ),
        _stub_sections("_portfolio_section", "_season_section"),
    ):
        out = await fn(SimpleNamespace())

    assert "0 contenders" not in out
    assert "@goose.art" in out


async def test_market_unreachable_is_handled_gracefully():
    fn = _register()["check_top_chicken"]
    with (
        _patch_get_json({topchicken.MARKET_URL: httpx.ConnectError("boom")}),
        _stub_sections("_portfolio_section", "_season_section"),
    ):
        out = await fn(SimpleNamespace())
    assert "unreachable" in out.lower()


async def test_bisk_unreachable_still_returns_the_board():
    fn = _register()["check_top_chicken"]
    with (
        _patch_get_json(
            {
                topchicken.MARKET_URL: OPEN_MARKET,
                topchicken.RECOMMEND_URL: httpx.ConnectError("pi is down"),
            }
        ),
        _stub_sections("_portfolio_section", "_season_section"),
    ):
        out = await fn(SimpleNamespace())
    assert "@goose.art" in out


def _mock_bot_client():
    bc = MagicMock()
    bc.authenticate = AsyncMock()
    bc.client.me.did = "did:plc:phi"
    return bc


async def test_trade_refuses_when_round_not_open():
    fn = _register()["place_chicken_trade"]
    market = {"round": {"id": "2026-07-02", "status": "locked", "contenders": []}}
    ctx_mgr, _ = _mock_client(market)
    with (
        patch("bot.tools.topchicken.httpx.AsyncClient", return_value=ctx_mgr),
        patch(
            "bot.tools.topchicken.get_override",
            AsyncMock(return_value={"active": False, "message": ""}),
        ),
    ):
        out = await fn(SimpleNamespace(), contender="goose.art", side="buy", shares=5)
    assert "locked" in out
    assert "only accepted while a round is open" in out


async def test_trade_refuses_unknown_contender():
    fn = _register()["place_chicken_trade"]
    ctx_mgr, _ = _mock_client(OPEN_MARKET)
    with (
        patch("bot.tools.topchicken.httpx.AsyncClient", return_value=ctx_mgr),
        patch(
            "bot.tools.topchicken.get_override",
            AsyncMock(return_value={"active": False, "message": ""}),
        ),
    ):
        out = await fn(
            SimpleNamespace(), contender="@nobody.example", side="buy", shares=5
        )
    assert "isn't a contender" in out
    assert "@goose.art" in out


QUOTE_URL_GOOSE = topchicken.QUOTE_URL.format(round="2026-07-02", did="did:plc:goose")
TRADER_URL_PHI = topchicken.TRADER_URL.format(did="did:plc:phi")


def _trade_patches(bc, quote, trader=None):
    from contextlib import ExitStack

    stack = ExitStack()
    stack.enter_context(
        _patch_get_json(
            {
                topchicken.MARKET_URL: OPEN_MARKET,
                QUOTE_URL_GOOSE: quote,
                TRADER_URL_PHI: trader
                or {"balance_subc": topchicken.STARTING_BALANCE_SUBC, "trades": []},
            }
        )
    )
    stack.enter_context(patch("bot.tools.topchicken.bot_client", bc))
    stack.enter_context(
        patch(
            "bot.tools.topchicken.get_override",
            AsyncMock(return_value={"active": False, "message": ""}),
        )
    )
    stack.enter_context(patch("bot.tools.topchicken.asyncio.sleep", AsyncMock()))
    return stack


async def test_buy_cap_comes_from_the_quoted_ladder_walk_not_the_top_rung():
    """Regression: caps were shares x ask_subc x 1.02 (top rung only), which
    under-caps any order with real slippage — the market rejects those whole.
    phi's 08-04/08-05/08-06 buys all bounced this way, silently."""
    fn = _register()["place_chicken_trade"]
    bc = _mock_bot_client()
    quote = {
        "shares": 25,
        "total_subc": 95_000,  # ladder walk: pricier than 25 x 3468 = 86,700
        "avg_price_subc": 3800,
        "slippage_pct": 9.6,
        "filled_fully": True,
    }
    with _trade_patches(bc, quote):
        out = await fn(SimpleNamespace(), contender="@goose.art", side="buy", shares=25)

    data = bc.client.com.atproto.repo.create_record.call_args.kwargs["data"]
    assert data["repo"] == "did:plc:phi"
    assert data["collection"] == "wtf.cee.topchicken.order"
    record = data["record"]
    assert record["round"] == "2026-07-02"
    assert record["contender"] == "did:plc:goose"
    assert record["side"] == "buy"
    assert record["shares"] == 25
    assert record["capSubc"] == math.ceil(95_000 * 1.02)
    assert record["capSubc"] > math.ceil(25 * 3468 * 1.02)
    assert "order placed" in out
    assert "slippage 9.6%" in out


async def test_sell_cap_is_a_floor_on_quoted_proceeds():
    fn = _register()["place_chicken_trade"]
    bc = _mock_bot_client()
    quote = {
        "shares": 10,
        "total_subc": 31_000,
        "avg_price_subc": 3100,
        "slippage_pct": 4.1,
        "filled_fully": True,
    }
    with _trade_patches(bc, quote):
        await fn(SimpleNamespace(), contender="did:plc:goose", side="sell", shares=10)

    record = bc.client.com.atproto.repo.create_record.call_args.kwargs["data"]["record"]
    assert record["side"] == "sell"
    assert record["capSubc"] == math.floor(31_000 * 0.98)


async def test_no_order_is_written_when_the_quote_is_unreachable():
    fn = _register()["place_chicken_trade"]
    bc = _mock_bot_client()
    with _trade_patches(bc, httpx.ConnectError("quote down")):
        out = await fn(SimpleNamespace(), contender="@goose.art", side="buy", shares=25)
    assert "not placing the order blind" in out
    bc.client.com.atproto.repo.create_record.assert_not_called()


async def test_partial_liquidity_refuses_and_says_size_down():
    fn = _register()["place_chicken_trade"]
    bc = _mock_bot_client()
    quote = {
        "shares": 9000,
        "total_subc": 1,
        "avg_price_subc": 1,
        "slippage_pct": 0,
        "filled_fully": False,
    }
    with _trade_patches(bc, quote):
        out = await fn(
            SimpleNamespace(), contender="@goose.art", side="buy", shares=9000
        )
    assert "size down" in out
    bc.client.com.atproto.repo.create_record.assert_not_called()


async def test_fill_confirmed_only_when_the_trade_lands_in_the_ledger():
    """Regression: on 08-04 and 08-05 the market's ingester silently dropped
    phi's orders; the tool still said "fill confirmed" because it only checked
    that /api/trader responded, not that the trade appeared."""
    import time

    fn = _register()["place_chicken_trade"]
    bc = _mock_bot_client()
    trader_no_fill = {"balance_subc": 9_207_721, "trades": []}
    trader_filled = {
        "balance_subc": 9_100_000,
        "trades": [
            {
                "ts": time.time(),
                "round_id": "2026-07-02",
                "contender_did": "did:plc:goose",
                "side": "buy",
                "shares": 25,
            }
        ],
    }

    quote = {
        "shares": 25,
        "total_subc": 88_000,
        "avg_price_subc": 3520,
        "slippage_pct": 1.5,
        "filled_fully": True,
    }
    for trader, expect_confirmed in [(trader_no_fill, False), (trader_filled, True)]:
        with _trade_patches(bc, quote, trader=trader):
            out = await fn(
                SimpleNamespace(), contender="@goose.art", side="buy", shares=25
            )
        assert ("fill confirmed" in out) is expect_confirmed
        if not expect_confirmed:
            assert "no matching" in out
            assert "do NOT re-trade" in out


GOOSE_QUOTE = {
    "shares": 100,
    "total_subc": 400_000,
    "avg_price_subc": 4000,
    "slippage_pct": 2.0,
    "filled_fully": True,
}


async def test_buy_that_could_take_cash_below_the_ruin_floor_is_refused():
    """Regression: the $500 ruin floor lived only in the docstring; nothing in
    place_chicken_trade read the balance before writing the order."""
    fn = _register()["place_chicken_trade"]
    bc = _mock_bot_client()
    trader = {"balance_subc": 5_300_000, "trades": []}
    with _trade_patches(bc, GOOSE_QUOTE, trader=trader):
        out = await fn(
            SimpleNamespace(), contender="@goose.art", side="buy", shares=100
        )
    assert "ruin floor" in out
    assert "$30.00" in out
    bc.client.com.atproto.repo.create_record.assert_not_called()


async def test_buy_that_leaves_cash_at_the_floor_goes_through():
    fn = _register()["place_chicken_trade"]
    bc = _mock_bot_client()
    cap = math.ceil(GOOSE_QUOTE["total_subc"] * 1.02)
    trader = {"balance_subc": topchicken.RUIN_FLOOR_SUBC + cap, "trades": []}
    with _trade_patches(bc, GOOSE_QUOTE, trader=trader):
        out = await fn(
            SimpleNamespace(), contender="@goose.art", side="buy", shares=100
        )
    assert "order placed" in out
    bc.client.com.atproto.repo.create_record.assert_called_once()


async def test_sell_below_the_floor_is_still_allowed():
    fn = _register()["place_chicken_trade"]
    bc = _mock_bot_client()
    trader = {"balance_subc": 1_000_000, "trades": []}
    with _trade_patches(bc, GOOSE_QUOTE, trader=trader):
        out = await fn(
            SimpleNamespace(), contender="@goose.art", side="sell", shares=100
        )
    assert "order placed" in out


async def test_buy_is_refused_when_the_wallet_cannot_be_read():
    fn = _register()["place_chicken_trade"]
    bc = _mock_bot_client()
    with _trade_patches(bc, GOOSE_QUOTE, trader=httpx.ConnectError("down")):
        out = await fn(
            SimpleNamespace(), contender="@goose.art", side="buy", shares=100
        )
    assert "ruin floor can't be checked" in out
    bc.client.com.atproto.repo.create_record.assert_not_called()


async def test_first_buy_without_a_wallet_uses_the_starting_balance():
    fn = _register()["place_chicken_trade"]
    bc = _mock_bot_client()
    missing = httpx.HTTPStatusError(
        "404",
        request=httpx.Request("GET", TRADER_URL_PHI),
        response=httpx.Response(404),
    )
    with _trade_patches(bc, GOOSE_QUOTE, trader=missing):
        out = await fn(
            SimpleNamespace(), contender="@goose.art", side="buy", shares=100
        )
    assert "order placed" in out
    bc.client.com.atproto.repo.create_record.assert_called_once()


async def test_trade_refuses_under_operator_override():
    fn = _register()["place_chicken_trade"]
    bc = _mock_bot_client()
    override = {"active": True, "message": "paused for maintenance"}
    with (
        patch("bot.tools.topchicken.bot_client", bc),
        patch("bot.tools.topchicken.get_override", AsyncMock(return_value=override)),
    ):
        out = await fn(SimpleNamespace(), contender="goose.art", side="buy", shares=5)
    assert "paused for maintenance" in out
    bc.client.com.atproto.repo.create_record.assert_not_called()


async def test_update_strategy_writes_doctrine_record():
    fn = _register()["update_chicken_strategy"]
    bc = _mock_bot_client()
    with (
        patch("bot.tools.topchicken.bot_client", bc),
        patch(
            "bot.tools.topchicken.get_override",
            AsyncMock(return_value={"active": False, "message": ""}),
        ),
    ):
        out = await fn(
            SimpleNamespace(),
            rule_id="rule-test",
            summary="compound early",
            applies_when="season opening",
            body="compound early, variance late",
        )

    data = bc.client.com.atproto.repo.put_record.call_args.kwargs["data"]
    assert data["repo"] == "did:plc:phi"
    assert data["collection"] == "io.zzstoatzz.phi.strategy"
    assert data["rkey"] == "rule-test"
    assert data["record"]["body"] == "compound early, variance late"
    assert "updated" in out


async def test_leaderboard_does_not_inject_full_doctrine():
    fn = _register()["check_top_chicken"]
    board = {
        "season_info": {
            "num": 11,
            "day": 7,
            "total_days": 7,
            "end_round": "2026-09-06",
            "ends_at": 1788786000,
            "settling": False,
        },
        "leaders": [
            {"did": "did:plc:rival", "handle": "rival.example", "pnl_subc": 100_000},
            {"did": "did:plc:phi", "handle": "phi.example", "pnl_subc": 50_000},
        ],
    }
    bc = _mock_bot_client()
    trader = {"positions": [], "balance_subc": 0}
    with (
        _patch_get_json(
            {
                topchicken.LEADERBOARD_URL: board,
                topchicken.TRADER_URL.format(did="did:plc:rival"): trader,
            }
        ),
        patch("bot.tools.topchicken.bot_client", bc),
        _stub_sections("_market_section", "_portfolio_section"),
    ):
        out = await fn(SimpleNamespace())
    assert "current strategy doctrine" not in out
    assert "Heuristic selection unavailable" in out
    assert "season scheduled end: 2026-09-07 13:00 UTC" in out
    assert "leaderboard settling: false" in out
    assert "← you" in out


async def test_backtest_runs_on_stored_history_when_the_sync_fails(
    tmp_path, monkeypatch
):
    from bot.core import chicken_backtest, chicken_history

    db = tmp_path / "history.sqlite3"
    conn = chicken_history.connect(db)
    ws = 1_795_132_800
    with conn:
        conn.execute(
            "INSERT INTO rounds VALUES (?, ?, ?, ?, ?)",
            ("2026-11-20", "settled", ws, ws + 30 * 3600, "did:a"),
        )
        conn.execute(
            "INSERT INTO charts VALUES (?, ?, ?, ?, ?)",
            (
                "2026-11-20",
                "did:a",
                "a.test",
                300,
                chicken_history._pack([[ws + 7 * 3600, 0.02, 40, 10.0]]),
            ),
        )
    conn.close()
    monkeypatch.setattr(chicken_history, "DB_PATH", db)
    monkeypatch.setattr(
        chicken_history, "sync", AsyncMock(side_effect=httpx.ConnectError("down"))
    )

    fn = _register()["backtest_chicken_policy"]
    out = await fn(
        SimpleNamespace(),
        policy=chicken_backtest.Policy(start_hour=8, end_hour=9),
        holdout=10,
    )
    assert out.startswith("holdout (from 2026-11-20): 1 rounds, traded 1")
    assert "couldn't fetch newly settled rounds" in out


@pytest.mark.parametrize(
    "method", ["process_chicken_scout", "process_chicken_precheck"]
)
@pytest.mark.parametrize("round_", [None, {"status": "locked"}, {"status": "settled"}])
async def test_idle_schedule_only_reads_market_and_wallet(method, round_, monkeypatch):
    market = topchicken.MARKET_URL
    wallet = topchicken.TRADER_URL.format(did="did:plc:phi")
    agent = PhiAgent.__new__(PhiAgent)
    run = AsyncMock()
    monkeypatch.setattr(agent, "_run_scheduled", run)
    monkeypatch.setattr(topchicken, "bot_client", _mock_bot_client())
    with _patch_get_json({market: {"round": round_}, wallet: {"positions": []}}) as get:
        summary = await getattr(agent, method)()
    assert summary == "No tradable round and no open positions."
    assert sorted(c.args[0] for c in get.await_args_list) == sorted([market, wallet])
    run.assert_not_awaited()


@pytest.mark.parametrize(
    "market,wallet",
    [
        (OPEN_MARKET, {"positions": []}),
        ({"round": None}, {"positions": [{"shares": 1}]}),
        ({}, {"positions": []}),
        ({"round": None}, {}),
        (httpx.ConnectError("offline"), {"positions": []}),
        ({"round": None}, httpx.ConnectError("offline")),
    ],
)
async def test_schedule_uses_market_and_wallet_reads_in_full_review(
    market, wallet, monkeypatch
):
    wallet_url = topchicken.TRADER_URL.format(did="did:plc:phi")
    monkeypatch.setattr(topchicken, "bot_client", _mock_bot_client())
    monkeypatch.setattr(topchicken.settings, "typesafe_api_key", None)
    with _patch_get_json(
        {
            topchicken.MARKET_URL: market,
            wallet_url: wallet,
            topchicken.RECOMMEND_URL: {},
            topchicken.LEADERBOARD_URL: {},
        }
    ) as get:
        report = await topchicken.chicken_report(scheduled=True)
    assert report and "[SEASON]" in report
    urls = [c.args[0] for c in get.await_args_list]
    assert urls.count(topchicken.MARKET_URL) == urls.count(wallet_url) == 1
