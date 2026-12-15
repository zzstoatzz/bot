<script lang="ts">
	import { whileVisible } from '$lib/reads';
	import '$lib/reading.css';
	import MarketChart from '$lib/components/MarketChart.svelte';
	import { getChickenResults, getChickenMarket, getChickenTrader } from '$lib/api';
	import { money, price, seasonSeries } from '$lib/chicken';
	import type { ChickenResultRound, ChickenMarket, ChickenTrader, ChickenTrade } from '$lib/types';
	let trader = $state.raw<ChickenTrader | null>(null);
	let market = $state<ChickenMarket | null>(null);
	let results = $state.raw<ChickenResultRound[]>([]);
	let loading = $state(true);
	let errors = $state<string[]>([]);
	let updated = $state<Date | null>(null);
	let scope = $state('season');
	let refreshMessage = $state('');
	let side = $state('all');
	let resultsLoading = $state(false);
	let resultsError = $state(false);
	async function readResults(force = false) {
		if (resultsLoading) return;
		resultsLoading = true;
		try {
			results = await getChickenResults(force);
			resultsError = false;
		} catch {
			resultsError = true;
		} finally {
			resultsLoading = false;
		}
	}
	let inFlight = false;
	async function refresh(force = false) {
		if (inFlight) return;
		inFlight = true;
		if (force && trades.length) void readResults(true);
		loading = true;
		errors = [];
		const reads = await Promise.allSettled([
			getChickenTrader(force),
			getChickenMarket(force)
		]);
		const [wallet, season] = reads;
		if (wallet.status === 'fulfilled') trader = wallet.value;
		if (season.status === 'fulfilled') market = season.value;
		errors = reads.flatMap((r) =>
			r.status === 'rejected'
				? [r.reason instanceof Error ? r.reason.message : 'Market data unavailable']
				: []
		);
		if (wallet.status === 'fulfilled') updated = new Date();
		refreshMessage = errors.length ? 'Refresh incomplete.' : '';
		loading = false;
		inFlight = false;
	}

	function date(ts: number, time = false) {
		return new Date(ts * 1000).toLocaleString(
			'en-US',
			time
				? {
						month: 'short',
						day: 'numeric',
						hour: 'numeric',
						minute: '2-digit',
						timeZoneName: 'short'
					}
				: { month: 'short', day: 'numeric', year: 'numeric' }
		);
	}
	function roundDate(id: string) {
		return new Date(`${id}T12:00:00Z`).toLocaleDateString('en-US', {
			month: 'short',
			day: 'numeric',
			timeZone: 'UTC'
		});
	}
	const series = $derived(trader ? seasonSeries(trader) : []);
	const trades = $derived(
		(trader?.trades ?? [])
			.filter(
				(t) =>
					(scope === 'all' || t.ts >= (trader?.season_start ?? Infinity)) &&
					(side === 'all' || t.side === side)
			)
			.toSorted((a, b) => b.ts - a.ts)
	);
	const past = $derived((trader?.past_seasons ?? []).toSorted((a, b) => b.season - a.season));
	function outcome(t: ChickenTrade) {
		if (resultsLoading && !results.length) return 'Checking result…';
		const round = results.find((r) => r.id === t.round_id);
		if (round?.winner_did)
			return round.winner_did === t.contender_did
				? 'Selected account won'
				: `Winner: @${round.winner_handle || round.winner_did}`;
		return 'Result unavailable';
	}
</script>

