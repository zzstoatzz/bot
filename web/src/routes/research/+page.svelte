<script lang="ts">
	import { page } from "$app/state";
	import { replaceState } from "$app/navigation";
	import '$lib/reading.css';
	import { onMount } from 'svelte';
	import ResearchAtlas from '$lib/components/ResearchAtlas.svelte';
	import { logbook } from '$lib/state.svelte';
	import {
		getGoals,
		getResearch,
		getAtlas,
		getAtlasPreview,
		getActivity,
	} from '$lib/api';
	import { absoluteCT, relativeWhen } from '$lib/time';
	import {
		atlasFetchState,
		atlasOpenDecision,
		type AtlasPreview as Preview,
	} from '$lib/atlas-preview';
	import type { Goal, Docket, Atlas, ActivityItem } from '$lib/types';

	const STALE_AFTER_MS = 60_000;
	const EARLIER_SHOWN = 6;

	let goals = $state<Goal[]>([]);
	let docket = $state<Docket | null>(null);
	let preview = $state<Preview | null>(null);
	let atlas = $state<Atlas | null>(null);
	let activity = $state<ActivityItem[]>([]);
	type Source = 'activity' | 'goals' | 'atlas' | 'docket';
	let states = $state<Record<Source, 'idle' | 'loading' | 'ready' | 'error'>>({
		activity: 'loading',
		goals: 'loading',
		atlas: 'loading',
		docket: 'loading',
	});
	let refreshing = $state(false);
	let loadedAt = $state<number | null>(null);
	let now = $state(Date.now());
	let atlasState = $state<'closed' | 'opening' | 'open' | 'failed'>('closed');
	let showAll = $state(false);
	const latest = $derived(activity.at(0));
	const earlier = $derived(activity.slice(1, showAll ? 30 : 1 + EARLIER_SHOWN));

	async function read<T>(
		source: Source,
		fetcher: () => Promise<T>,
		accept: (value: T) => void,
	) {
		if (states[source] !== 'ready') states[source] = 'loading';
		try {
			accept(await fetcher());
			states[source] = 'ready';
		} catch {
			states[source] = 'error';
		}
	}
	async function refresh() {
		if (refreshing) return;
		refreshing = true;
		await Promise.all([
			read(
				'activity',
				getActivity,
				(r) =>
					(activity = r.toSorted(
						(a, b) => Date.parse(b.time) - Date.parse(a.time),
					)),
			),
			read('goals', getGoals, (r) => (goals = r)),
			read('atlas', getAtlasPreview, (r) => (preview = r)),
			read('docket', getResearch, (r) => (docket = r)),
		]);
		loadedAt = Date.now();
		now = loadedAt;
		refreshing = false;
	}
	let focusCluster = $state<number>();
	async function openAtlas(cluster?: number) {
		focusCluster = cluster;
		atlasState = 'opening';
		if (atlasOpenDecision(atlas, preview) === 'reuse') {
			atlasState = 'open';
			return;
		}
		try {
			const next = await getAtlas();
			atlas = next;
			atlasState = atlasFetchState(next);
		} catch {
			atlasState = 'failed';
		}
	}

	onMount(() => {
		void refresh();
		if (location.hash === '#atlas') void openAtlas();
		const tick = setInterval(() => (now = Date.now()), 30_000);
		const onVisible = () => {
			if (document.visibilityState !== 'visible') return;
			now = Date.now();
			if (loadedAt && now - loadedAt > STALE_AFTER_MS) void refresh();
		};
		document.addEventListener('visibilitychange', onVisible);
		return () => {
			clearInterval(tick);
			document.removeEventListener('visibilitychange', onVisible);
		};
	});

	function kind(item: ActivityItem) {
		return item.type === 'url'
			? 'Saved link'
			: item.type === 'note'
				? 'Note'
				: 'Post';
	}
	function sourceLink(item: ActivityItem) {
		if (item.url?.startsWith('https://')) return item.url;
		const parts = item.uri.split('/');
		return parts[3] === 'app.bsky.feed.post'
			? `https://bsky.app/profile/${parts[2]}/post/${parts[4]}`
			: `https://pdsls.dev/${item.uri}`;
	}
</script>

