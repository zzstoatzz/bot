<script lang="ts">
	import type { AtlasPreview } from '$lib/atlas-preview';
	import { largest, tint } from '$lib/atlas-map';
	import { sampleKinds } from '$lib/atlas-sample';
	let {
		preview,
		topic,
		onclick
	}: {
		preview: AtlasPreview;
		topic?: number;
		onclick: (cluster?: number, region?: number) => void;
	} = $props();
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
	{#if current}
		<button class="topic" onclick={() => onclick(current.id)}>
			<span>related topic</span>
			{current.label} ↗
		</button>
	{:else if regions.length}
		{#each highlights as group}
			<button class="row" onclick={() => onclick(undefined, group.id)}>
				<span>{group.label || 'region ' + group.id}</span>
				<i
					aria-hidden="true"
					style:background={tint(group.id)}
					style:width={(100 * (group.count ?? 0)) / (regions[0].count || 1) + '%'}
				></i>
				<span>{group.count?.toLocaleString()}</span>
			</button>
		{/each}
	{:else if preview.dots.length}
		<p>
			sample · {sampleKinds(preview.dots)
				.slice(0, 3)
				.map((group) => group.label + ' ' + Math.round((group.count / preview.dots.length) * 100) + '%')
				.join(' · ')}
		</p>
	{/if}
	<button class="open" onclick={() => onclick(topic)}>full atlas</button>
</div>

<style>
	.digest {
		color: var(--text-dim);
		font: 0.9rem/1.45 var(--font-content);
	}
	.summary,
	.row {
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
	.digest .row {
		width: 100%;
		display: grid;
		grid-template-columns: minmax(0, 1fr) 19% 5ch;
		align-items: center;
		color: var(--text);
	}
	.row span:last-child {
		color: var(--text-mid);
		text-align: right;
		font-variant-numeric: tabular-nums;
	}
	.row i {
		height: 3px;
		border-radius: 3px;
	}
	.row:hover span:first-child,
	.open {
		text-decoration: underline;
		text-underline-offset: 4px;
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