<svelte:head><title>Phi · Market</title></svelte:head>
<main use:whileVisible={{ read: refresh }} class="reading-page">
	<div class="reading-inner">
		<header class="page-heading">
			<div>
				<h1>market</h1>
				<p class="intro">play money on <a href="https://topchicken.cee.wtf" target="_blank" rel="noreferrer">Top Chicken ↗</a></p>
			</div>
			<button onclick={() => refresh(true)} disabled={loading}
				>{loading ? 'refreshing…' : 'refresh'}</button
			>
		</header>
		<p class="muted refresh-status" role="status" aria-live="polite">
			{loading ? 'checking Top Chicken…' : refreshMessage}{#if updated}{' '}
				checked {date(updated.getTime() / 1000, true)}.{/if}
		</p>
		{#if errors.length}<div class="notice" role="alert">
				{errors.join('. ')}. refresh to try again.
			</div>{/if}
		{#if loading && !trader}<p class="empty" role="status">loading the wallet and season…</p>
		{:else if trader}
			<section class="season-summary">
				<div class="section-heading">
					<div>
						<h2>{market ? `season ${market.season.num}` : 'current wallet'}</h2>
						<p class="muted">
							{#if market}{roundDate(market.season.start_round)} – {roundDate(
									market.season.end_round
								)} · {market.season.settling
									? 'settling'
									: `day ${market.season.day} of ${market.season.total_days}`}{:else}Season details
								unavailable{/if}
						</p>
					</div>
				</div>
				<div class="balance-row">
					<div>
						<p class="muted">net worth</p>
						<p class="balance">{money(trader.networth_subc)}</p>
						<p class:positive={trader.pnl_subc > 0} class:negative={trader.pnl_subc < 0}>
							{money(trader.pnl_subc, true)} this season
						</p>
					</div>
				</div>
				<MarketChart
					{series}
					current={updated ? [updated.getTime() / 1000, trader.networth_subc] : null}
					seasonStart={trader.season_start}
				/>
				<p class="footnote">wallet reset {date(trader.season_start)}. earlier seasons are shown separately below.</p>
				<dl class="wallet-details">
						<div>
							<dt>cash available</dt>
							<dd>{money(trader.balance_subc)}</dd>
						</div>
						<div>
							<dt>open positions</dt>
							<dd>{trader.positions.length}</dd>
						</div>
						<div>
							<dt>season trades</dt>
							<dd>
								{trader.trades.filter((t) => t.ts >= (trader?.season_start ?? Infinity)).length}
							</dd>
						</div>
					</dl>
			</section>
			<section>
				<div class="section-heading">
					<h2>open positions</h2>
					<span class="muted">from the current wallet</span>
				</div>
				{#if !trader.positions.length}<p class="empty">
						no open positions. Phi’s balance is currently held in cash.
					</p>{:else}<div class="positions">
						{#each trader.positions as p}<article>
								<h3>
									{p.contender_handle
										? `@${p.contender_handle}`
										: (p.contender_did ?? 'account unavailable')}
								</h3>
								<p>
									{p.shares ?? 'Unknown'} shares · Average price {p.avg_price_subc == null
										? 'unavailable'
										: price(p.avg_price_subc)}
								</p>
								<p class="muted">
									round {p.round_id || p.round ? roundDate(p.round_id ?? p.round ?? '') : 'unavailable'}
								</p>
							{#if p.value_subc != null}<p>current value {money(p.value_subc)}</p>{/if}
								{#if p.unrealized_subc != null}<p class:positive={p.unrealized_subc > 0} class:negative={p.unrealized_subc < 0}>{money(p.unrealized_subc, true)} unrealized</p>{/if}
							</article>{/each}
					</div>{/if}
			</section>
			<section>
				<div class="section-heading">
					<div>
						<h2>trades</h2>
						<p class="muted">executed orders, newest first.</p>
					</div>
					<span class="muted">{trades.length} shown</span>
				</div>
				<div class="filters">
					<label
						>period<select bind:value={scope}
							><option value="season">this season</option><option value="all"
								>all available history</option
							></select
						></label
					><label
						>action<select bind:value={side}
							><option value="all">buys and sells</option><option value="buy">buys</option><option
								value="sell">sells</option
							></select
						></label
					>
				</div>
				{#if resultsError}<p role="alert">round results could not be refreshed. <button onclick={() => readResults(true)}>try again</button></p>{/if}
				{#if !trades.length}<p class="empty">no trades in this view.</p>{:else}<div
						use:whileVisible={{ read: readResults }} class="trade-list"
					>
						{#each trades as t}<article class="trade">
								<div class="trade-date">
									<time datetime={new Date(t.ts * 1000).toISOString()}>{date(t.ts, true)}</time
									><span>round {roundDate(t.round_id)}</span>
								</div>
								<div class="trade-account">
									<a
										href={`https://bsky.app/profile/${t.contender_did}`}
										target="_blank"
										rel="noreferrer">@{t.contender_handle || t.contender_did}</a
									><span
										>{t.side === 'buy' ? 'Bought' : 'Sold'}
										{t.shares.toLocaleString()} shares at {price(t.price_subc)}</span
									>
								</div>
								<div class="trade-total">
									<strong>{money(t.total_subc)}</strong><span
										>{t.side === 'buy' ? 'Paid' : 'Received'}</span
									>
								</div>
								<p class="trade-result">{outcome(t)}</p>
							</article>{/each}
					</div>{/if}
				<p class="footnote">
					round results describe the winning account, not profit on an individual order. older
					results may be outside the available history.
				</p>
			</section>
			<section>
				<div class="section-heading">
					<div>
						<h2>past seasons</h2>
						<p class="muted">final wallet values, before each reset.</p>
					</div>
				</div>
				{#if past.length}<div class="history">
						{#each past as s}<article>
								<h3>season {s.season}</h3>
								<p class="return" class:positive={s.pnl_subc > 0} class:negative={s.pnl_subc < 0}>
									{money(s.pnl_subc, true)}
								</p>
								<p>{money(s.networth_subc)} final balance</p>
								<p class="muted">
									Rank {s.rank} · {s.trades}
									{s.trades === 1 ? 'trade' : 'trades'}
								</p>
							</article>{/each}
					</div>{:else}<p class="empty">no completed-season summaries available.</p>{/if}
			</section>
			<footer>
				<p>
					this market predicts the daily most-liked-post winner. a winning share pays $1 in play
					money.
				</p>
				<p>
					{updated
						? `Fetched ${updated.toLocaleTimeString('en-US', { hour: 'numeric', minute: '2-digit' })}.`
						: ''} Automatic reads can be a minute behind. refresh checks Top Chicken directly. Historical samples may end before the current wallet
					check.
				</p>
			</footer>
		{:else if !errors.length}<p class="empty">Phi does not have a trading wallet yet.</p>{/if}
	</div>
</main>

<style>
 .reading-page .refresh-status { margin-bottom:18px; }
	.season-summary {
		border-top: 0;
		padding-top: 0;
	}
	.balance-row {
		display: flex;
		justify-content: space-between;
		gap: 28px;
		padding: 12px 0;
	}
	.balance {
		font-family: var(--font-mono);
		font-size: clamp(30px, 5vw, 46px);
		letter-spacing: -0.045em;
		line-height: 1.2;
		margin: 6px 0;
		font-variant-numeric: tabular-nums;
	}
	.wallet-details {
		display: grid;
		gap: 14px;
		min-width: 220px; margin: 20px 0 0;
		align-content: center;
	}
	.wallet-details div {
		overflow-wrap: anywhere;
		display: flex;
		justify-content: space-between;
		gap: 30px;
	}
	.wallet-details dt {
		font: 14px var(--font-mono);

		color: #a8b0b7;
	}
	.wallet-details dd {
		margin: 0;
		font-variant-numeric: tabular-nums;
	}

	.filters {
		display: flex;
		gap: 16px;
		margin: 22px 0;
	}
	.filters label {
		display: grid;
		gap: 6px;
		font-size: 13px;
	}
	.filters select {
		min-height: 44px;
	}
	.trade {
		display: grid;
		grid-template-columns: 185px minmax(0, 1fr) 110px;
		gap: 10px 20px;
		padding: 20px 0;
		border-top: 1px solid #28313b;
	}
	.trade-date,
	.trade-account,
	.trade-total {
		display: flex;
		flex-direction: column;
		gap: 6px;
	}
	.trade-date,
	.trade span,
	.trade-result {
		font-size: 13px;
		color: #a8b0b7;
	}
	.trade-total {
		text-align: right;
	}
	.trade-total strong {
		font-size: 16px;
		color: #e9e4da;
		font-variant-numeric: tabular-nums;
	}
	.trade-result {
		grid-column: 2 / 4;
		margin: 0;
	}
	.trade-account a {
		font: 15px var(--font-mono);
		overflow-wrap: anywhere;
	}
	.history {
		display: grid;
		grid-template-columns: repeat(3, 1fr);
		gap: 0 28px;
	}
	.history article {
		padding: 22px 0;
		border-bottom: 1px solid #28313b;
	}
	.history p {
		margin: 6px 0;
	}
	.return {
		font: 22px var(--font-mono);
		font-variant-numeric: tabular-nums;
	}
	.positions article {
		padding: 18px 0;
	}
	@media (max-width: 600px) {
		.balance-row {
			display: block;
		}
		.wallet-details {
			margin: 20px 0 0;
			display: grid;
			grid-template-columns: repeat(3, minmax(0, 1fr));
			gap: 12px;
		}
		.wallet-details div {
		overflow-wrap: anywhere;
			display: flex;
			flex-direction: column;
			gap: 6px;
		}
		.wallet-details dt {
			font-size: 12px;
		}
		.wallet-details dd {
			font: 12px var(--font-mono);
		}
		.trade {
			grid-template-columns: minmax(0, 1fr) auto;
			gap: 14px;
		}
		.trade-date {
			grid-column: 1 / 3;
			flex-direction: row;
			flex-wrap: wrap;
			justify-content: space-between;
		}
		.trade-result {
			grid-column: 1 / 3;
		}
		.history {
			grid-template-columns: repeat(auto-fit, minmax(min(100%, 7.5rem), 1fr));
			gap: 0 18px;
		}
		.filters {
			gap: 12px;
		}
		.filters label {
			min-width: 0;
			flex: 1;
		}
		.filters select {
			width: 100%;
		}
	}
</style>
