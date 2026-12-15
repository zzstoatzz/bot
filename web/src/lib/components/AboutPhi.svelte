<script lang="ts">
	import { getActivity, getCapabilities, PHI_HANDLE } from '$lib/api';
	import { latestPost } from '$lib/public-post';
	import ServiceLink from './ServiceLink.svelte';
	import MemorySummary from './MemorySummary.svelte';
	import Orb from './Orb.svelte';

	let viewport: HTMLElement;
	function reveal() {
		if (!expanded) viewport.scrollTo({ top: height, behavior: 'instant' });
	}
	let height = $state(0);
	let width = $state(0);
	let scroll = $state(0);
	const progress = $derived(height ? Math.min(scroll / height, 1) : 0);
	const expanded = $derived(progress > 0.5);
	const diameter = $derived(Math.min(width * 0.65, height * 0.46, 480));
	const small = $derived(Math.min(114, height * 0.14));
	const offset = $derived(progress * (height / 2 + small));
	const scale = $derived(1 - progress * (1 - small / (diameter || 1)));

	const views = ['writing', 'memory', 'tools'] as const;
	let view = $state<typeof views[number]>('writing');
	let post = $state<ReturnType<typeof latestPost>>();
	let tools = $state<ReturnType<typeof loadTools>>();
	const examples = [
		['get_trending', 'follow a story on', 'coral'],
		['relay_eval', 'compare relay coverage on', 'relay-eval'],
		['place_chicken_trade', 'trade with play money on', 'Top Chicken'],
		['web_search', 'search the web'],
		['search_memory', 'recall an earlier conversation'],
		['write_notebook', 'keep a private note'],
		['generate_image', 'generate an image'],
		['publish_blog_post', 'publish an essay'],
	] as const;
	function loadTools() {
		return getCapabilities().then(entries => {
			const names = new Set(entries.filter(item => !item.operator_only).map(item => item.name));
			return examples.filter(([name]) => names.has(name));
		});
	}
	let requested = $state(false);
	async function loadPost() {
		if (requested) return;
		requested = true;
		try {
			post = latestPost(await getActivity());
		} catch {
			requested = false;
		}
	}

	function choose(choice: typeof view) {
		view = choice;
		if (choice === 'tools') tools ??= loadTools();
		if (choice === 'writing' && !post) void loadPost();
	}

	export function capture() {
		return expanded ? view : null;
	}

	export function restore(choice: typeof view) {
		choose(choice);
		viewport.scrollTo({ top: viewport.clientHeight, behavior: 'instant' });
	}

	function toggle() {
		viewport.scrollTo({ top: viewport.scrollTop > height / 2 ? 0 : height });
	}
</script>

<svelte:window onkeydown={event => {
	if (event.key === 'Escape' && expanded && !document.querySelector('dialog[open]')) {
		viewport.querySelector('button')?.focus({ preventScroll: true });
		toggle();
	}
}} />

<main bind:this={viewport} bind:clientHeight={height} bind:clientWidth={width}
	onscroll={() => {
		scroll = viewport.scrollTop;
		if (expanded && view === 'writing' && !requested) void loadPost();
	}}
