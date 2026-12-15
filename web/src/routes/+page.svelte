<script lang="ts">
	import { page } from '$app/state';
	import Lagoon from '$lib/components/Lagoon.svelte';
	import Research from './research/+page.svelte';
</script>

<svelte:head>
	{#if !page.url.searchParams.has('question')}<title>Phi</title>{/if}
</svelte:head>

{#if page.url.searchParams.has('question')}
	<Research />
{:else}
	<main><Lagoon /></main>
{/if}

<style>
	main { position: absolute; inset: 0; container-type: size; background: #030710; }
</style>