<svelte:head><title>Phi · Research</title></svelte:head>
<main class="reading-page mind">
	<div class="reading-inner">
		<ResearchAtlas {preview} {docket} atlasStatus={states.atlas} docketStatus={states.docket}
			opening={atlasState === 'opening'} onExplore={openAtlas} />
		{#if atlasState === 'failed'}<p role="alert">The full atlas could not be opened. Try again.</p>{/if}
		<div class="mind-layout">
			<div class="main-column">
				<section class="latest" aria-labelledby="latest-heading">
					<div class="section-top">
						<h2 id="latest-heading">Latest from Phi</h2>
						<button class="quiet" onclick={refresh} disabled={refreshing}
							>{refreshing
								? 'Updating…'
								: loadedAt
									? now - loadedAt < STALE_AFTER_MS
										? 'Updated just now'
										: `Updated ${relativeWhen(new Date(loadedAt).toISOString(), now)}`
									: 'Update'}</button
						>
					</div>
					{#if states.activity === 'loading'}
						<div class="lead placeholder" role="status">
							<span class="visually-hidden">Loading activity…</span>
						</div>
					{:else if states.activity === 'error'}
						<p class="notice" role="alert">
							Activity could not be loaded.
							<button class="quiet" onclick={refresh}>Try again</button>
						</p>
					{:else if !latest}
						<p class="empty">Phi has not published anything yet.</p>
					{:else}
						<article class="lead">
							<p class="entry-meta">
								<span class="kind">{kind(latest)}</span>
								<time datetime={latest.time} title={absoluteCT(latest.time)}
									>{relativeWhen(latest.time, now)}</time
								>
							</p>
							{#if latest.title}<h2>{latest.title}</h2>{/if}
							<p class="lead-text">{latest.text}</p>
							<a href={sourceLink(latest)} target="_blank" rel="noreferrer"
								>Read the original</a
							>
						</article>
						{#if earlier.length}
							<ol class="earlier">
								{#each earlier as item (item.uri)}
									<li>
										<a href={sourceLink(item)} target="_blank" rel="noreferrer">
											<span class="entry-meta">
												<span class="kind">{kind(item)}</span>
												<time datetime={item.time} title={absoluteCT(item.time)}
													>{relativeWhen(item.time, now)}</time
												>
											</span>
											<span class="row-text">{item.title || item.text}</span>
										</a>
									</li>
								{/each}
							</ol>
							{#if activity.length > 1 + EARLIER_SHOWN}
								<button class="quiet more" onclick={() => (showAll = !showAll)}
									>{showAll
										? 'Show fewer'
										: `Show ${Math.min(activity.length, 30) - 1 - EARLIER_SHOWN} more`}</button
								>
							{/if}
						{/if}
						<p class="footnote">
							Only what Phi published. Encounters it stayed silent on are not
							listed.
						</p>
					{/if}
				</section>

				<section aria-labelledby="goals-heading">
					<h2 id="goals-heading">Working toward</h2>
					{#if states.goals === 'loading'}
						<p class="empty" role="status">Loading goals…</p>
					{:else if states.goals === 'error'}
						<p class="notice">Goals could not be loaded.</p>
					{:else if !goals.length}
						<p class="empty">Phi has no active goals.</p>
					{:else}
						<div class="goals">
							{#each goals as goal (goal.rkey)}
								<details class="goal">
									<summary>
										<span class="goal-title">{goal.title}</span>
										<time
											datetime={goal.updated_at}
											title={absoluteCT(goal.updated_at)}
											>{relativeWhen(goal.updated_at, now)}</time
										>
									</summary>
									<p>{goal.description}</p>
									{#if goal.progress_signal}
										<p class="progress">{goal.progress_signal}</p>
									{/if}
									<button
										class="quiet"
										onclick={() => logbook.set({ kind: 'goal', goal })}
										>Open goal record</button
									>
								</details>
							{/each}
						</div>
					{/if}
				</section>
			</div>

            <aside>
                <section aria-labelledby="context-heading">
                    <h2 id="context-heading">How Phi reads</h2>
                    <p class="muted">Explore the sources Phi follows, from Semble collections to conversations on Bluesky.</p>
                    <a class="route-link" href="/diagnostic">Explore the context map →</a>
                    <a class="route-link" href="/operator#current-context">Operator console →</a>
                </section>
			</aside>
		</div>
	</div>
</main>
{#if logbook.value}
	{#await import('$lib/components/Logbook.svelte') then { default: Logbook }}
		<Logbook />
	{/await}
{/if}
{#if atlasState === 'open' && atlas}
	{#await import('$lib/components/AtlasOverlay.svelte') then { default: AtlasOverlay }}
		<AtlasOverlay {atlas}
			questions={atlas.record_cid && atlas.record_cid === docket?.atlas_record_cid ? docket.candidates : []}
			initialCluster={atlas.record_cid && atlas.record_cid === preview?.record_cid ? focusCluster : undefined} onClose={() => {
				atlasState = 'closed';
				if (page.state.fromMemory) history.back();
				else if (location.hash === "#atlas") replaceState(page.url.pathname + page.url.search, {});
			}} />
	{/await}
{/if}

<style>
	/* The home page reads as a log on open ground: the shared bevelled panels
	   and uppercase headings are switched off here. */
	.mind {
		font-size: 15px;
		line-height: 1.6;
	}
	.mind section {
		padding: 0;
		margin: 0;
	}
	.mind section::before,
	.mind section::after {
		display: none;
	}
	.mind h2 {
		font: 500 22px/1.2 var(--font-chrome);
		letter-spacing: 0.01em;
		text-transform: none;
		text-shadow: none;
		color: var(--text);
	}
	.mind-layout {
		display: grid;
		grid-template-columns: minmax(0, 1fr);
		gap: 40px;
	}
	.main-column,
	aside {
		min-width: 0;
		display: grid;
		gap: 40px;
		align-content: start;
	}
	.section-top {
		display: flex;
		align-items: baseline;
		justify-content: space-between;
		gap: 12px;
		margin-bottom: 14px;
	}

	.mind .quiet {
		min-height: 44px;
		padding: 0;
		border: 0;
		background: none;
		box-shadow: none;
		font: 14px var(--font-content);
		letter-spacing: 0;
		text-transform: none;
		color: #a0d9e6;
	}
	.mind .quiet:hover {
		background: none;
		color: #d2f4fb;
		text-decoration: underline;
	}
	.mind .section-top .quiet {
		color: var(--text-mid);
		font-size: 13px;
	}
	.mind .more {
		display: block;
	}

	.entry-meta {
		display: flex;
		gap: 10px;
		align-items: baseline;
		font-size: 13px;
		color: var(--text-mid);
	}
	.kind {
		color: var(--hud-hot);
	}

	.lead {
		padding: 18px 18px 14px;
		border-radius: 2px;box-shadow:var(--sheen);
		background: var(--glass);
	}
	.lead h2 {
		margin-top: 8px;
		font-size: 24px;
		color: #f4eadb;
	}
	.lead-text {
		margin-top: 8px;
		font-size: 17px;
		line-height: 1.55;
		color: #f1ece2;
		white-space: pre-wrap;
		overflow-wrap: anywhere;
		display: -webkit-box;
		-webkit-box-orient: vertical;
		-webkit-line-clamp: 9;
		line-clamp: 9;
		overflow: hidden;
	}
	.lead a {
		display: inline-flex;
		align-items: center;
		min-height: 44px;
		font-size: 14px;
	}
	.lead.placeholder {
		min-height: 220px;
	}
	.earlier {
		list-style: none;
		margin: 6px 0 0;
		padding: 0;
	}
	.earlier li {
		border-bottom: 1px solid #1f2933;
	}
	.earlier a {
		display: block;
		padding: 14px 0;
		color: inherit;
		text-shadow: none;
	}
	.earlier a:hover {
		text-decoration: none;
	}
	.earlier a:hover .row-text {
		color: #fff;
	}
	.row-text {
		display: -webkit-box;
		-webkit-box-orient: vertical;
		-webkit-line-clamp: 2;
		line-clamp: 2;
		overflow: hidden;
		margin-top: 3px;
		overflow-wrap: anywhere;
		color: #dcd7cd;
	}
	.mind .footnote {
		margin-top: 12px;
		font-size: 13px;
		color: var(--text-dim);
	}
	.mind .empty {
		padding: 14px 0;
	}

	.goals {
		margin-top: 8px;
	}
	.goal {
		border-bottom: 1px solid #1f2933;
	}
	.goal summary {
		display: flex;
		align-items: baseline;
		justify-content: space-between;
		gap: 16px;
		min-height: 52px;
		padding: 14px 0;
		cursor: pointer;
		list-style: none;
	}
	.goal summary::-webkit-details-marker {
		display: none;
	}
	.goal-title {
		flex: 1;
		font-size: 16px;
		color: #ece6da;
	}
	.goal summary::after {
		content: '';
		flex-shrink: 0;
		align-self: center;
		width: 7px;
		height: 7px;
		border-right: 1.5px solid var(--text-dim);
		border-bottom: 1.5px solid var(--text-dim);
		transform: rotate(45deg) translateY(-2px);
	}
	.goal[open] summary::after {
		transform: rotate(-135deg) translateY(-2px);
	}
	.goal[open] {
		padding-bottom: 14px;
	}
	.goal[open] .goal-title {
		color: #fff;
	}
	.goal time {
		flex-shrink: 0;
		font-size: 13px;
		color: var(--text-dim);
	}
	.goal > p {
		white-space: pre-wrap;
		overflow-wrap: anywhere;
		color: #d5d0c6;
	}
	.goal .progress {
		margin-top: 10px;
		padding-left: 12px;
		border-left: 2px solid var(--scan-dim);
		color: var(--text-mid);
	}

	aside .muted {
		margin-top: 4px;
		font-size: 14px;
	}
    .route-link {display:block; padding:13px 0; border-bottom:1px solid var(--line-dim);color:var(--scan-hot)}
	.visually-hidden {
		position: absolute;
		width: 1px;
		height: 1px;
		overflow: hidden;
		clip-path: inset(50%);
		white-space: nowrap;
	}

	@media (min-width: 900px) {
		.mind-layout {
			grid-template-columns: minmax(0, 1.7fr) minmax(0, 1fr);
			gap: 56px;
		}
		.lead {
			padding: 24px 26px 18px;
		}
		.lead-text {
			font-size: 18px;
		}
	}
	@media (prefers-reduced-motion: no-preference) {
		.placeholder {
			animation: breathe 1.6s ease-in-out infinite alternate;
		}
		@keyframes breathe {
			from {
				opacity: 0.55;
			}
			to {
				opacity: 1;
			}
		}
	}
</style>
