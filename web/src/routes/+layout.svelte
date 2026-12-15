<script lang="ts">
	import '../app.css';
	import { page } from '$app/state';
	import Hud from '$lib/components/Hud.svelte';
	import OverrideBanner from '$lib/components/OverrideBanner.svelte';

	interface Props {
		children?: import('svelte').Snippet;
	}

	let { children }: Props = $props();

	const scene = $derived(page.url.pathname === '/' && !page.url.searchParams.has('question'));
</script>

<div class="cockpit">
	<div class="viewport">
		{@render children?.()}
	</div>
	{#if !scene}
		<OverrideBanner />
		<Hud />
	{/if}
</div>
