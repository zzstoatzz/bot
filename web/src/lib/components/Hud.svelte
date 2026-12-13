<script lang="ts">
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import HudIdentity from './HudIdentity.svelte';

	const pages = [
		['/', 'Discovery', 'Map', 'M12 3a9 9 0 1 0 0 18 9 9 0 1 0 0-18M16 8l-2.5 5.5L8 16l2.5-5.5Z'],
		['/research', 'Research', 'Research', 'M3 5q4-2 9 1 5-3 9-1v14q-4-2-9 1-5-3-9-1ZM12 6v14'],
		['/capabilities', 'Tools', 'Tools', 'M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4zM17 14v6m-3-3h6'],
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
		top: 0;
		left: 0;
		right: 0;
		height: 82px;
		padding: 0 4.2%;
		display: grid;
		grid-template-columns: 1fr auto 1fr;
		align-items: center;
		background: linear-gradient(180deg, #030d19ed, #030d1900);
	}
	nav,
	.operator {
		display: flex;
		padding: 5px;
		gap: 2px;
		border-radius: 99px;
		border: 1px solid #a8edff30;
		box-shadow:
			inset 0 1px 0 #e8ffff24,
			0 8px 24px #0002;
		backdrop-filter: blur(24px) saturate(1.5);
		background: linear-gradient(171deg, #80cfff14, #15436912), #061729a3;
	}
	a {
		font: 500 13px var(--font-content);
		color: #b4cad9;
		min-height: 40px;
		display: flex;
		gap: 7px;
		align-items: center;
		justify-content: center;
		padding: 0 18px;
		border-radius: 99px;
		transition:
			background 0.2s,
			color 0.2s;
	}
	a:hover {
		color: white;
		background: #c3f4ff12;
	}
	a[aria-current] {
		background: linear-gradient(170deg, #9ee8fc50, #2f8eae45);
		box-shadow:
			inset 0 1px 1px #edffff88,
			inset 0 -1px 2px #9aeaff4a,
			0 0 16px #62dfff12;
		color: #efffff;
	}
	svg {
		width: 16px;
		height: 16px;
		stroke: currentColor;
		stroke-width: 1.65;
		stroke-linejoin: round;
		stroke-linecap: round;
		fill: none;
	}
	small,
	nav svg {
		display: none;
	}
	.operator {
		justify-self: end;
		padding: 0 16px;
		min-height: 44px;
		gap: 8px;
	}
	@media (max-width: 930px) {
		header {
			padding: 0 2%;
		}
		nav a {
			padding: 0 12px;
		}
	}
	@media (max-width: 760px) {
		header {
			height: var(--chrome-top);
			padding: env(safe-area-inset-top) 18px 0;
			display: flex;
			justify-content: space-between;
			background: #04101ef5;
		}
		nav {
			position: fixed;
			inset: auto 10px calc(10px + env(safe-area-inset-bottom));
			padding: 4px;
			background: #061628d9;
			box-shadow:
				inset 0 1px 0 #ffffff40,
				0 -6px 22px #010a17a8;
		}
		nav a {
			flex: 1;
			min-width: 0;
			padding: 5px 0;
			flex-direction: column;
			gap: 4px;
			min-height: 52px;
		}
		span {
			display: none;
		}
		small,
		nav svg {
			display: block;
		}
		small {
			font-size: 11px;
		}
		nav svg {
			width: 19px;
			height: 19px;
		}
		.operator {
			background: none;
			border: none;
			box-shadow: none;
			padding: 0;
			backdrop-filter: none;
		}
	}
</style>
