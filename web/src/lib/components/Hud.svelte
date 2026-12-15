<script lang="ts">
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import HudIdentity from './HudIdentity.svelte';

	let { navHeight = $bindable(0) }: { navHeight: number } = $props();
	const pages = [
		['/research', 'research'],
		['/diagnostic', 'sources'],
		['/capabilities', 'tools'],
		['/market', 'market'],
		['/architecture', 'system'],
	];
	const active = $derived(page.url.searchParams.has('question') ? '/research' : page.url.pathname.replace(/\/$/, ''));

	function shortcut(e: KeyboardEvent) {
		if (
			e.altKey ||
			e.metaKey ||
			e.ctrlKey ||
			e.shiftKey ||
			e.defaultPrevented ||
			document.querySelector('dialog[open]') ||
			(e.target instanceof HTMLElement && e.target.closest('input,textarea,select,[contenteditable]'))
		)
			return;
		const key = ['', '/research', '/capabilities', '/market', '/architecture', '/diagnostic'][
			Number(e.key)
		];
		if (key) goto(key);
	}
</script>

<svelte:window onkeydown={shortcut} />
<header class="cockpit-header">
	<HudIdentity />
	<nav bind:clientHeight={navHeight} aria-label="site">
		{#each pages as [href, label]}
			<a {href} aria-current={active === href ? 'page' : undefined}>{label}</a>
		{/each}
	</nav>
	<a href="/operator" aria-current={active === '/operator' ? 'page' : undefined}>operator</a>
</header>

<style>
	header {
		position: fixed;
		inset: 0 0 auto;
		z-index: 10;
		display: flex;
		align-items: center;
		justify-content: space-between;
		height: var(--chrome-top);
		padding: env(safe-area-inset-top) max(4%, (100% - 1100px) / 2) 0;
		background: black;
		font-size: .9375rem;
	}
	nav { display: flex; gap: clamp(16px, 3vw, 36px); }
	a { display: inline-flex; align-items: center; min-height: 44px; color: var(--text-dim); }
	a:is(:hover, [aria-current]) { color: var(--scan-hot); text-decoration: underline; text-underline-offset: 7px; }
	@media (max-width: 760px) {
		header { padding-inline: 14px 20px; }
		nav {
			position: fixed;
			inset: auto 0 0;
			justify-content: space-evenly;
			padding: 3px 4px calc(4px + env(safe-area-inset-bottom));
			gap: 0 10px;
			flex-wrap: wrap;
			font-size: clamp(.8125rem, 3.7vw, .9375rem);
			background: black;
		}
		nav a { justify-content: center; min-width: 44px; flex-shrink: 0; }
	}
</style>
