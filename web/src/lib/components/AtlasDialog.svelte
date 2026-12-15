<script lang="ts">
	import { onDestroy } from 'svelte';
	import { getAtlas, getAtlasPreview, getResearch } from '$lib/api';
	import type { Atlas, Docket } from '$lib/types';
	import { atlasOpenDecision, atlasFetchState, type AtlasPreview } from '$lib/atlas-preview';

	let {
		preview,
		docket,
		onClose
	}: {
		preview: AtlasPreview | null;
		docket?: Docket | null;
		onClose?: () => void;
	} = $props();
	let dialog: HTMLDialogElement;
	let atlas = $state.raw<Atlas | null>(null);
	let related = $state.raw<Docket | null>(null);
	let Overlay = $state.raw<typeof import('./AtlasOverlay.svelte').default>();
	let request: AbortController | undefined;
	let region = $state<number>();
	let full = $state(false);
	let loading = $state(false);
	let cluster = $state<number>();
	let failed = $state(false);

	let ready = $state(false);
	const questions = $derived(docket ?? related);

	export async function open(initialCluster?: number, initialRegion?: number) {
		cluster = initialCluster;
		region = initialRegion;
		failed = false;

		dialog.showModal();
		request?.abort();
		const controller = new AbortController();
		request = controller;
		const { signal } = controller;
		try {
			const [summary, component] = await Promise.all([
				preview ?? getAtlasPreview().catch(() => null),
				import('./AtlasOverlay.svelte')
			]);
			if (signal.aborted) return;
			Overlay = component.default;
			if (atlasOpenDecision(atlas, summary) !== 'reuse') {
				atlas = summary?.index ?? null;
				full = false;
			}
			if (!atlas) await loadRecords();
			else if (!full) void loadRecords();
			if (!signal.aborted) ready = !!atlas;
		} catch {
			if (!signal.aborted) failed = true;
		}
	}

	async function loadRecords() {
		if (full || loading || !request) return;
		const { signal } = request;
		loading = true;
		failed = false;
		try {
			const data = await getAtlas(signal);
			if (signal.aborted) return;
			failed = atlasFetchState(data) === 'failed';
			if (data) {
				atlas = data;
				full = true;
			}
		} catch {
			if (!signal.aborted) failed = true;
		} finally {
			if (!signal.aborted) loading = false;
		}
	}

	let readingQuestions = false;
	async function inspectCluster() {
		if (
			readingQuestions ||
			docket ||
			!atlas?.record_cid ||
			related?.atlas_record_cid === atlas.record_cid
		)
			return;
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
		loading = false;
		ready = false;
		dialog.close();
		onClose?.();
	}
	onDestroy(() => request?.abort());
</script>

<dialog
	bind:this={dialog}
	aria-label="Memory atlas"
	oncancel={(e) => {
		e.preventDefault();
		close();
	}}
>
	{#if ready && Overlay && atlas}
		{#key atlas.generated_at}
			<Overlay
				{atlas}
				{inspectCluster}
				{full}
				{loading}
				{failed}
				{loadRecords}
				initialRegion={atlas.generated_at === preview?.generated_at ? region : undefined}
				questions={atlas.record_cid && atlas.record_cid === questions?.atlas_record_cid
					? questions.candidates
					: []}
				initialCluster={atlas.record_cid && atlas.record_cid === preview?.record_cid
					? cluster
					: undefined}
				onClose={close}
			/>
		{/key}
	{:else}
		<div class="waiting">
			<button onclick={close}>close</button>
			<p role="status">{failed ? 'couldn’t open the full atlas.' : 'opening the full atlas…'}</p>
			{#if failed}<button onclick={() => open(cluster, region)}>try again</button>{/if}
		</div>
	{/if}
</dialog>

<style>
	dialog {
		background: black;
		color: var(--text);
		padding: 0;
		border: none;
		margin: 0;
		overflow: hidden;
		width: 100%;
		max-width: none;
		height: 100%;
		max-height: none;
		overscroll-behavior: contain;
	}
	dialog::backdrop {
		background: black;
	}
	.waiting {
		margin: auto;
		max-width: 680px;
		padding: 5dvh 20px;
		font: 1rem/1.5 var(--font-content);
	}
	button {
		min-height: 44px;
		color: var(--scan-hot);
		background: none;
		border: 0;
		font: inherit;
		padding: 0;
	}
</style>
