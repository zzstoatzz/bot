<script lang="ts">
	import { services } from '$lib/services';
	let { name }: { name: keyof typeof services } = $props();
</script>

<a href={services[name]}>{name}</a>

<style>
	a {
		color: inherit;
		white-space: nowrap;
		text-decoration: underline;
		text-decoration-color: var(--scan-mid);
		text-underline-offset: .2em;
	}
	a:hover, a:focus-visible { color: var(--scan-hot); text-decoration-thickness: 2px; }
</style>
