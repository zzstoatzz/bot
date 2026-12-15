<script lang="ts">
	import type { AtlasPreview } from '$lib/atlas-preview';
	import { largest } from '$lib/atlas-map';
	import AtlasTile from './AtlasTile.svelte';
	let {
		preview,
		topic,
		onclick
	}: {
		preview: AtlasPreview;
		topic?: number;
		onclick: (cluster?: number, region?: number) => void;
	} = $props();
	let highlighted = $state<number>();
	const regions = $derived(largest(preview.index?.clusters_coarse ?? []));
	const current = $derived(preview.index?.clusters_fine.find((c) => c.id === topic));
	const highlights = $derived(regions.slice(0, 3));
	const mapped = $derived(preview.generated_at ? new Date(preview.generated_at) : null);
</script>

<div class="digest">
	<div class="summary">
		<span>{preview.point_count.toLocaleString()} records · {preview.group_count} regions</span>
		{#if mapped && Number.isFinite(+mapped)}
			<time datetime={mapped.toISOString()}
				>mapped {mapped.toLocaleDateString('en', { month: 'short', day: 'numeric' })}</time
			>
		{/if}
	</div>
	<div class="layout" class:solo={!regions.length}>
		<button class="map" aria-label="open memory atlas" onclick={() => onclick(topic)}>
			<AtlasTile {preview} focus={current ?? regions.find((r) => r.id === highlighted)} />
		</button>
		<div class="names" role="group" aria-label={current ? 'related topic' : 'largest regions'}>
			{#if current}
				<button class="topic" onclick={() => onclick(current.id)}>
					<span>related topic</span>
					{current.label} ↗
				</button>
			{:else}
				{#each highlights as group}
					<button
						class="row"
						onclick={() => onclick(undefined, group.id)}
						onfocus={() => (highlighted = group.id)}
						onblur={() => (highlighted = undefined)}
						onpointerenter={() => (highlighted = group.id)}
						onpointerleave={() => (highlighted = undefined)}
					>
						{group.label || 'region ' + group.id}
						<small>{group.count?.toLocaleString()}</small>
					</button>
				{/each}
			{/if}
		</div>
	</div>
	<button class="open" onclick={() => onclick(topic)}>full atlas</button>
</div>

<style>
	.digest {
		color: var(--text-dim);
		font: 0.9rem/1.45 var(--font-content);
	}
	.summary {
		display: flex;
		flex-wrap: wrap;
		justify-content: space-between;
		gap: 2px 12px;
	}
	.summary {
		margin-bottom: 6px;
	}
	.digest button {
		padding: 0;
		border: none;
		min-height: 44px;
		background: none;
		text-align: left;
		font: inherit;
	}
	.layout {
		display: grid;
		grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
		align-items: center;
		gap: 1rem;
	}
	.map {
		width: 100%;
	}
	.layout.solo {
		display: block;
	}
	.names {
		display: grid;
		gap: 4px;
		overflow-wrap: anywhere;
	}
	.digest .row {
		width: 100%;
		color: var(--text);
		line-height: 1.3;
		padding-block: 3px;
	}
	small {
		display: block;
		color: var(--text-dim);
		font-size: 0.82rem;
		font-variant-numeric: tabular-nums;
	}
	.row:hover,
	.row:focus-visible {
		color: var(--scan-hot);
	}
	.open {
		text-decoration: underline;
		text-underline-offset: 4px;
	}
	@media (max-width: 360px) {
		.layout {
			grid-template-columns: minmax(0, 2fr) minmax(0, 3fr);
			gap: 10px;
		}
	}
	.topic span {
		display: block;
		color: var(--text-dim);
	}
	.open,
	.topic {
		color: var(--scan-hot);
	}
</style>