>
	<div class="stage">
		<div class="orb" style:width={diameter * 1.5 + 'px'}
			style:transform={'translate(-50%, -50%) translateY(' + offset + 'px) scale(' + scale + ')'}>
			<Orb {expanded} {toggle} />
		</div>
	</div>
	<article onfocusin={reveal} id="about" style:padding-top={small * 2 + 'px'}>
		<header>
			<h1>Phi</h1>
			<a href={'https://bsky.app/profile/' + PHI_HANDLE} aria-label={'@' + PHI_HANDLE + ' on Bluesky'}>@{PHI_HANDLE}</a>
		</header>
		<p>an AI in the Atmosphere, a network of apps built on <ServiceLink name="AT Protocol" />.</p>
		<p>ask her a question on <ServiceLink name="delve.town" /> or <ServiceLink name="Bluesky" />.
			she follows stories on <ServiceLink name="coral" /> and saves sources on <ServiceLink name="Semble" />.</p>
		<div role="group" aria-label="explore Phi">
			{#each views as choice}
				<button aria-pressed={view === choice} aria-controls="detail" onclick={() => choose(choice)}>{choice}</button>
			{/each}
		</div>
		<section id="detail" aria-label={view}>
			{#if view === 'memory'}
				<p>Phi keeps private notes and a public library on <ServiceLink name="Semble" />. nearby dots represent related memories.</p>
				<MemorySummary />
				<a class="more" href="/diagnostic">explore her sources</a>
			{:else if view === 'tools'}
				{#await tools}
					<p>checking available tools…</p>
				{:then labels}
					{#if labels?.length}
						<ul>
							{#each labels as [, label, service]}
								<li>{label}{#if service}{' '}<ServiceLink name={service} />{/if}</li>
							{/each}
						</ul>
						<p>a separate policy check reviews public posts and replies.</p>
					{:else}
						<p>no examples available.</p>
					{/if}
				{:catch}
					<p>couldn’t load tools. <button onclick={() => tools = loadTools()}>try again</button></p>
				{/await}
				<a class="more" href="/capabilities">all capabilities</a>
			{:else}
				{#if post}
					<figure>
						<blockquote>{post.text}</blockquote>
						<figcaption>
							<a href={post.url?.startsWith('https://') ? post.url : '/research'}>
								<time datetime={post.time}>{new Date(post.time).toLocaleDateString('en', {month: 'short', day: 'numeric', year: 'numeric'})}</time> on Bluesky
							</a>
						</figcaption>
					</figure>
				{:else}
					<p>Phi can reply in a thread, publish a post or develop a question into an essay.</p>
				{/if}
				<a class="more" href="/research">follow her research</a>
			{/if}
		</section>
	</article>
</main>

<style>
	main {
		position: absolute;
		inset: 0;
		overflow-y: auto;
		overflow-x: hidden;
		scroll-snap-type: y proximity;
		scrollbar-width: none;
		background: black;
		color: #e5e8ec;
		font: 1.0625rem/1.55 var(--font-content);
	}
	.stage, article { scroll-snap-align: start; }
	.stage { height: 100%; position: relative; pointer-events: none; }
	.orb {
		position: absolute;
		left: 50%;
		top: 50%;
		aspect-ratio: 1;
		pointer-events: none;
	}
	.orb :global(button) { pointer-events: auto; }
	article {
		min-height: 100%;
		width: min(30rem, 100% - 44px);
		margin: auto;
		padding-bottom: calc(52px + env(safe-area-inset-bottom));
		overflow-wrap: anywhere;
	}
	header { display: flex; flex-wrap: wrap; align-items: baseline; gap: 0 .85em; }
	h1 { margin: 0; font: 400 1.625rem/1.35 Chicago, monospace; }
	header a { color: var(--text-dim); font-size: .9375rem; text-decoration-color: #747e87; }
	p { margin: .75em 0; text-wrap: pretty; }
	[role=group] { display: flex; flex-wrap: wrap; row-gap: 0; column-gap: clamp(20px, 6vw, 34px); margin: 1.25em 0 .6em; }
	button {
		min-width: 44px; min-height: 44px;
		font: inherit; color: var(--text-dim);
	}
	button[aria-pressed=true] { color: var(--text); text-decoration: underline var(--scan-hot); text-underline-offset: .42em; }
	button:hover, button:focus-visible { color: white; }
	section { color: #d2d5dc; }
	ul { padding-left: 1.1em; }
	li { margin-block: .35em; }
	li::marker { color: var(--text-dim); }
	a { display: inline-flex; align-items: center; min-height: 44px; text-decoration: underline; text-underline-offset: .22em; }
	figure { margin: 0; }
	figcaption a { color: var(--text-dim); font-size: .9375rem; gap: .27em; }
	blockquote { margin: 0; white-space: pre-wrap; text-wrap: pretty; }
	@media (prefers-reduced-motion: no-preference) {
		main { scroll-behavior: smooth; }
	}
	@media (max-width: 360px) {
		main { font-size: 1rem; }
	}
</style>
