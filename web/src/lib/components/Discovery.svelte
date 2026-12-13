<script lang="ts">
	import Visor from './Visor.svelte';
	import { channels, sourceNames, linkedChannels } from '$lib/discovery';

	import { onMount } from 'svelte';
	type MapData = { checked_at: string | null; sources: Record<string, string> };
	let data = $state<MapData | null>(null);
	let failed = $state(false);
	let now = $state(Date.now());
	const age = $derived(
		data?.checked_at ? Math.max(0, Math.floor((now - Date.parse(data.checked_at)) / 60000)) : null,
	);
	const stamp = $derived(
		failed
			? 'Update unavailable'
			: !data
				? 'Checking publication…'
				: age === null
					? 'Waiting for first check'
					: (age >= 180 ? 'Overdue · ' : 'Checked · ') +
						(age < 1 ? 'just now' : age < 60 ? age + ' min ago' : Math.floor(age / 60) + ' h ago'),
	);
	onMount(() => {
		let active = true;
		async function sync() {
			if (document.hidden) return;
			try {
				const res = await fetch('/api/context/map', { cache: 'no-store' });
				if (!res.ok) throw new Error();
				const json = await res.json();
				if (!json || typeof json.sources !== 'object' || !json.sources || Array.isArray(json.sources))
					throw new Error();
				if (active) {
					data = json;
					failed = false;
				}
			} catch {
				if (active) failed = true;
			}
			now = Date.now();
		}
		void sync();
		const tick = setInterval(sync, 60000);
		document.addEventListener('visibilitychange', sync);
		return () => {
			active = false;
			clearInterval(tick);
			document.removeEventListener('visibilitychange', sync);
		};
	});
	let selected = $state(0);
	const node = $derived(channels[selected]);
	const listed = $derived(Object.entries(data?.sources ?? {}));
	const inputs = channels.slice(0, 6);
	const outputs = channels.slice(7);
	const pair = $derived(linkedChannels(selected));

	function branch(i: number, count: number, left: boolean) {
		const y = ((i + 0.5) * 600) / count;
		const target = 300 + (y - 300) * 0.37;
		const start = left ? 0 : 1000;
		const sign = left ? 1 : -1;
		return `M${start},${y} H${start+sign*90} L${start+sign*(90+Math.abs(y-target))},${target} H${start+sign*410}`;
	}
</script>

<svelte:head>
	<title>Phi · Discovery</title>
	<meta name="description" content="Explore how Phi discovers sources, follows connections in Semble, keeps notes and decides what to share."/>
</svelte:head>

