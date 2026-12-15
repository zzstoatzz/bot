<script lang="ts">
	import { whileVisible } from '$lib/reads';
	import AtlasDialog from './AtlasDialog.svelte';
	import { getAtlasPreview } from '$lib/api';
	import type { AtlasPreview as Preview } from '$lib/atlas-preview';
	import MemoryLens from './MemoryLens.svelte';
	let viewer: ReturnType<typeof AtlasDialog>;

	let preview = $state.raw<Preview | null>(null);
	let failed = $state(false);
	let loading = $state(false);
	let checked = $state(false);

	async function refresh() {
		if (loading || document.hidden) return;
		loading = true;
		try {
			preview = await getAtlasPreview();
			failed = false;
		} catch {
			failed = true;
		} finally {
			checked = true;
			loading = false;
		}
	}

</script>

<div use:whileVisible={{read: refresh, interval: 300_000}}>
	{#if preview?.dots.length}<MemoryLens {preview} />{/if}
	<div class="summary">
		{#if preview}
			<span>
				{preview.point_count.toLocaleString()} records · {preview.group_count} groups
				{#if preview.generated_at && Number.isFinite(Date.parse(preview.generated_at))}
					<time datetime={preview.generated_at}>Mapped {new Date(preview.generated_at).toLocaleDateString('en', {month: 'short', day: 'numeric'})}</time>
				{/if}
			</span>
		{:else if loading || !checked}
			<span>Loading the sample…</span>
		{:else if !failed}
			<span>No map published yet.</span>
		{/if}
		{#if preview || !checked || failed}<button onclick={() => viewer.open()}>Full atlas</button>{/if}
	</div>
	{#if failed}
		<p>{preview ? 'Showing the last map.' : 'Sample unavailable.'}
			<button onclick={refresh} disabled={loading}>Try again</button>
		</p>
	{/if}
</div>
<AtlasDialog bind:this={viewer} {preview} />

<style>
	time { display: block; margin-top: 4px; }
	.summary { display: flex; align-items: center; justify-content: space-between; gap: 0 8px; flex-wrap: wrap; color: var(--text-dim); font: 12px var(--font-mono); }
	button { background: none; color: var(--scan-hot); border: none; padding: 0; min-height: 44px; font: 13px var(--font-mono); text-decoration: underline; text-underline-offset: 4px; }
</style>
