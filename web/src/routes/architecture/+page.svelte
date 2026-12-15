<script lang="ts">
	import '$lib/reading.css';
	import { whileVisible } from '$lib/reads';
	import { runtime } from '$lib/runtime.svelte';
	import { getArchitecture, releaseRevision, connections, type Architecture } from '$lib/architecture';
	import { absoluteCT } from '$lib/time';
	import ServiceLink from '$lib/components/ServiceLink.svelte';

	let model = $state.raw<Architecture>();
	let loading = $state(false);
	let failed = $state(false);
	let query = $state('');
	let modulesOpen = $state(false);
	const revision = $derived(model && releaseRevision(model.nodes));
	const health = $derived(runtime.health);
	const labels = $derived(new Map(model?.nodes.map((n) => [n.id, n.label])));
	const matches = $derived(
		modulesOpen
			? (model?.modules.filter((m) =>
					[m.name, ...m.imports].some((name) => name.toLowerCase().includes(query.toLowerCase()))
				) ?? [])
			: []
	);
	const base = $derived(
		revision ? 'https://github.com/zzstoatzz/bot/blob/' + revision + '/' : undefined
	);
	async function refresh() {
		if (loading) return;
		loading = true;
		try {
			model = await getArchitecture();
			failed = false;
		} catch {
			failed = true;
		} finally {
			loading = false;
		}
	}
</script>

<svelte:head
	><title>system · Phi</title><meta
		name="description"
		content="Phi’s current process status, configuration and deployed source."
	/></svelte:head
