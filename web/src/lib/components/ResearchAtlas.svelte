<script lang="ts">
	import AtlasPreview from './AtlasPreview.svelte';
	import type { AtlasPreview as Preview } from '$lib/atlas-preview';
	import type { Docket } from '$lib/types';
	import { defaultViewer } from '$lib/clients';

	let { preview, docket, atlasStatus, docketStatus, opening, onExplore }: {
		preview: Preview | null; docket: Docket | null; atlasStatus: string; docketStatus: string;
		opening: boolean; onExplore: (cluster?: number) => void;
	} = $props();
	let selectedId = $state('');
	const selected = $derived(docket?.candidates.find(c => c.id === selectedId) ?? docket?.candidates[0]);
	const center = $derived(selected && preview?.record_cid && preview.record_cid === docket?.atlas_record_cid
		? preview.centers?.[selected.atlas_cluster_fine] : undefined);

	function source(uri: string) {
		const match = /^at:\/\/([^/]+)\/([^/]+)\/([^/]+)$/.exec(uri);
		if (!match) return;
		const [, did, collection, rkey] = match;
		return defaultViewer(collection === 'app.bsky.feed.post' ? 'post' : 'record')
			.url({handle: did, did, collection, rkey});
	}
</script>

<div class="research">
	<header><h1>Phi’s research atlas</h1><a href="/docket">Full docket ↗</a></header>
	<div class="spread">
		<div>
			{#if preview}
				<AtlasPreview {preview} {center} {opening} onclick={() => onExplore(center ? selected?.atlas_cluster_fine : undefined)} />
				{#if selected}<p class="caption">{center ? 'The ring marks this proposal’s cluster.' : 'No matching map position for this proposal.'}</p>{/if}
				<nav aria-label="Compare Coral views"><small>Coral · past week</small>
					<a href="https://coral.waow.tech/history?range=week">Global</a>
					<a href="https://coral.waow.tech/simcluster/history?range=week">SimCluster</a>
					<a href="https://coral.waow.tech/delve/history?range=week">Delve Town</a>
				</nav>
			{:else}<p role="status">{atlasStatus === 'loading' ? 'Loading atlas…' : atlasStatus === 'error' ? 'Atlas could not be loaded.' : 'No atlas published yet.'}</p>{/if}
		</div>
		<div class="story">
			{#if selected && docket}
				<label for="proposal">On the docket · {new Date(docket.generated_at).toLocaleDateString(undefined, {month:'short',day:'numeric'})}</label>
				<select id="proposal" onchange={e => {selectedId = e.currentTarget.value; e.currentTarget.selectedIndex = 0;}}>
					<option value="" disabled selected>Choose a proposal ({docket.candidates.length})</option>
					{#each docket.candidates as item (item.id)}<option value={item.id}>{item.title}</option>{/each}
				</select>
				<h2>{selected.title}</h2>
				<p>{selected.rationale}</p>
				{#if selected.existing_public_anchors.length}
					{#key selected.id}<details><summary>Related public records ({selected.existing_public_anchors.length})</summary>
						<ul>{#each selected.existing_public_anchors as a}
							<li><small>{a.at_uri.includes('/network.cosmik.card/') ? 'Semble card' : a.kind}</small>
							{#if source(a.at_uri)}<a href={source(a.at_uri)} target="_blank" rel="noreferrer">{a.snippet || 'Open record'}</a>
							{:else}{a.snippet || a.at_uri}{/if}</li>
						{/each}</ul>
					</details>{/key}
				{:else}<p class="caption">No related public records in this proposal.</p>{/if}
			{:else}<p role="status">{docketStatus === 'loading' ? 'Loading docket…' : docketStatus === 'error' ? 'Docket could not be loaded.' : 'No proposals on the current docket.'}</p>{/if}
		</div>
	</div>
</div>

<style>
	.research {margin-bottom:36px; padding-bottom:28px; border-bottom:1px solid var(--line-mid)}
	header,.spread {display:flex; justify-content:space-between; align-items:baseline; gap:20px}
	header {margin-bottom:16px}
	.research header h1 {font:500 clamp(28px,4vw,44px)/1.1 var(--font-chrome); color:#fae2c9; letter-spacing:0; text-transform:none}
	header a,summary {display:inline-flex;align-items:center;min-height:44px;color:#a4d9df}
	.spread {display:grid;grid-template-columns:minmax(0,1.2fr) minmax(0,1fr);align-items:start;gap:28px}
	nav {display:flex; align-items:center; flex-wrap:wrap; gap:0 12px; margin-top:8px; border-top:1px solid #31414a}
	nav a {display:inline-flex;align-items:center;min-height:44px;font-size:14px}
	label,small,.caption {color:#aac0c7;font-size:13px}
	select {display:block;width:100%;margin:4px 0 12px;min-height:44px;padding:8px;color:#e9f2f3;background:#122129;border:1px solid #4a6571;border-radius:4px;font:16px var(--font-content);text-overflow:ellipsis}
	.research .story h2 {font:500 24px/1.2 var(--font-chrome);color:#f7d9b8;text-transform:none;letter-spacing:0;overflow-wrap:anywhere}
	.story p,.caption {margin-top:8px}
	summary {display:list-item;align-content:center;cursor:pointer}
	ul {padding:0;list-style:none;margin:0}
	li {padding:8px 0;border-top:1px solid #31414a;overflow-wrap:anywhere}
	small {display:block}
	@media(max-width:720px){.spread {grid-template-columns:minmax(0,1fr);gap:12px}header{gap:8px}header a{white-space:nowrap}}
</style>
