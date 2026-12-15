<script lang="ts">
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { getAtlasPreview } from '$lib/api';
	import type { AtlasPreview as Preview } from '$lib/atlas-preview';
	import AtlasPreview from './AtlasPreview.svelte';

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
	<AtlasPreview {preview} opening={false} onclick={() => goto('/research#atlas', { state: { fromMemory: true } })} />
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
