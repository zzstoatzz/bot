<script lang="ts">
	import '@fontsource/oxanium/latin-600.css';
	import '@fontsource/oxanium/latin-500.css';
	import '@fontsource/chakra-petch/latin-400.css';
	import '@fontsource/chakra-petch/latin-500.css';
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
