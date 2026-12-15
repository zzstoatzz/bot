<script lang="ts">
	import { onDestroy } from 'svelte';
	import { getAtlas, getResearch } from '$lib/api';
	import type { Atlas, Docket } from '$lib/types';
	import { atlasOpenDecision, atlasFetchState, type AtlasPreview } from '$lib/atlas-preview';
	import MemoryLens from './MemoryLens.svelte';

	let { preview, docket, onClose }: {
		preview: AtlasPreview | null;
		docket?: Docket | null;
		onClose?: () => void;
	} = $props();
	let dialog: HTMLDialogElement;
	let atlas = $state.raw<Atlas | null>(null);
	let related = $state.raw<Docket | null>(null);
	let Overlay = $state.raw<typeof import('./AtlasOverlay.svelte').default>();
	let request: AbortController | undefined;
	let cluster = $state<number>();
	let failed = $state(false);
	let visible = $state(false);
	let ready = $state(false);
	const questions = $derived(docket ?? related);

	export async function open(initialCluster?: number) {
		cluster = initialCluster;
		failed = false;
		visible = true;
		dialog.showModal();
		if (Overlay && atlasOpenDecision(atlas, preview) === 'reuse') {
			ready = true;
			return;
		}
		const controller = new AbortController();
		request = controller;
		const { signal } = controller;
		try {
			const [data, component] = await Promise.all([getAtlas(signal), import('./AtlasOverlay.svelte')]);
			if (signal.aborted) return;
			failed = atlasFetchState(data) === 'failed';
			if (!data) return;
			atlas = data;
			Overlay = component.default;
			ready = true;
		} catch {
			if (!signal.aborted) failed = true;
		}
	}

	let readingQuestions = false;
	async function inspectCluster() {
		if (readingQuestions || docket || !atlas?.record_cid || related?.atlas_record_cid === atlas.record_cid) return;
		readingQuestions = true;
		try {
			related = await getResearch();
		} catch {
			related = null;
		} finally {
			readingQuestions = false;
		}
	}

	function close() {
		request?.abort();
		visible = false;
		ready = false;
		dialog.close();
		onClose?.();
	}
	onDestroy(() => request?.abort());
</script>

<dialog bind:this={dialog} aria-label="Memory atlas" oncancel={e => { e.preventDefault(); close(); }}>
	{#if ready && Overlay && atlas}
		<Overlay {atlas} {inspectCluster}
			questions={atlas.record_cid && atlas.record_cid === questions?.atlas_record_cid ? questions.candidates : []}
			initialCluster={atlas.record_cid && atlas.record_cid === preview?.record_cid ? cluster : undefined}
			onClose={close} />
	{:else}
		<div class="waiting">
			<button onclick={close}>close</button>
			<p role="status">{failed ? 'couldn’t open the full atlas.' : 'opening the full atlas…'}</p>
			{#if failed}<button onclick={() => open(cluster)}>try again</button>{/if}
			{#if preview?.dots.length && visible}<MemoryLens {preview} large />{/if}
		</div>
	{/if}
</dialog>

<style>
	dialog {
		background: black; color: var(--text); padding: 0; border: none;
		width: 100%; max-width: none; height: 100%; max-height: none; overscroll-behavior: contain;
	}
	dialog::backdrop { background: black; }
	.waiting { margin: auto; max-width: 680px; padding: 5dvh 20px; font: 1rem/1.5 var(--font-content); }
	button { min-height: 44px; color: var(--scan-hot); background: none; border: 0; font: inherit; padding: 0; }
</style>
