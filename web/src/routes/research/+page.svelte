<script lang="ts">
	import RecordLink from '$lib/components/RecordLink.svelte';
	import chicken from '$lib/marks/chicken.svg';
	import { goalDashboard, goalReferences, goalLabel } from '$lib/provenance';
	import { whileVisible } from '$lib/reads';
	import { page } from '$app/state';
	import { replaceState } from '$app/navigation';
	import '$lib/reading.css';
	import { onMount } from 'svelte';
	import AtlasDialog from '$lib/components/AtlasDialog.svelte';
	import ResearchAtlas from '$lib/components/ResearchAtlas.svelte';
	import { logbook } from '$lib/state.svelte';
	import { getGoals, getResearch, getAtlasPreview, getActivity } from '$lib/api';
	import { absoluteCT, relativeWhen } from '$lib/time';
	import { type AtlasPreview as Preview } from '$lib/atlas-preview';
	import type { Goal, Docket, ActivityItem } from '$lib/types';

	const STALE_AFTER_MS = 60_000;
	const EARLIER_SHOWN = 6;

	let goals = $state<Goal[]>([]);
	let docket = $state<Docket | null>(null);
	let preview = $state.raw<Preview | null>(null);
	let viewer: ReturnType<typeof AtlasDialog>;
	let activity = $state<ActivityItem[]>([]);
	type Source = 'activity' | 'goals' | 'atlas' | 'docket';
	let states = $state<Record<Source, 'idle' | 'loading' | 'ready' | 'error'>>({
		activity: 'loading',
		goals: 'loading',
		atlas: 'loading',
		docket: 'loading'
	});
	let refreshing = $state(false);
	let loadedAt = $state<number | null>(null);
	let now = $state(Date.now());
	let showAll = $state(false);
	const latest = $derived(activity.at(0));
	const earlier = $derived(activity.slice(1, showAll ? 30 : 1 + EARLIER_SHOWN));

	async function read<T>(source: Source, fetcher: () => Promise<T>, accept: (value: T) => void) {
		if (states[source] !== 'ready') states[source] = 'loading';
		try {
			accept(await fetcher());
			states[source] = 'ready';
		} catch {
			states[source] = 'error';
		}
	}
	async function refreshActivity(force = false) {
		if (refreshing) return;
		refreshing = true;
		await read(
			'activity',
			() => getActivity(force),
			(rows) => {
				activity = rows.toSorted((a, b) => Date.parse(b.time) - Date.parse(a.time));
				now = loadedAt = Date.now();
			}
		);
		refreshing = false;
	}
	const readGoals = () => read('goals', getGoals, (rows) => (goals = rows));
	const readPreview = () => read('atlas', getAtlasPreview, (data) => (preview = data));
	const readQuestions = () => read('docket', getResearch, (data) => (docket = data));
	onMount(() => {
		if (location.hash === '#atlas') {
			void viewer.open();
			void readPreview();
		}
		const tick = setInterval(() => (now = Date.now()), 30_000);
		return () => clearInterval(tick);
	});
</script>

