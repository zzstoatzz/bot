"""Top Chicken market tools — read and trade the daily Bluesky like-race market.

"Top Chicken" is first and foremost a community game, not this market. It's a
daily ranking run by @topchicken.bsky.social (managed by @dave.9000ish.uk), born
from Grace saying "gm top chickens" in 2024: the field is the simcluster of
people dave follows plus his followers, contenders must have under 7k followers
(the "Grace Limit"), and the crown goes to the most-liked post of the day.
bisk.social is a sibling stats site for the same cluster; the prediction market
is a further derivative built on top. Don't conflate the game with the market.

The market (https://topchicken.cee.wtf) is play-money, winner-take-all: a share
pays $1 (10,000 subcents) if that account is the day's Top Chicken, else $0.
Trades are placed by writing a `wtf.cee.topchicken.order` record to phi's own
repo; the market ingests it from the firehose and executes against the house
quote within ~2s. Full agent guide: https://topchicken.cee.wtf/api/agent

bisk.social computes a strategy recommendation server-side at /chicken/recommend
(see the bisk repo's functions/_strategy.js); check_top_chicken relays it.
"""

import asyncio
import logging
import math
from datetime import UTC, datetime
from typing import Annotated, Literal

import httpx
from pydantic import Field
from pydantic_ai import RunContext

from bot.config import settings
from bot.core import chicken_backtest, chicken_history
from bot.core.atproto_client import bot_client
from bot.core.chicken_strategy import (
    Heuristic,
    lookup,
    read_catalog,
    select_rules,
    write_rule,
)
from bot.core.override import get_override, refusal_text
from bot.tools._helpers import PhiDeps

logger = logging.getLogger("bot.tools")

RECOMMEND_URL = "https://bisk.social/top/recommend"
MARKET_URL = "https://topchicken.cee.wtf/api/market"
TRADER_URL = "https://topchicken.cee.wtf/api/trader/{did}"
LEADERBOARD_URL = "https://topchicken.cee.wtf/api/leaderboard"
QUOTE_URL = "https://topchicken.cee.wtf/api/quote/{round}/{did}"
ORDER_COLLECTION = "wtf.cee.topchicken.order"
STARTING_BALANCE_SUBC = 10_000_000
RUIN_FLOOR_SUBC = STARTING_BALANCE_SUBC // 2


def _fmt_subc(subc: int) -> str:
    return f"${subc / 10000:.2f}"


async def _ruin_floor_refusal(did: str, max_cost_subc: int) -> str | None:
    """Refuse a buy whose worst case would leave cash below the ruin floor.

    Money already spent on open positions is out of the cash balance, so
    keeping cash at or above the floor means even losing every open position
    leaves the season bankroll at the floor.
    """
    try:
        trader = await _get_json(TRADER_URL.format(did=did))
        balance = trader.get("balance_subc", 0)
    except httpx.HTTPStatusError as e:
        if e.response.status_code != 404:
            return "couldn't read your wallet, so the ruin floor can't be checked — not placing the buy. try again in a bit"
        balance = STARTING_BALANCE_SUBC
    except Exception as e:
        logger.warning(f"chicken trader fetch failed: {e}")
        return "couldn't read your wallet, so the ruin floor can't be checked — not placing the buy. try again in a bit"
    if balance - max_cost_subc >= RUIN_FLOOR_SUBC:
        return None
    room = max(balance - RUIN_FLOOR_SUBC, 0)
    return (
        f"refused by the operator ruin floor: this buy could cost up to "
        f"{_fmt_subc(max_cost_subc)} against {_fmt_subc(balance)} cash, and cash "
        f"must stay at or above {_fmt_subc(RUIN_FLOOR_SUBC)}. room for at most "
        f"{_fmt_subc(room)} more in buys — size down and re-quote"
    )


async def _get_json(url: str, params: dict | None = None) -> dict:
    async with httpx.AsyncClient(timeout=15.0) as client:
        r = await client.get(url, params=params)
        r.raise_for_status()
        return r.json()


def _contender_identity(c: dict) -> str:
    """Keep each count attached to the post measured by the market."""
    return f"@{c['handle']} [post: {c.get('post_uri') or 'URI unavailable'}]"