{#snippet channel(i: number)}
	{@const entry = channels[i]}
	<button class="channel" aria-pressed={i===selected} onclick={()=>selected=i} class:linked={pair.includes(i)}>
		<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.55" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
			<path d={entry.icon}/>
		</svg>
		{entry.name}
	</button>
{/snippet}

<main class="discovery">
	<div class="surface">
		<div class="heading">
			<h1>How Phi reads</h1>
			<p>Choose a source or destination to follow a possible path.</p>
		</div>
		<div class="chart">
			<svg class="wires" viewBox="0 0 1000 600" preserveAspectRatio="none" aria-hidden="true">
				{#each [inputs,outputs] as side,s}
					{#each side as _,i}
						{@const active = pair.includes(s===0?i:i+7)}
						<path d={branch(i,side.length,s===0)} class:active />
						{#if active}
							<path d={branch(i,side.length,s===0)} class="spark" class:reverse={s===1} />
						{/if}
					{/each}
				{/each}
			</svg>
			<div class="stack incoming" role="group" aria-label="Sources">
				<h2>Discover</h2>
				{#each inputs as _,i}{@render channel(i)}{/each}
			</div>
			<button class="core" title="How Phi investigates" onclick={()=>selected=6} aria-pressed={selected===6} aria-label="How Phi investigates"><Visor {selected} /></button>
			<div class="stack outgoing" role="group" aria-label="Destinations">
				<h2>Keep or share</h2>
				{#each outputs as _,i}{@render channel(i+7)}{/each}
			</div>
		</div>
		<section class="detail" aria-live="polite" aria-atomic="true">
			<div class="subject">
				<span>{node.name} <b>·</b> {node.type}</span>
				<h2>{node.title}</h2>
			</div>
			<p>{node.text}</p>
			<div class="more">
				{#if selected === 0 || selected === 7}
					<a href="https://semble.so/profile/phi.zzstoatzz.io" target="_blank" rel="noreferrer">Phi’s Semble ↗</a>
				{/if}
				<a href={'https://github.com/zzstoatzz/bot/blob/main/src/bot/'+node.path} target="_blank" rel="noreferrer">Source code ↗</a>
			</div>
		</section>
		<details class="registry">
			<summary>
				<span>Context directory {#if listed.length}<b>{listed.length}</b>{/if}</span>
				<small class:warn={failed || age===null || age>=180}>Likes pool · {stamp}</small>
			</summary>
			<p>The diagram describes possible connections. These are the inputs registered for individual runs. The public directory excludes prompt text, read history and notebook contents.</p>
			<div class="bindings">
				{#each listed as [name, source]}
					<div class:related={node.binding===name}><strong>{sourceNames[name] ?? name.replaceAll('_',' ')}</strong><span>{source.replaceAll('_',' ')}</span></div>
				{/each}
			</div>
			{#if data?.checked_at}
				<p>Dagster last published the likes pool on {new Date(data.checked_at).toLocaleString()}. Hub stops serving the pool after three hours without a successful check.</p>
			{/if}
			<a href="https://github.com/zzstoatzz/my-prefect-server/blob/main/hub_dagster/context.py">Dagster definitions ↗</a>
			<a href="/api/context/map">Public data ↗</a>
		</details>
	</div>
</main>

<style>
	.discovery {
		position: absolute;
		inset: 0;
		overflow: auto;
		padding: clamp(98px, 12vh, 146px) 5% 48px;
		scrollbar-width: thin;
	}
	.surface {
		width: min(1060px, 100%);
		margin: auto;
	}
	h1,
	h2,
	p {
		margin: 0;
		font-weight: 400;
	}
	.heading {
		text-align: center;
	}
	h1 {
		font-size: clamp(32px, 3.4vw, 56px);
		line-height: 1.1;
		font: 600 clamp(24px, 3vw, 42px)/1.12 var(--font-chrome);
		text-transform: uppercase;
		letter-spacing: 0.085em;
		text-shadow: 0 0 18px #55d5ff80;
		color: #f1fbff;
	}
	.heading p {
		font-size: 14px;
		color: #a7c4d8;
		margin-top: 10px;
	}
	.chart {
		position: relative;
		display: flex;
		align-items: center;
		justify-content: space-between;
		height: clamp(342px, 47vh, 530px);
		margin: 34px 0 18px;
		--side: 21%;
	}
	.stack {
		position: relative;
		width: var(--side);
		height: 100%;
		display: grid;
		grid-template-rows: repeat(6, 1fr);
		align-items: center;
	}
	.outgoing {
		grid-template-rows: repeat(3, 1fr);
	}
	.stack h2 {
		position: absolute;
		top: -17px;
		left: 12px;
		font-size: 12px;
		letter-spacing: 0.04em;
		color: #92b6cd;
	}
	.channel,
	.core {
		background: transparent;
		border: none;
		padding: 0;
		display: flex;
		align-items: center;
		color: #c2ddec;
		font: 480 15px var(--font-content);
		letter-spacing: -0.01em;
		text-transform: none;
	}
	.channel {
		width: 100%;
		min-height: 46px;
		height: min(84%, 54px);
		position: relative;
		padding: 0 16px;
		gap: 13px;
		background: linear-gradient(95deg, #1b5b7b8c, #0a263db3);
		clip-path: polygon(
			0 0,
			calc(100% - 10px) 0,
			100% 10px,
			100% 100%,
			10px 100%,
			0 calc(100% - 10px)
		);
		font-family: var(--font-chrome);
		border-block: 1px solid #55bbdf60;
		border-left: 3px solid #46b9df;
		transition:
			background 0.22s,
			border-color 0.22s;
	}
	.channel::after {
		content: '';
		position: absolute;
		right: 4px;
		width: 5px;
		height: 5px;
		box-sizing: border-box;
		border: 1px solid #71bcda;
		background: #102339;
		transform: rotate(45deg);
	}
	.outgoing .channel::after {
		left: 3px;
		right: auto;
	}
	.channel.linked::after {
		background: #ffdb93;
		border-color: #fff1c7;
		box-shadow: 0 0 12px #ffc070;
	}
	.channel svg {
		width: 21px;
		flex-shrink: 0;
		color: #88cce3;
	}
	.channel.linked,
	.channel:hover {
		background: #4acafa0d;
		color: #eaffff;
		border-color: #7fe4ff29;
	}
	.channel[aria-pressed='true'] {
		background: linear-gradient(105deg, #99541a95, #3c281ac9);
		border-color: #ffbb47;
		color: #ffe4a7;
		box-shadow: inset 0 0 14px #ffa12533;
	}
	.channel:focus-visible {
		background: #246389;
	}
	.channel[aria-pressed='true'] svg {
		color: #ffce8e;
	}
	.wires {
		position: absolute;
		inset: 0 var(--side);
		width: calc(100% - 2 * var(--side));
		height: 100%;
		overflow: visible;
	}
	.wires path {
		vector-effect: non-scaling-stroke;
		stroke: #76cee960;
		stroke-width: 1;
		fill: none;
	}
	.wires .active {
		stroke: #f4c886;
		stroke-width: 1.3;
		filter: drop-shadow(0 0 4px #ffa96099);
	}
	.wires .spark {
		stroke: #fff7da;
		stroke-width: 2.5;
		stroke-dasharray: 8 360;
		animation: travel 3.5s linear infinite;
	}
	.wires .reverse {
		animation-direction: reverse;
	}
	@keyframes travel {
		to {
			stroke-dashoffset: -368;
		}
	}
	.core {
		position: absolute;
		left: 50%;
		top: 50%;
		transform: translate(-50%, -50%);
		width: min(44%, clamp(350px, 49vh, 560px));
		border-radius: 50%;
		transition: filter 0.3s;
	}
	.core:hover,
	.core[aria-pressed='true'] {
		filter: brightness(1.2);
	}
	.detail {
		background: var(--glass);
		border: 1px solid #99dcf73b;
		box-shadow: var(--sheen);
		backdrop-filter: blur(22px);
		border-block: 2px solid #62bce9ad;
		clip-path: polygon(
			0 0,
			calc(100% - 26px) 0,
			100% 26px,
			100% 100%,
			26px 100%,
			0 calc(100% - 26px)
		);
		padding: 24px 30px;
		display: grid;
		grid-template-columns: 1fr 2fr auto;
		align-items: center;
		gap: 28px;
	}
	.subject span {
		display: block;
		color: #8fe3ff;
		font-size: 12px;
		margin-bottom: 5px;
	}
	.subject b {
		color: #ffc077;
	}
	.subject h2 {
		font-size: 23px;
		line-height: 1.18;
		font-family: var(--font-chrome);
	}
	.detail p,
	.registry p {
		font-size: 16px;
		line-height: 1.55;
		color: #c0d4df;
	}
	.detail a,
	.registry a {
		display: inline-flex;
		align-items: center;
		min-height: 44px;
		color: #9be7ff;
		font-size: 13px;
	}
	a:hover {
		text-decoration: underline;
	}
	.registry {
		margin: 12px 10px;
		color: var(--text-mid);
	}
	.registry summary {
		display: flex;
		align-items: center;
		gap: 12px;
		cursor: pointer;
		min-height: 48px;
		font-size: 14px;
	}
	summary::after {
		content: '+';
		font-size: 20px;
	}
	.registry[open] summary::after {
		content: '−';
	}
	summary::-webkit-details-marker {
		display: none;
	}
	summary b {
		font-weight: 400;
		margin-left: 4px;
		color: #88c8e7;
	}
	small {
		margin-left: auto;
		font-size: 12px;
		color: var(--text-dim);
	}
	small.warn {
		color: var(--warn-hot);
	}
	.bindings {
		display: grid;
		grid-template-columns: repeat(auto-fit, minmax(230px, 1fr));
		gap: 0 30px;
		margin: 18px 0 24px;
	}
	.bindings div {
		display: flex;
		justify-content: space-between;
		border-bottom: 1px solid var(--line-dim);
		padding: 10px 0;
		gap: 10px;
	}
	.more {
		display: flex;
		flex-wrap: wrap;
		gap: 0 18px;
	}
	@media (min-width: 761px) {
		.more {
			display: grid;
			min-width: 96px;
		}
		.detail .more a {
			min-height: 32px;
		}
	}
	.bindings .related strong {
		color: var(--hud-hot);
	}
	.bindings strong {
		font-weight: 450;
		color: var(--text);
	}
	.registry a {
		margin-right: 20px;
	}
	@media (max-width: 980px) {
		.chart {
			--side: 24%;
		}
		.channel {
			font-size: 14px;
			gap: 9px;
			padding: 0 10px;
		}
		.detail {
			gap: 16px;
			padding: 20px;
		}
	}
	@media (max-width: 760px) {
		.discovery {
			bottom: var(--chrome-bottom);
			padding: calc(var(--chrome-top) + 20px) 14px 20px;
		}
		.heading p {
			font-size: 13px;
			margin: 8px auto 0;
			max-width: 29ch;
		}
		.chart {
			--side: 29%;
			height: clamp(278px, 34vh, 340px);
			margin: 34px 0 8px;
		}
		.channel {
			font-size: clamp(11px, 3.32vw, 14px);
			padding: 0 4px;
			gap: 4px;
			text-align: left;
			justify-content: center;
			line-height: 1.3;
		}
		.channel::after,
		.channel svg {
			display: none;
		}
		.stack h2 {
			font-size: 11px;
			left: 3px;
			white-space: nowrap;
		}
		.core {
			width: 47%;
		}
		.detail {
			display: block;
			padding: 18px 20px 8px;
		}
		.detail h2 {
			font-size: 21px;
		}
		.detail p {
			font-size: 14px;
			margin-top: 8px;
		}
		.registry summary {
			font-size: 13px;
			gap: 4px;
			flex-wrap: wrap;
		}
		.registry small {
			font-size: 11px;
		}
		.registry {
			margin-inline: 2px;
		}
	}
	@media (prefers-reduced-motion: reduce) {
		.wires .spark {
			animation: none;
		}
	}
</style>
