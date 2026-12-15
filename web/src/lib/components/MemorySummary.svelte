<script lang="ts">
	import { onMount } from 'svelte';
	import AtlasDialog from './AtlasDialog.svelte';
	import { getAtlasPreview } from '$lib/api';
	import type { AtlasPreview as Preview } from '$lib/atlas-preview';
	import MemoryLens from './MemoryLens.svelte';
	let viewer: ReturnType<typeof AtlasDialog>;

	let preview = $state.raw<Preview | null>(null);
	let failed = $state(false);
	let loading = $state(false);

	async function refresh() {
		if (loading || document.hidden) return;
		loading = true;
		try {
			preview = await getAtlasPreview();
			failed = false;
		} catch {
			failed = true;
		} finally {
			loading = false;
		}
	}

	onMount(() => {
		void refresh();
		const timer = setInterval(refresh, 300_000);
		document.addEventListener('visibilitychange', refresh);
		return () => {
			clearInterval(timer);
			document.removeEventListener('visibilitychange', refresh);
		};
	});
</script>

{#if preview}
	{#if preview.dots.length}<MemoryLens {preview} />{/if}
	<div class="summary">
		<span>{preview.point_count.toLocaleString()} records · {preview.group_count} groups</span>
		<button onclick={() => viewer.open()}>Full atlas</button>
	</div>
{:else if loading}
	<p>Loading the memory map…</p>
{:else if !failed}
	<p>No memory map published yet.</p>
{/if}
{#if failed}
	<p>{preview ? 'Showing the last map.' : 'Map unavailable.'}
		<button onclick={refresh} disabled={loading}>Try again</button>
	</p>
{/if}
<AtlasDialog bind:this={viewer} {preview} />

<style>
	.summary { display: flex; align-items: center; justify-content: space-between; gap: 0 8px; flex-wrap: wrap; color: var(--text-dim); font: 12px var(--font-mono); }
	button { background: none; color: var(--scan-hot); border: none; padding: 0; min-height: 44px; font: 13px var(--font-mono); text-decoration: underline; text-underline-offset: 4px; }
</style>