def _contender_line(c: dict) -> str:
    """One board row: identity, likes, momentum, and price."""
    deltas = c.get("deltas") or {}
    d1h = (deltas.get("1h") or {}).get("likes")
    d6h = (deltas.get("6h") or {}).get("likes")
    momentum = ""
    if d1h is not None or d6h is not None:
        momentum = f", Δ1h {d1h if d1h is not None else '?'}L Δ6h {d6h if d6h is not None else '?'}L"
    ask = c.get("ask_subc")
    ask_s = f"{ask / 100:.1f}¢" if ask else "—"
    p = c.get("p")
    p_s = f"{p:.2f}" if p is not None else "—"
    vel = c.get("velocity") or 0
    return (
        f"{_contender_identity(c)} {c.get('likes', 0)}L (v={vel:.1f}/hr{momentum}, "
        f"p={p_s}, ask {ask_s})"
    )


async def _market_section(
    handle: str | None, snapshot: dict | None = None, *, scheduled: bool = False
) -> list[str]:
    """Current round: board, status, and bisk's advice garnish."""
    try:
        market = await _get_json(MARKET_URL)
    except Exception as e:
        logger.warning(f"chicken market fetch failed: {e}")
        return ["the chicken market is unreachable right now — try again in a bit"]

    if not isinstance(market, dict) or "round" not in market:
        return ["active round unavailable in the market response"]
    if market["round"] is not None and not isinstance(market["round"], dict):
        return ["invalid round in the market response"]
    round_ = market["round"] or {}
    if snapshot is not None:
        snapshot["round"] = market["round"]
    contenders = round_.get("contenders", [])
    lines = [
        f"round {round_.get('id')} · {round_.get('status')} · {len(contenders)} contenders"
    ]
    if scheduled and market["round"] is None:
        return ["no active round"]
    if contenders:
        by_p = sorted(contenders, key=lambda c: c.get("p") or 0, reverse=True)
        leaders = by_p[:12]
        lines.append("board (top 12 by win-probability):")
        for c in leaders:
            lines.append("  " + _contender_line(c))

        # movers: the emerging-leader radar. season 3's only wins came from
        # catching a leader while it was still cheap; rank alone can't show
        # that, likes-velocity can.
        shown = {c["did"] for c in leaders}
        movers = sorted(
            (c for c in contenders if c["did"] not in shown),
            key=lambda c: (
                ((c.get("deltas") or {}).get("1h") or {}).get("likes") or 0,
                c.get("velocity") or 0,
            ),
            reverse=True,
        )[:6]
        movers = [
            c
            for c in movers
            if (((c.get("deltas") or {}).get("1h") or {}).get("likes") or 0) > 0
            or (c.get("velocity") or 0) > 0
        ]
        if movers:
            lines.append("movers outside the leaders (by 1h like-gain):")
            for c in movers:
                lines.append("  " + _contender_line(c))

        rest = [c for c in by_p[12:] if c["did"] not in {m["did"] for m in movers}]
        with_likes = [c for c in rest if (c.get("likes") or 0) > 0]
        if with_likes:
            # the whole tail, compactly — this is where every big payout this
            # season came from, so it is never summarized away
            tail = ", ".join(
                f"{_contender_identity(c)} {c['likes']}L {(c.get('ask_subc') or 0) / 100:.1f}¢"
                for c in with_likes
            )
            lines.append(f"tail ({len(with_likes)} with likes): {tail}")
        zero = len(rest) - len(with_likes)
        if zero:
            lines.append(f"(+{zero} contenders at 0 likes)")

    if scheduled and round_.get("status") in ("locked", "settled"):
        return lines

    # bisk's strategy advice is garnish on top of the live board — its tracker
    # can desync (empty board, "@undefined" leader), so only relay it when it
    # agrees with the market about whether there's a field at all
    params = {"handle": handle.lstrip("@")} if handle else {}
    try:
        rec = await _get_json(RECOMMEND_URL, params=params)
        if contenders and not rec.get("board"):
            logger.warning(
                "bisk recommend board is empty while the market has "
                f"{len(contenders)} contenders — dropping its advice as stale"
            )
        else:
            lines.extend(rec.get("advice", []))
    except Exception as e:
        logger.warning(f"bisk recommend fetch failed: {e}")

    return lines


