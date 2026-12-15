<script lang="ts">
	import { whileVisible } from '$lib/reads';
	import AtlasDialog from './AtlasDialog.svelte';
	import { getAtlasPreview } from '$lib/api';
	import type { AtlasPreview as Preview } from '$lib/atlas-preview';
	import AtlasPreview from './AtlasPreview.svelte';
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

<div use:whileVisible={{ read: refresh, interval: 300_000 }}>
	{#if preview}
		<AtlasPreview {preview} onclick={(topic, region) => viewer.open(topic, region)} />
	{:else if loading || !checked}
		<p role="status">reading memory…</p>
	{:else if !failed}
		<p>no map published yet.</p>
	{/if}
	{#if failed}
		<p>
			{preview ? 'showing the last map.' : 'summary unavailable.'}
			<button onclick={refresh} disabled={loading}>try again</button>
			{#if !preview}<button onclick={() => viewer.open()}>full atlas</button>{/if}
		</p>
	{/if}
</div>
<AtlasDialog bind:this={viewer} {preview} />

<style>
	button {
		background: none;
		color: var(--scan-hot);
		border: none;
		padding: 0;
		min-height: 44px;
		font: 0.9375rem var(--font-content);
		text-decoration: underline;
		text-underline-offset: 4px;
	}
</style>
