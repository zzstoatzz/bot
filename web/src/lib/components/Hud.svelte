<script lang="ts">
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import HudIdentity from './HudIdentity.svelte';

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
	<nav aria-label="Site">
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
		font-size: 14px;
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
			gap: 0;
			font-size: clamp(12px, 3.4vw, 14px);
			background: black;
		}
		nav a { justify-content: center; min-width: 44px; }
	}
</style>