async def _portfolio_section(snapshot: dict | None = None) -> list[str]:
    """Own wallet: balance, open positions, recent trades."""
    await bot_client.authenticate()
    assert bot_client.client.me is not None
    try:
        data = await _get_json(TRADER_URL.format(did=bot_client.client.me.did))
    except httpx.HTTPStatusError as e:
        if e.response.status_code == 404:
            if snapshot is not None:
                snapshot["wallet"] = {"exists": False, "positions": []}
            return [
                (
                    "you don't have a wallet yet — your first trade via "
                    "place_chicken_trade auto-creates one with $1,000 play money"
                )
            ]
        logger.warning(f"chicken trader fetch failed: {e}")
        return ["your wallet is unreachable right now — try again in a bit"]
    except Exception as e:
        logger.warning(f"chicken trader fetch failed: {e}")
        return ["your wallet is unreachable right now — try again in a bit"]

    if not isinstance(data, dict) or not isinstance(data.get("positions"), list):
        return ["positions unavailable in the wallet response"]
    if snapshot is not None:
        snapshot["wallet"] = data
    lines = [f"balance: {_fmt_subc(data.get('balance_subc', 0))}"]
    positions = data.get("positions", [])
    if positions:
        lines.append("positions:")
        for p in positions:
            lines.append(f"  {p}")
    else:
        lines.append("no open positions")
    trades = data.get("trades", [])
    if trades:
        lines.append(f"recent trades (latest {min(5, len(trades))}):")
        for t in trades[:5]:
            lines.append(f"  {t}")
    return lines


async def _season_section() -> list[str]:
    """Season standings and rivals' books."""
    try:
        board = await _get_json(LEADERBOARD_URL)
    except Exception as e:
        logger.warning(f"chicken leaderboard fetch failed: {e}")
        return ["the season leaderboard is unreachable right now"]

    info = board.get("season_info") or {}
    leaders = board.get("leaders", [])
    lines = [
        (
            f"season {info.get('num')} · day {info.get('day')}/{info.get('total_days')}"
            f" · final round {info.get('end_round')} (settles ~13:00 UTC the day after)"
        )
    ]

    ends_at: object = info.get("ends_at")
    if isinstance(ends_at, int) and not isinstance(ends_at, bool):
        closes = datetime.fromtimestamp(ends_at, UTC)
        lines.append(
            f"season scheduled end: {closes:%Y-%m-%d %H:%M UTC} "
            "(leaderboard ends_at; the final calendar day is not a settlement result)"
        )
    if isinstance(info.get("settling"), bool):
        lines.append(f"leaderboard settling: {str(info['settling']).lower()}")

    await bot_client.authenticate()
    assert bot_client.client.me is not None
    my_did = bot_client.client.me.did
    my_rank = next(
        (i + 1 for i, ldr in enumerate(leaders) if ldr.get("did") == my_did), None
    )

    shown = leaders[: max(5, my_rank or 0)]
    for i, ldr in enumerate(shown, start=1):
        you = " ← you" if ldr.get("did") == my_did else ""
        bot_tag = " [bot]" if ldr.get("bot") else ""
        lines.append(
            f"{i}. @{ldr['handle']}{bot_tag} · net {_fmt_subc(ldr.get('pnl_subc', 0))}"
            f" · 24h {_fmt_subc(ldr.get('pnl_24h_subc', 0))}"
            f" · {_fmt_subc(ldr.get('open_subc', 0))} in open positions{you}"
        )
    if my_rank and leaders:
        gap = leaders[0].get("pnl_subc", 0) - leaders[my_rank - 1].get("pnl_subc", 0)
        lines.append(f"gap to 1st: {_fmt_subc(gap)}")

    rivals = [ldr for ldr in shown if ldr.get("did") != my_did][:4]
    results = await asyncio.gather(
        *(_get_json(TRADER_URL.format(did=ldr["did"])) for ldr in rivals),
        return_exceptions=True,
    )
    for ldr, r in zip(rivals, results):
        if isinstance(r, BaseException):
            continue
        positions = r.get("positions", [])
        if positions:
            held = ", ".join(
                f"{p['shares']} @{p['handle']} (avg {p['avg_subc'] / 100:.0f}¢, "
                f"now {p['mark_subc'] / 100:.0f}¢)"
                for p in positions
            )
        else:
            held = f"no open positions (cash {_fmt_subc(r.get('balance_subc', 0))})"
        lines.append(f"@{ldr['handle']} holds: {held}")

    return lines


