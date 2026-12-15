<script lang="ts">
	import { page } from '$app/state';
	import Discovery from '$lib/components/Discovery.svelte';
	import Research from './research/+page.svelte';
</script>

{#if page.url.searchParams.has('question')}
	<Research />
{:else}
	<Discovery home />
{/if}
