<script lang="ts">
	import { services } from '$lib/services';
	import library from '$lib/marks/semble.ico';
	import coral from '$lib/marks/coral.svg';
	import delve from '$lib/marks/delve.png';
	import bluesky from '$lib/marks/bluesky.png';
	import chicken from '$lib/marks/chicken.svg';
	import at from '$lib/marks/atproto.ico';
	const icons: Partial<Record<keyof typeof services, string>> = {
		Semble: library,
		coral,
		'delve.town': delve,
		Bluesky: bluesky,
		'Top Chicken': chicken,
		'AT Protocol': at
	};
	let { name }: { name: keyof typeof services } = $props();
</script>

<a href={services[name]}
	>{#if icons[name]}<img alt="" src={icons[name]} width="16" height="16" />{/if}{name === 'Semble'
		? 'semble.so'
		: name}</a
>

<style>
	img {
		vertical-align: -0.14em;
		margin-right: 0.28em;
		width: 0.98em;
		height: 0.98em;
		border-radius: 3px;
	}
	a {
		color: inherit;
		white-space: nowrap;
		text-decoration: underline;
		text-decoration-color: var(--scan-mid);
		text-underline-offset: 0.2em;
	}
	a:hover,
	a:focus-visible {
		color: var(--scan-hot);
		text-decoration-thickness: 2px;
	}
</style>