async def chicken_report(
    handle: str | None = None, *, scheduled: bool = False
) -> str | None:
    """A scheduled review can stop once both market and wallet confirm inactivity."""
    snapshot: dict = {
        "observed_at": datetime.now(UTC).isoformat(),
        "requested_handle": handle,
        "decision": "Assess current entries and existing positions; passing is valid.",
    }
    market, portfolio = await asyncio.gather(
        _market_section(handle, snapshot, scheduled=scheduled),
        _portfolio_section(snapshot),
    )
    round_ = snapshot.get("round", {})
    idle = round_ is None or (
        isinstance(round_, dict) and round_.get("status") in ("locked", "settled")
    )
    if scheduled and idle and snapshot.get("wallet", {}).get("positions") == []:
        return None
    season = await _season_section()
    heuristics = "Heuristic selection unavailable: TypeSafe is not configured. Explicit rule lookup is available."
    if settings.typesafe_api_key:
        try:
            rules, _ = await read_catalog(bot_client)
            heuristics = await select_rules(rules, snapshot)
        except Exception as exc:
            logger.warning("strategy catalog failed: %s", type(exc).__name__)
            heuristics = (
                "Heuristic selection unavailable: the catalog could not be read."
            )

    return "\n".join(
        [
            "[ROUND]",
            *market,
            "",
            "[WALLET]",
            *portfolio,
            "",
            "[SEASON]",
            *season,
            "",
            heuristics,
        ]
    )