<svelte:head><title>Phi · Research</title></svelte:head>
<main class="reading-page mind">
	<div class="reading-inner">
		<ResearchAtlas
			{readQuestions}
			{readPreview}
			{preview}
			{docket}
			atlasStatus={states.atlas}
			docketStatus={states.docket}
			onExplore={(topic, region) => viewer.open(topic, region)}
		/>

		{#if states.docket !== 'loading'}
			<div class="mind-layout">
				<div class="main-column">
					<section
						use:whileVisible={{ read: refreshActivity }}
						class="latest"
						aria-labelledby="latest-heading"
					>
						<div class="section-top">
							<h2 id="latest-heading">latest from Phi</h2>
							<button class="quiet" onclick={() => refreshActivity(true)} disabled={refreshing}
								>{refreshing
									? 'updating…'
									: loadedAt
										? now - loadedAt < STALE_AFTER_MS
											? 'updated just now'
											: `updated ${relativeWhen(new Date(loadedAt).toISOString(), now)}`
										: 'update'}</button
							>
						</div>
						{#if states.activity === 'loading'}
							<div class="lead placeholder" role="status">
								<span class="visually-hidden">loading activity…</span>
							</div>
						{:else if states.activity === 'error' && !latest}
							<p class="notice" role="alert">
								activity could not be loaded.
								<button class="quiet" onclick={() => refreshActivity(true)}>try again</button>
							</p>
						{:else if !latest}
							<p class="empty">no recent posts or cards returned.</p>
						{:else}
							{#if states.activity === 'error'}<p role="status">
									refresh failed. showing the last activity received.
								</p>{/if}
							<RecordLink
								uri={latest.uri}
								text={latest.title || latest.text}
								time={latest.time}
								destination={latest.type === 'url' ? latest.url : null}
							/>
							{#if earlier.length}
								<ol class="earlier">
									{#each earlier as item (item.uri)}
										<li>
											<RecordLink
												uri={item.uri}
												text={item.title || item.text}
												time={item.time}
												destination={item.type === 'url' ? item.url : null}
												compact
											/>
										</li>
									{/each}
								</ol>
								{#if activity.length > 1 + EARLIER_SHOWN}
									<button class="quiet more" onclick={() => (showAll = !showAll)}
										>{showAll
											? 'show fewer'
											: `show ${Math.min(activity.length, 30) - 1 - EARLIER_SHOWN} more`}</button
									>
								{/if}
							{/if}
							<p class="footnote">
								recent posts and cards from public feeds. either feed can be incomplete.
							</p>
						{/if}
					</section>
				</div>
				<section
					class="goal-list"
					use:whileVisible={{ read: readGoals }}
					aria-labelledby="goals-heading"
				>
					<h2 id="goals-heading">goals & practices</h2>
					{#if states.goals === 'loading'}
						<p class="empty" role="status">loading goals…</p>
					{:else if states.goals === 'error'}
						<p class="notice">
							goals could not be loaded. <button class="quiet" onclick={readGoals}>retry</button>
						</p>
					{:else if !goals.length}
						<p class="empty">no public goals returned.</p>
					{:else}
						<div class="goals">
							{#each goals as goal (goal.rkey)}
								{@const dashboard = goalDashboard(goal.rkey)}
								<details class="goal">
									<summary>
										<span class="goal-title"><small>{goalLabel(goal)}</small>{goal.title}</span>
										{#if goal.activity_at}
											<time datetime={goal.activity_at} title={absoluteCT(goal.activity_at)}
												>{relativeWhen(goal.activity_at, now)}</time
											>
										{/if}
									</summary>
									{#if goal.blocked_by?.trim()}<p>{goal.blocked_by}</p>{/if}
									{#if goal.checked_at && goal.check_result}
										<p>checked {absoluteCT(goal.checked_at)} · {goal.check_result}</p>
									{/if}
									<p>{goal.description}</p>
									{#if goal.next_review_at && goal.status === 'active'}
										<p>next {goal.cadence} review · {absoluteCT(goal.next_review_at)}</p>
									{/if}
									{#if goal.progress_signal}
										<p class="progress">{goal.progress_signal}</p>
									{/if}
									<button class="quiet" onclick={() => logbook.set({ kind: 'goal', goal })}
										>open record</button
									>
									{#if dashboard}<a class="route-link" href={dashboard.href}
											><img src={chicken} width="16" height="16" alt="" /> {dashboard.label} →</a
										>{/if}
									{#each goalReferences(goal.evidence_uris) as uri}
										<RecordLink {uri} text="reference ↗" />
									{/each}
								</details>
							{/each}
						</div>
					{/if}
				</section>
			</div>
		{/if}
	</div>
</main>
{#if logbook.value}
	{#await import('$lib/components/Logbook.svelte') then { default: Logbook }}
		<Logbook />
	{/await}
{/if}
<AtlasDialog
	bind:this={viewer}
	{preview}
	{docket}
	onClose={() => {
		if (location.hash === '#atlas') replaceState(page.url.pathname + page.url.search, {});
	}}
/>

<style>
	.mind {
		font-size: 1rem;
		line-height: 1.6;
	}
	.mind section {
		border: none;
		padding: 0;
		margin: 0;
	}
	.mind section::before,
	.mind section::after {
		display: none;
	}
	.mind h2 {
		font: 400 20px/1.2 var(--font-chrome);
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
	.goal-list {
		min-width: 0;
		display: grid;
		gap: 12px;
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
	.goal-title small {
		display: block;
		color: var(--text-dim);
		font-size: 0.8em;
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

	.route-link {
		display: block;
		padding: 13px 0;
		border-bottom: 1px solid var(--line-dim);
		color: var(--scan-hot);
	}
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
