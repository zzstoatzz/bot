<script lang="ts">
	import '@fontsource/oxanium/latin-600.css';
	import '@fontsource/oxanium/latin-500.css';
	import '@fontsource/chakra-petch/latin-400.css';
	import '@fontsource/chakra-petch/latin-500.css';
	import '../app.css';
	import { onMount } from 'svelte';
	import Hud from '$lib/components/Hud.svelte';
	import OverrideBanner from '$lib/components/OverrideBanner.svelte';

	interface Props {
		children?: import('svelte').Snippet;
	}

	let { children }: Props = $props();

	onMount(() => {
		document.getElementById('boot')?.remove();
		document.getElementById('boot-note')?.remove();
	});
</script>

<div class="cockpit">
	<OverrideBanner />
	<div class="viewport">
		{@render children?.()}
	</div>
	<Hud />
</div>
