<script lang="ts">
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import HudIdentity from './HudIdentity.svelte';

	const pages = [
		['/', 'Discovery', 'Map', 'M12 3a9 9 0 1 0 0 18 9 9 0 1 0 0-18M16 8l-2.5 5.5L8 16l2.5-5.5Z'],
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
		background: linear-gradient(#010912 0%, #03111df2 66%, #04152266);
	}
	header::after {
		content: '';
		position: absolute;
		inset: auto 0 -5px;
		height: 17px;
		background: linear-gradient(90deg, #236888, #86e7ff, #297298 42%, #297298 58%, #86e7ff, #236888);
		clip-path: polygon(
			0 0,
			16% 0,
			18% 80%,
			82% 80%,
			84% 0,
			100% 0,
			100% 25%,
			84.2% 25%,
			82.2% 100%,
			17.8% 100%,
			15.8% 25%,
			0 25%
		);
		opacity: 0.78;
	}
	nav {
		display: flex;
		gap: 4px;
	}
	a {
		display: flex;
		justify-content: center;
		align-items: center;
		color: #99cada;
		min-height: 44px;
		gap: 8px;
		font: 600 clamp(12px, 1.1vw, 16px) var(--font-chrome);
		text-transform: uppercase;
		letter-spacing: 0.07em;
	}
	nav a {
		padding: 0 clamp(10px, 1.4vw, 26px);
		background: linear-gradient(#112f4100, #1d506b77);
		border-bottom: 2px solid #3889b3;
		clip-path: polygon(10px 0, 100% 0, calc(100% - 10px) 100%, 0 100%);
	}
	a:hover,
	a:focus-visible {
		background-color: #246180;
		color: white;
		outline-offset: -4px;
	}
	a[aria-current] {
		color: #ffd990;
		background: linear-gradient(#a9560d0d, #da7c234d);
		border-color: #ffad38;
		text-shadow: 0 0 9px #ff9e32;
	}
	svg {
		width: 17px;
		height: 17px;
		stroke: currentColor;
		stroke-width: 1.7;
		stroke-linejoin: bevel;
		fill: none;
	}
	small,
	nav svg {
		display: none;
	}
	.operator {
		justify-self: end;
		font-size: 13px;
	}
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
			background: #03101e;
		}
		header::after {
			height: 7px;
		}
		nav {
			position: fixed;
			inset: auto 0 0;
			background: #03111efa;
			padding: 5px 4px calc(6px + env(safe-area-inset-bottom));
			border-top: 1px solid #499fc2;
			gap: 1px;
		}
		nav a {
			flex: 1;
			min-width: 0;
			padding: 4px 0;
			flex-direction: column;
			gap: 5px;
			min-height: 55px;
			clip-path: polygon(6px 0, 100% 0, calc(100% - 6px) 100%, 0 100%);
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