>
<main class="reading-page system">
	<div class="reading-inner" use:whileVisible={{ read: refresh, interval: 300_000 }}>
		<div class="heading">
			<h1>system</h1>
			<button disabled={loading} onclick={refresh}
				>{loading ? 'reading release…' : 'refresh release'}</button
			>
		</div>
		<div class="columns">
			<section>
				<h2>process</h2>
				{#if health}
					<dl>
						<div>
							<dt>status</dt>
							<dd>{health.status}</dd>
						</div>
						<div>
							<dt>polling</dt>
							<dd>{health.paused ? 'paused' : health.polling_active ? 'active' : 'inactive'}</dd>
						</div>
						<div>
							<dt>last tick at check</dt>
							<dd>
								{health.last_tick_age_s == null
									? 'unknown'
									: Math.round(health.last_tick_age_s) + 's earlier'}
							</dd>
						</div>
					</dl>
					<p>checked {absoluteCT(runtime.checked)}</p>
				{:else}<p role="status">
						{runtime.failed ? 'status unavailable. retrying automatically.' : 'checking status…'}
					</p>{/if}
			</section>
			{#if model}
				<section>
					<h2>configured models</h2>
					<dl>
						<div>
							<dt>main</dt>
							<dd>{model.configuration.main}</dd>
						</div>
						<div>
							<dt>policy</dt>
							<dd>{model.configuration.policy}</dd>
						</div>
						<div>
							<dt>memory</dt>
							<dd>{model.configuration.memory}</dd>
						</div>
					</dl>
					<p>configuration alone can’t verify provider availability.</p>
				</section>
			{/if}
		</div>
		{#if failed}<p role="alert">
				release unavailable. {model ? 'showing the last successful response.' : ''}
				<button onclick={refresh}>retry</button>
			</p>{/if}
		{#if model}
			<section>
				<h2>
					backend release
					{#if revision}<a href={'https://github.com/zzstoatzz/bot/commit/' + revision}
							>{revision.slice(0, 7)}</a
						>{:else}· revision unknown{/if}
				</h2>
				<p>
					read {absoluteCT(model.generatedAt) || 'time unknown'} ·
					<a href="/api/architecture">release data</a>
				</p>
				<details>
					<summary>integrations & policy</summary>
					<p>these settings show what’s configured. no external service is probed.</p>
					<dl>
						<div>
							<dt>Prefect MCP authentication</dt>
							<dd>{model.configuration.prefect ? 'configured' : 'not configured'}</dd>
						</div>
						<div>
							<dt><ServiceLink name="Semble" /> writes</dt>
							<dd>{model.configuration.semble ? 'configured' : 'not configured'}</dd>
						</div>
						<div>
							<dt>etiquette</dt>
							<dd>{model.configuration.etiquette}</dd>
						</div>
					</dl>
				</details>
				<details>
					<summary>{model.skills.length} installed skills</summary>
					<div class="names">
						{#each model.skills as skill}
							{#if base}<a href={base + 'skills/' + encodeURIComponent(skill) + '/SKILL.md'}>{skill}</a
								>{:else}<span>{skill}</span>{/if}
						{:else}<p>no skills listed.</p>{/each}
					</div>
					<a href="/capabilities">explore tools and skills</a>
				</details>
				{#each [{ label: 'entry points', items: model.entryPoints }, { label: 'context functions', items: model.promptBlocks }] as group}
					<details>
						<summary>{group.items.length} {group.label}</summary>
						<div class="names">
							{#each group.items as item}
								{#if base}<a href={base + 'src/bot/agent.py#L' + item.line}>{item.name}</a>{:else}<span
										>{item.name}</span
									>{/if}
							{:else}<p>none found in the packaged source.</p>{/each}
						</div>
					</details>
				{/each}
				<details bind:open={modulesOpen}>
					<summary>{model.modules.length} Python modules</summary>
					<input
						type="search"
						aria-label="find a module or import"
						placeholder="find a module or import"
						bind:value={query}
					/>
					{#each matches as mod}
						<details>
							<summary>{mod.name}</summary>
							{#if base}<a href={base + mod.path}>open source ↗</a>{/if}
							<p>
								{mod.imports.length
									? 'imports · ' + mod.imports.join(', ')
									: 'no internal imports found.'}
							</p>
						</details>
					{:else}<p>no matching modules.</p>{/each}
				</details>
			</section>
			<section>
				<h2>how the parts connect</h2>
				<p>
					people review these descriptions in a versioned manifest. the release inventory comes from
					source code. neither shows the path of a particular run.
				</p>
				<details>
					<summary>{model.nodes.length} components · {model.edges.length} connections</summary>
					{#each model.nodes as node}
						<details>
							<summary>{node.label}{node.status === 'planned' ? ' · planned' : ''}</summary>
							<p>{node.details}</p>
							{#each connections(model, node.id) as edge}
								<p>
									{labels.get(edge.source)} → {labels.get(edge.target)} · {edge.label}{edge.planned
										? ' · planned'
										: ''}
								</p>
							{:else}<p>no reviewed connections listed.</p>{/each}
							{#each node.sources as ref}
								<a class="ref" href={ref.url}>{ref.symbol || ref.path} · {ref.evidence}</a>
							{/each}
						</details>
					{:else}<p>no reviewed components listed.</p>{/each}
				</details>
			</section>
		{/if}
	</div>
</main>

<style>
	.system .reading-inner {
		max-width: 850px;
		overflow-wrap: anywhere;
	}
	.heading,
	dl div {
		display: flex;
		justify-content: space-between;
		align-items: baseline;
		gap: 14px;
	}
	.system h1 {
		font-size: clamp(1.875rem, 4vw, 2.75rem);
	}
	.heading {
		margin-bottom: 10px;
	}
	.heading button {
		min-height: 44px;
	}
	.columns {
		display: grid;
		grid-template-columns: minmax(0, 1fr) minmax(0, 1.4fr);
		gap: clamp(28px, 6vw, 76px);
	}
	.system section {
		margin: 0;
		padding: 24px 0;
	}
	.columns section {
		border: 0;
	}
	.system p {
		color: var(--text-dim);
		margin: 8px 0 14px;
		font-size: 0.92rem;
	}
	dl {
		margin: 10px 0;
	}
	dl div {
		padding: 5px 0;
	}
	dt {
		color: var(--text-mid);
		flex-shrink: 0;
		max-width: 48%;
	}
	dd {
		margin: 0;
		text-align: right;
		min-width: 0;
		font-variant-numeric: tabular-nums;
	}
	.system h2 a {
		font: 0.9rem var(--font-mono);
		margin-left: 6px;
	}
	.system a,
	.system button {
		text-decoration: underline;
		text-underline-offset: 4px;
	}
	summary {
		cursor: pointer;
		min-height: 48px;
		align-content: center;
		color: var(--scan-hot);
	}
	details + details {
		border-top: 1px solid var(--line-dim);
	}
	details details {
		padding-left: 14px;
	}
	.names {
		display: flex;
		flex-wrap: wrap;
		gap: 0 20px;
	}
	.names a,
	.ref {
		display: block;
		min-height: 44px;
		align-content: center;
	}
	input {
		width: 100%;
		min-height: 44px;
		font: inherit;
		color: var(--text);
		background: transparent;
		border: 1px solid var(--line-hot);
		padding: 8px;
	}
	@media (max-width: 760px) {
		.columns {
			display: block;
		}
		.columns section {
			padding: 14px 0;
		}
	}
</style>
