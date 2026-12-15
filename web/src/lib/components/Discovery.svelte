<script lang="ts">
	import '$lib/reading.css';
	import { whileVisible } from '$lib/reads';
	import { getActivity } from '$lib/api';
	import { getToolUsage } from '$lib/tool-usage';
	import { directory, publicCounts, publicationState, type Directory } from '$lib/discovery';
	import { absoluteCT } from '$lib/time';
	import RecordLink from './RecordLink.svelte';
	import ServiceLink from './ServiceLink.svelte';
	import type { ActivityItem } from '$lib/types';
	import { onMount } from 'svelte';

	let saved = $state.raw<ActivityItem[]>();
	let usage = $state.raw<{ days: number; rows: ReturnType<typeof publicCounts> }>();
	let catalog = $state.raw<Directory>();
	let now = $state(Date.now());
	let errors = $state({ links: false, calls: false, map: false });
	let checked = $state({ links: '', calls: '', map: '' });
	let pending = $state({ links: false, calls: false, map: false });
	onMount(() => {
		const timer = setInterval(() => (now = Date.now()), 60000);
		return () => clearInterval(timer);
	});
	async function read(key: keyof typeof errors) {
		if (pending[key]) return;
		pending[key] = true;
		try {
			if (key === 'links') saved = (await getActivity()).filter((item) => item.type === 'url');
			if (key === 'calls') {
				const data = await getToolUsage();
				usage = { days: data.windowDays, rows: publicCounts(data) };
			}
			if (key === 'map') {
				const response = await fetch('/api/context/map', {
					cache: 'no-store',
					signal: AbortSignal.timeout(15000)
				});
				if (!response.ok) throw new Error();
				catalog = directory(await response.json());
			}
			now = Date.now();
			checked[key] = new Date(now).toISOString();
			errors[key] = false;
		} catch {
			errors[key] = true;
		} finally {
			pending[key] = false;
		}
	}
</script>

<svelte:head
	><title>sources · Phi</title><meta
		name="description"
		content="Public links Phi saved, recorded tool calls and the context directory."
	/></svelte:head
>
{#snippet state(key: keyof typeof errors)}
	{#if errors[key]}
		<p role="status">
			update unavailable. {checked[key]
				? 'showing the last result from ' + absoluteCT(checked[key]) + '.'
				: ''} <button disabled={pending[key]} onclick={() => read(key)}>retry</button>
		</p>
	{:else if !checked[key]}<p role="status">loading…</p>
	{:else if key !== 'map'}<p class="stamp">checked {absoluteCT(checked[key])}</p>{/if}
{/snippet}
<main class="reading-page sources">
	<div class="reading-inner">
		<h1>sources</h1>
		<div class="columns">
			<section use:whileVisible={{ read: () => read('links') }}>
				<h2>recent saves</h2>
				<p>links from Phi’s public library on <ServiceLink name="Semble" />.</p>
				{@render state('links')}
				{#if saved}
					{#each saved as item}
						<RecordLink
							uri={item.uri}
							text={item.title || item.text}
							time={item.time}
							destination={item.url}
							compact
						/>
					{:else}<p>no saved links returned in the recent feed.</p>{/each}
				{/if}
			</section>
			<section use:whileVisible={{ read: () => read('calls') }}>
				<h2>tool calls{usage ? ' · ' + usage.days + ' days' : ''}</h2>
				<p>recorded attempts, including failures. the counts can’t tell us which tool led to a save.</p>
				{@render state('calls')}
				{#if usage}
					<dl>
						{#each usage.rows as row}
							<div>
								<dt>
									{#if row.name === 'coral_query'}<ServiceLink name="coral" /> queries{:else}{row.label}{/if}
								</dt>
								<dd>{row.calls.toLocaleString()}</dd>
							</div>
						{:else}<div>
								<dt>no matching counts available.</dt>
								<dd></dd>
							</div>{/each}
					</dl>
				{/if}
			</section>
		</div>
		<section use:whileVisible={{ read: () => read('map') }}>
			<h2>context directory</h2>
			<p>registered inputs for Phi’s runs. read history and private contents stay out of this view.</p>
			{@render state('map')}
			{#if catalog}
				<p class="stamp">
					likes pool · {publicationState(catalog.checkedAt, now)}
					{absoluteCT(catalog.checkedAt)}
				</p>
				{#if catalog.bindings.length}
					<details>
						<summary>{catalog.bindings.length} registered inputs</summary>
						<dl>
							{#each catalog.bindings as [name, source]}<div>
									<dt>{name.replaceAll('_', ' ')}</dt>
									<dd>{source.replaceAll('_', ' ')}</dd>
								</div>{/each}
						</dl>
					</details>
				{:else}<p>no bindings published.</p>{/if}
			{/if}
		</section>
	</div>
</main>

<style>
	.columns {
		display: grid;
		grid-template-columns: minmax(0, 1.35fr) minmax(0, 1fr);
		gap: clamp(28px, 6vw, 96px);
	}
	.sources h1 {
		font-size: clamp(1.875rem, 4vw, 2.75rem);
		margin-bottom: 14px;
	}
	.sources section {
		margin: 0;
		border-top: 0;
		padding-block: 20px;
	}
	.sources section:last-child:not(.columns section) {
		border-top: 1px solid var(--line-dim);
	}
	.sources p {
		color: var(--text-mid);
		margin: 8px 0;
		font-size: 0.95rem;
	}
	.sources .stamp {
		font-size: 0.85rem;
		color: var(--text-dim);
	}
	dl {
		margin: 10px 0;
	}
	dl div {
		display: flex;
		justify-content: space-between;
		align-items: baseline;
		gap: 16px;
		padding: 9px 0;
		border-bottom: 1px solid var(--line-dim);
		overflow-wrap: anywhere;
	}
	dd {
		margin: 0;
		color: var(--scan-hot);
		font-variant-numeric: tabular-nums;
		text-align: right;
	}
	summary {
		min-height: 44px;
		cursor: pointer;
		color: var(--scan-hot);
		align-content: center;
	}
	@media (max-width: 760px) {
		.columns {
			display: block;
		}
	}
</style>
