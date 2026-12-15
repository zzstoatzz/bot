<script lang="ts">
	import ServiceLink from '$lib/components/ServiceLink.svelte';
	import { whileVisible } from '$lib/reads';
	import Orb from './Orb.svelte';
	import { channels, sourceNames, linkedChannels } from '$lib/discovery';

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
	async function sync() {
		if (document.hidden) return;
		try {
			const res = await fetch('/api/context/map', { cache: 'no-store' });
			if (!res.ok) throw new Error();
			const json = await res.json();
			if (!json || typeof json.sources !== 'object' || !json.sources || Array.isArray(json.sources))
				throw new Error();
			data = json;
			failed = false;
		} catch {
			failed = true;
		}
		now = Date.now();
	}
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
		return `M${start},${y} C${start+sign*290},${y} ${start+sign*240},${target} 500,300`;
	}
</script>

<svelte:head>
	<title>Phi · Discovery</title>
	<meta name="description" content="explore how Phi discovers sources, follows connections in semble.so, keeps notes and decides what to share."/>
</svelte:head>

{#snippet channel(i: number)}
	{@const entry = channels[i]}
	<button class="channel" aria-pressed={i===selected} onclick={()=>selected=i} class:linked={pair.includes(i)}>
		<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.55" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
			<path d={entry.icon}/>
		</svg>
		{entry.name.replace('Semble','semble.so')}
	</button>
{/snippet}

<main class="discovery">
	<div class="surface" id="reading">
		<div class="heading">
			<h1>how Phi reads</h1>
			<p>choose a source or destination to follow a possible path.</p>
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
				<h2>discover</h2>
				{#each inputs as _,i}{@render channel(i)}{/each}
			</div>
			<button class="core" title="how Phi investigates" onclick={()=>selected=6} aria-pressed={selected===6} aria-label="how Phi investigates"><Orb /></button>
			<div class="stack outgoing" role="group" aria-label="Destinations">
				<h2>keep or share</h2>
				{#each outputs as _,i}{@render channel(i+7)}{/each}
			</div>
		</div>
		<section class="detail" aria-live="polite" aria-atomic="true">
			<div class="subject">
				<span>
					{#if node.name === 'Semble' || node.name === 'Semble cards'}<ServiceLink name="Semble" />{node.name === 'Semble cards' ? ' cards' : ''}
					{:else if node.name === 'Bluesky'}<ServiceLink name="Bluesky" />
					{:else if node.name === 'coral'}<ServiceLink name="coral" />
					{:else}{node.name}{/if} <b>·</b> {node.type}</span>
				<h2>{node.title}</h2>
			</div>
			{#if node.name === 'coral'}
				<p>Phi compares what’s getting attention on <ServiceLink name="Bluesky" /> and <ServiceLink name="delve.town" />, then traces a story back to its sources.</p>
			{:else}
				<p>{node.text}</p>
			{/if}
			<div class="more">
				<a href={'https://github.com/zzstoatzz/bot/blob/main/src/bot/'+node.path} target="_blank" rel="noreferrer">source code ↗</a>
			</div>
		</section>
		<details class="registry">
			<summary>
				<span>context directory {#if listed.length}<b>{listed.length}</b>{/if}</span>
			</summary>
			<p use:whileVisible={{read: sync}}><small class:warn={failed || age===null || age>=180}>Likes pool · {stamp}</small></p>
			<p>the diagram describes possible connections. these are the inputs registered for individual runs. the public directory excludes prompt text, read history and notebook contents.</p>
			<div class="bindings">
				{#each listed as [name, source]}
					<div class:related={node.binding===name}><strong>{sourceNames[name]?.replace('Semble','semble.so') ?? name.replaceAll('_',' ')}</strong><span>{source.replaceAll('_',' ')}</span></div>
				{/each}
			</div>
			{#if data?.checked_at}
				<p>Dagster last published the likes pool on {new Date(data.checked_at).toLocaleString()}. Hub stops serving the pool after three hours without a successful check.</p>
			{/if}
			<a href="https://github.com/zzstoatzz/my-prefect-server/blob/main/hub_dagster/context.py">Dagster definitions ↗</a>
			<a href="/api/context/map">public data ↗</a>
		</details>
	</div>
</main>

<style>
	.discovery {
		position: absolute; inset: 0; overflow: auto; scrollbar-width: none;
		background: black;
	}
	h1, h2, p { margin: 0; font-weight: 400; }
	.surface { width: min(980px, 92%); margin: auto; min-height: 100%; padding: calc(var(--chrome-top) + 24px) 0 52px; }
	.heading { text-align: center; }

	.heading p { color: #aec1d2; margin-top: 6px; }
	.chart { position: relative; display: flex; align-items: center; justify-content: space-between;
		height: clamp(290px, 40vh, 400px); margin: 45px 0 20px; --side: 23%; }
	.stack { position: relative; width: var(--side); height: 100%; display: grid; align-items: center; }
	.stack h2 { position: absolute; top: -22px; left: 14px; font-size: 13px; color: #92b6cd; }
	.channel, .core {
		background: black; border: none; display: flex; align-items: center;
		color: #afc3d4; font: inherit; letter-spacing: normal; text-transform: none;
	}
	.channel { min-height: 44px; padding: 0 14px; gap: 12px; }
	.channel svg { width: 19px; flex: none; }
	.channel.linked, .channel:hover, .core:hover { color: var(--scan-hot); }
	.channel[aria-pressed=true] { color: white; font-weight: 600; }
	.wires { position: absolute; left: var(--side); width: calc(100% - 2 * var(--side)); height: 100%; }
	.wires path {
		vector-effect: non-scaling-stroke;
		stroke: #76cee960;
		stroke-width: 1;
		fill: none;
	}
	.wires .active {
		stroke: var(--scan-hot);
		stroke-width: 1.3;
		filter: drop-shadow(0 0 4px #9bead960);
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
		width: min(22%, 162px); aspect-ratio: 1; border-radius: 50%; padding: 0;
		justify-content: center; font-size: clamp(26px,4vw,50px); font-weight: 300;

	}
	.detail {
		border-block: 1px solid var(--line-dim);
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
		font: 20px var(--font-chrome);
		line-height: 1.18;

	}
	.detail p,
	.registry p {
		font-size: 14px;
		line-height: 1.55;
		color: #c0d4df;
	}
	.detail a,
	.registry a {
		display: inline-flex;
		align-items: center;
		min-height: 44px;
		color: var(--scan-hot);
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
		grid-template-columns: repeat(auto-fit, minmax(min(100%, 320px), 1fr));
		gap: 0 30px;
		margin: 18px 0 24px;
	}
	.bindings div {
		display: flex;
		justify-content: space-between;
		border-bottom: 1px solid var(--line-dim);
		padding: 10px 0;
		gap: 10px; overflow-wrap: anywhere;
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
			min-height: 44px;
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
		}
		.heading p {
			font-size: 13px;
			margin: 8px auto 0;
			max-width: 29ch;
		}
		.chart {
			--side: 33%;
			height: clamp(278px, 34vh, 340px);
			margin: 34px 0 8px;
		}
		.channel {
			font-size: clamp(13px, 3.5vw, 15px);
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
			font-size: 13px;
			left: 3px;
			white-space: nowrap;
		}
		.core {
			width: 24%;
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
			font-size: 13px;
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
