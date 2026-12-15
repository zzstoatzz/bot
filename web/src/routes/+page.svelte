<script lang="ts">
	import { page } from '$app/state';
	import AboutPhi from '$lib/components/AboutPhi.svelte';
	import Research from './research/+page.svelte';

	let about: ReturnType<typeof AboutPhi> | undefined;
	export const snapshot = {
		capture: () => about?.capture() ?? null,
		restore: (view: ReturnType<NonNullable<typeof about>['capture']>) => {
			if (view) about?.restore(view);
		},
	};
</script>

<svelte:head>
	{#if !page.url.searchParams.has('question')}<title>Phi</title>{/if}
</svelte:head>

{#if page.url.searchParams.has('question')}
	<Research />
{:else}
	<AboutPhi bind:this={about} />
{/if}
