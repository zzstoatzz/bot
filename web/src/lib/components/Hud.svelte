<script lang="ts">
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import HudIdentity from './HudIdentity.svelte';

	const pages = [
		['/', 'Home', 'Home', 'M12 3a9 9 0 1 0 0 18 9 9 0 1 0 0-18M16 8l-2.5 5.5L8 16l2.5-5.5Z'],
		['/research', 'Research', 'Research', 'M3 5q4-2 9 1 5-3 9-1v14q-4-2-9 1-5-3-9-1ZM12 6v14'],
		['/capabilities', 'Capabilities', 'Abilities', 'M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4zM17 14v6m-3-3h6'],
		['/market', 'Market', 'Market', 'M3 18l6-8 4 4 8-10M15 4h6v6'],
		['/architecture', 'System', 'System', 'M12 3l10 5-10 5L2 8ZM2 12l10 5 10-5M2 16l10 5 10-5'],
	];
	const active = $derived(
		page.url.pathname === '/diagnostic' || page.url.pathname === '/diagnostic/'
			? '/'
			: page.url.searchParams.has('question')
				? '/research'
				: page.url.pathname,
	);

	function shortcut(e: KeyboardEvent) {
		if (
			e.altKey ||
			e.metaKey ||
			e.ctrlKey ||
			e.shiftKey ||
			e.defaultPrevented ||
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
		{#each pages as [href,label,short,icon]}
			<a {href} aria-current={active===href?'page':undefined}>
				<svg viewBox="0 0 24 24" aria-hidden="true"><path d={icon}/></svg>
				<span>{label}</span><small>{short}</small>
			</a>
		{/each}
	</nav>
	<a class="operator" href="/operator" aria-current={active==='/operator'?'page':undefined}>
		<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 10h14v11H5zM8 10V7a4 4 0 0 1 8 0v3M12 14v3"/></svg>
		Operator
	</a>
</header>

<style>
	header {
		position: fixed;
		z-index: 10;
		inset: 0 0 auto;
		height: 74px;
		display: grid;
		grid-template-columns: 1fr auto 1fr;
		align-items: center;
		padding: 0 3.5%;
		background: #030710;
		font-family: system-ui, sans-serif;
	}
	nav { display: flex; }
	a {
		display: flex; align-items: center; justify-content: center; gap: 7px;
		min-height: 44px; color: #acbfd0; font-size: 14px;
	}
	nav a { padding: 0 clamp(10px, 1.6vw, 28px); }
	a:hover, a:focus-visible, a[aria-current] { color: white; }
	a[aria-current] { text-shadow: 0 0 14px #86ebff; }
	svg { width: 17px; height: 17px; stroke: currentColor; stroke-width: 1.6; fill: none; }
	small, nav svg { display: none; }
	.operator { justify-self: end; }
	@media (max-width: 1030px) {
		header {
			padding: 0 2%;
		}
		nav a {
			padding: 0 10px;
			letter-spacing: 0.035em;
		}
	}
	@media (max-width: 760px) {
		header {
			display: flex;
			justify-content: space-between;
			height: var(--chrome-top);
			padding: env(safe-area-inset-top) 16px 0;

		}

		nav {
			position: fixed;
			inset: auto 0 0;
			background: #030710;
			padding: 5px 4px calc(6px + env(safe-area-inset-bottom));

			gap: 1px;
		}
		nav a {
			flex: 1;
			min-width: 0;
			padding: 4px 0;
			flex-direction: column;
			gap: 5px;
			min-height: 55px;

		}
		span {
			display: none;
		}
		small,
		nav svg {
			display: block;
		}
		small {
			font-size: clamp(10px, 2.7vw, 12px);
			letter-spacing: 0;
		}
		nav svg {
			width: 21px;
			height: 21px;
		}
	}
</style>