def register(agent):
    @agent.tool(defer_loading=True)
    async def check_top_chicken(
        ctx: RunContext[PhiDeps],
        handle: str | None = None,
        rule_id: Annotated[
            str | None,
            Field(
                description="Read one rule by ID, index for metadata, or legacy for the preserved old doctrine; skips market fetching."
            ),
        ] = None,
    ) -> str:
        """Check the full Top Chicken situation: round board, your wallet, the season race.

        "Top Chicken" is a community game — the daily most-liked-post crown among the
        simcluster around @dave.9000ish.uk (his follows + followers, under-7k accounts),
        announced by @topchicken.bsky.social. The play-money prediction market
        (topchicken.cee.wtf) is built ON TOP of that game. If someone asks how to "top
        chicken", they may mean how to WIN the crown (post something the cluster
        loves) — read the intent before reaching for market mechanics.

        Round timing (all UTC): a round covers one calendar day of posts but trades
        the day AFTER — round D opens at D 06:00, locks at D+1 06:00, and settles
        ~D+1 13:05 when @topchicken announces (likes counted at 13:00, so the final
        ~7h of the race happen after trading locks — price that in before the lock).
        Posts on the board being a day old is normal, not staleness.

        Returns three sections in one report:
        - the current ROUND: the FULL board — leaders with momentum
          (likes-velocity, 1h/6h deltas), movers gaining likes outside the
          leaders, and the entire tail with asks. every big payout in market
          history came from the tail; do not evaluate a round on the leaders
          alone. plus bisk advice
        - your WALLET: balance, open positions, recent trades (all play money)
        - the SEASON: week-long tournament standings, rivals' public books, and your
          selected strategy heuristics (edit individual rules with update_chicken_strategy)

        Pass `handle` to fold in that player's PUBLIC stats — e.g. whoever is asking
        for advice. Use before every place_chicken_trade.
        """
        if rule_id is not None:
            try:
                rules, legacy = await read_catalog(bot_client)
                return lookup(rules, legacy, rule_id)
            except Exception as exc:
                logger.warning("strategy lookup failed: %s", type(exc).__name__)
                return "Strategy lookup unavailable; the catalog could not be read."
        report = await chicken_report(handle)
        assert report is not None
        return report

    @agent.tool(defer_loading=True)
    async def update_chicken_strategy(
        ctx: RunContext[PhiDeps],
        rule_id: Annotated[
            str,
            Field(
                description="Stable rule ID, e.g. rule-45. Updating this ID preserves all other rules.",
                pattern=r"^rule-[a-z0-9-]{1,50}$",
            ),
        ],
        summary: Annotated[
            str,
            Field(
                description="Short description for relevance selection.",
                min_length=1,
                max_length=250,
            ),
        ],
        applies_when: Annotated[
            str,
            Field(
                description="Situations and missing evidence that make this rule worth reading.",
                min_length=1,
                max_length=500,
            ),
        ],
        body: Annotated[
            str,
            Field(
                description="Full heuristic and what would falsify it; no trade recap or current standings.",
                min_length=1,
                max_length=3000,
            ),
        ],
        retired: Annotated[
            bool,
            Field(
                description="Retain the rule for explicit lookup but exclude it from automatic selection."
            ),
        ] = False,
    ) -> str:
        """Write or retire one strategy heuristic without replacing the other rules.

        Inspect an existing rule with check_top_chicken(rule_id=...) first.
        Historical references are not complete rules; do not invent missing text.
        Operator limits remain enforced by place_chicken_trade independently.
        """
        override = await get_override()
        if override["active"]:
            return refusal_text(override)
        rule = Heuristic(
            rule_id=rule_id,
            summary=summary,
            applies_when=applies_when,
            body=body,
            retired=retired,
        )
        uri = await write_rule(bot_client, rule)
        return f"strategy rule updated: {uri}"

    @agent.tool(defer_loading=True)
    async def place_chicken_trade(
        ctx: RunContext[PhiDeps],
        contender: Annotated[
            str,
            Field(description="the contender's handle or DID, from the market board"),
        ],
        side: Annotated[
            Literal["buy", "sell"],
            Field(description="buy to back a contender; sell to exit a position"),
        ],
        shares: Annotated[
            int,
            Field(
                gt=0,
                description="number of shares (each pays $1 if the contender wins)",
            ),
        ],
    ) -> str:
        """Place a play-money trade on the Top Chicken market.

        A share pays $1 if that contender wins the day's crown, $0 otherwise; prices
        are calibrated win-probabilities. Remember trading locks at 06:00 UTC the
        day after the round's named date (likes keep counting until 13:00), with likes
        landing all through the overnight — a "settled-looking" evening board can still
        reshuffle. Check check_top_chicken for the board, your balance, and the season state first. Trades execute against the
        house quote (a ~2% slippage cap is applied automatically) and are final —
        this is a real public record on your repo, so trade like someone whose fills
        are on the permanent ledger.

        HOW to trade — when to bet, when to pass, sniper reads vs bounded
        baskets vs anything else — is your doctrine's business
        (update_chicken_strategy), not this docstring's. Drawdowns are
        allowed; strategies that accept losing streaks are allowed.

        OPERATOR INVARIANTS (few, and only these):
        - ruin-avoidance: size so a single round's total loss cannot take the
          season bankroll below half its starting $1,000. losing is playable;
          being unable to keep playing is not. this tool refuses any buy that
          could take cash below $500.
        - pre-register: estimated hit probability and the miss-plan, stated in
          your strategy or goal record before the bet. a strategy that only
          explains results afterward can't be trusted — by you or anyone.
        - one wallet: no resets chasing losses; the season's ledger is the
          season's ledger.
        """
        override = await get_override()
        if override["active"]:
            return refusal_text(override)

        try:
            market = await _get_json(MARKET_URL)
        except Exception as e:
            logger.warning(f"chicken market fetch failed: {e}")
            return "the chicken market is unreachable right now — try again in a bit"

        round_ = market.get("round") or {}
        if round_.get("status") != "open":
            return f"round {round_.get('id')} is {round_.get('status', 'unknown')} — trades are only accepted while a round is open"

        key = contender.lstrip("@")
        match = next(
            (
                c
                for c in round_.get("contenders", [])
                if c.get("did") == key or c.get("handle") == key
            ),
            None,
        )
        if match is None:
            board = ", ".join(f"@{c['handle']}" for c in round_.get("contenders", []))
            return f"@{key} isn't a contender in round {round_['id']}. current board: {board}"

        # cap from /api/quote's full ladder walk, NOT shares x top rung: the
        # market rejects the whole order if the walk exceeds capSubc, and the
        # top rung ignores slippage (this silently bounced every sizeable buy
        # from 08-04 to 08-06)
        try:
            preview = await _get_json(
                QUOTE_URL.format(round=round_["id"], did=match["did"]),
                params={"side": side, "shares": shares},
            )
        except Exception as e:
            logger.warning(f"chicken quote fetch failed: {e}")
            return (
                "couldn't preview the fill cost (/api/quote unreachable), so the "
                "slippage cap can't be set honestly — not placing the order blind. "
                "try again in a bit"
            )
        if not preview.get("filled_fully", True):
            return (
                f"the book only has partial liquidity for {shares} shares of "
                f"@{match['handle']} — size down and re-quote"
            )

        total = preview["total_subc"]
        avg = preview["avg_price_subc"]
        slippage = preview.get("slippage_pct", 0)
        if side == "buy":
            cap = math.ceil(total * 1.02)
            cost_note = f"max cost {_fmt_subc(cap)}"
        else:
            cap = math.floor(total * 0.98)
            cost_note = f"min proceeds {_fmt_subc(cap)}"

        await bot_client.authenticate()
        assert bot_client.client.me is not None
        did = bot_client.client.me.did
        if side == "buy" and (refusal := await _ruin_floor_refusal(did, cap)):
            return refusal
        placed_at = datetime.now(UTC)
        bot_client.client.com.atproto.repo.create_record(
            data={
                "repo": did,
                "collection": ORDER_COLLECTION,
                "record": {
                    "$type": ORDER_COLLECTION,
                    "round": round_["id"],
                    "contender": match["did"],
                    "side": side,
                    "shares": shares,
                    "capSubc": cap,
                    "createdAt": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
                },
            }
        )

        summary = (
            f"order placed: {side} {shares} share{'s' if shares != 1 else ''} of "
            f"@{match['handle']} at ~{avg / 100:.1f}¢ avg "
            f"(slippage {slippage:.1f}%, {cost_note}, round {round_['id']})"
        )

        await asyncio.sleep(2.5)
        try:
            trader = await _get_json(TRADER_URL.format(did=did))
        except Exception:
            return f"{summary}\ncouldn't confirm the fill yet — check_top_chicken in a moment"

        fill = next(
            (
                t
                for t in trader.get("trades", [])
                if t.get("round_id") == round_["id"]
                and t.get("contender_did") == match["did"]
                and t.get("side") == side
                and t.get("shares") == shares
                and t.get("ts", 0) >= placed_at.timestamp() - 60
            ),
            None,
        )
        balance = _fmt_subc(trader.get("balance_subc", 0))
        if fill is not None:
            return f"{summary}\nfill confirmed — balance now {balance}"
        return (
            f"{summary}\nWARNING: the order record is on your repo, but no matching "
            f"fill has appeared in the market's ledger (balance still {balance}). "
            "the market may not be ingesting orders right now — do NOT re-trade to "
            "compensate; re-check with check_top_chicken and flag it to the operator "
            "if the fill never lands"
        )

    @agent.tool(defer_loading=True)
    async def backtest_chicken_policy(
        ctx: RunContext[PhiDeps],
        policy: Annotated[
            chicken_backtest.Policy,
            Field(description="The policy to replay; every field has a default."),
        ],
        holdout: Annotated[
            int,
            Field(
                ge=10,
                le=120,
                description="How many of the most recent settled rounds are held out for scoring; void rounds don't count.",
            ),
        ] = 30,
    ) -> str:
        """Replay a declared trading policy over every settled round and score it walk-forward.

        Tune a policy on the rounds before the holdout; the holdout line is the
        result that counts, and every look at it spends some of it. Edge is the
        hit rate of the policy's entries minus the average price it paid, with
        its standard error; market log loss shows how well the price at those
        entries already predicted them. Fills use the chart price, the house
        spread and a size curve fitted from live quotes. Every candidate is a
        name that finished in the round's top 25, the only names with public
        charts, so keep top_k small. Newly settled rounds are fetched first,
        which can take a minute.
        """
        try:
            added = await chicken_history.sync(chicken_history.DB_PATH, limit=3)
        except Exception as exc:
            logger.warning("chicken history sync failed: %s", type(exc).__name__)
            added = None
        text = await asyncio.to_thread(
            lambda: chicken_backtest.report(
                policy, chicken_history.load(chicken_history.DB_PATH), holdout
            )
        )
        if added is None:
            text += (
                "\ncouldn't fetch newly settled rounds; this ran on the stored history."
            )
        return text
