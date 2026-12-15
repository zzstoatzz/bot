<script lang="ts">
	import { whileVisible } from '$lib/reads';
	import { page } from '$app/state';
	import AtlasPreview from './AtlasPreview.svelte';
	import type { AtlasPreview as Preview } from '$lib/atlas-preview';
	import type { Docket, DocketCandidate } from '$lib/types';
	import { PHI_DID, PHI_HANDLE } from '$lib/api';
	import { defaultViewer } from '$lib/clients';

	let {
		readQuestions, readPreview, preview,
		docket,
		atlasStatus,
		docketStatus,
		onExplore,
	}: {
		readQuestions: () => Promise<void>;
		readPreview: () => Promise<void>;
		preview: Preview | null;
		docket: Docket | null;
		atlasStatus: string;
		docketStatus: string;
		onExplore: (cluster?: number) => void;
	} = $props();

	let showQuestions = $state(false);
	const questionId = $derived(page.url.searchParams.get('question'));
	const current = $derived(
		questionId
			? docket?.candidates.find((c) => c.id === questionId)
			: docket?.candidates[0],
	);
	type Saved = {
		candidate: DocketCandidate;
		generated_at: string;
		atlas_record_cid: string;
	};
	let saved = $state<Saved | null>(null);
	let lookup = $state('');
	$effect(() => {
		const key = questionId;
		saved = null;
		lookup = '';
		if (!key || current || docketStatus === 'loading') return;
		const request = new AbortController();
		lookup = 'Loading question…';
		fetch('/api/research/' + encodeURIComponent(key), {
			signal: request.signal,
		})
			.then(async (response) => {
				if (!response.ok)
					throw new Error(
						response.status === 404
							? 'This question could not be found.'
							: 'This question could not be loaded.',
					);
				const snapshot: Saved = await response.json();
				if (!request.signal.aborted) saved = snapshot;
			})
			.catch((error) => {
				if (!request.signal.aborted) lookup = error.message;
			});
		return () => request.abort();
	});
	const selected = $derived(
		current ?? (saved?.candidate.id === questionId ? saved.candidate : null),
	);
	const edition = $derived(current ? docket : saved);
	const center = $derived(
		selected &&
			preview?.record_cid &&
			preview.record_cid === edition?.atlas_record_cid
			? preview.centers?.[selected.atlas_cluster_fine]
			: undefined,
	);

	function source(uri: string) {
		const match = /^at:\/\/([^/]+)\/([^/]+)\/([^/]+)$/.exec(uri);
		if (!match) return;
		const [, did, collection, rkey] = match;
		const kind =
			collection === 'app.bsky.feed.post'
				? 'post'
				: collection === 'app.greengale.document'
					? 'blog'
					: 'record';
		return defaultViewer(kind).url({
			handle: kind === 'blog' && did === PHI_DID ? PHI_HANDLE : did,
			did,
			collection,
			rkey,
		});
	}

	function recordKind(uri: string, fallback: string) {
		if (uri.includes('/network.cosmik.card/')) return 'Semble card';
		if (uri.includes('/app.greengale.document/')) return 'Blog entry';
		return fallback;
	}
</script>

<div use:whileVisible={{read: readQuestions}} class="research">
	<h1>Research</h1>
	{#if docket?.candidates.length}
		<button class="question-toggle" aria-expanded={showQuestions} aria-controls="questions"
			onclick={() => showQuestions = !showQuestions}>
			{showQuestions ? 'Hide questions' : 'Browse questions'} ({docket.candidates.length})
		</button>
	{/if}
	<div class="spread">
		<nav
			id="questions" class:collapsed={!showQuestions && docket?.candidates.length}
			class="questions"
			aria-label="Current questions"
		>
			<h2>Current questions</h2>
			{#each docket?.candidates ?? [] as item (item.id)}
				<a
					href={'/research?question=' + encodeURIComponent(item.id)}
					onclick={() => showQuestions = false}
					data-sveltekit-noscroll
					aria-current={selected?.id === item.id ? 'page' : undefined}
					>{item.title}</a
				>
			{/each}
			{#if !docket?.candidates.length}<p role="status">
					{docketStatus === 'loading'
						? 'Loading questions…'
						: docketStatus === 'error'
							? 'Questions could not be loaded.'
							: 'No current questions.'}
				</p>{/if}
		</nav>
		<article aria-label="Selected question">
			{#if selected && edition}
				{#key selected.id}
					<small
						>{current ? 'Proposed' : 'Archived question'} · {new Date(
							edition.generated_at,
						).toLocaleDateString(undefined, {
							month: 'short',
							day: 'numeric',
							year: 'numeric',
						})}</small
					>
					<h2>
						<a
							class="permalink"
							href={'/research?question=' + encodeURIComponent(selected.id)}
							data-sveltekit-noscroll>{selected.title}</a
						>
					</h2>
					<p>{selected.rationale}</p>
					{#if selected.related_tags.length}<p class="meta">
							{selected.related_tags.join(' · ')}
						</p>{/if}
					{#if selected.suggested_shape}<small
							>Suggested form · {selected.suggested_shape}</small
						>{/if}
					<details>
						<summary
							>Evidence behind this question ({selected.private_evidence
								.length})</summary
						>
						<ul>
							{#each selected.private_evidence as e}<li>
									{e.snippet}<small>{e.kind} · {e.atlas_point_id}</small>
								</li>{/each}
						</ul>
					</details>
					<details>
						<summary
							>Related public records ({selected.existing_public_anchors
								.length})</summary
						>
						<ul>
							{#each selected.existing_public_anchors as a}
								<li>
									<small>{recordKind(a.at_uri, a.kind)}</small>
									{#if source(a.at_uri)}<a
											href={source(a.at_uri)}
											target="_blank"
											rel="noreferrer">{a.snippet || a.at_uri}</a
										>{:else}{a.snippet || a.at_uri}{/if}
								</li>
							{/each}
						</ul>
					</details>
					{#if selected.citations?.length}
						<h3>Work citing this question</h3>
						<ul>
							{#each selected.citations as item}<li>
									<small>{recordKind(item.at_uri, 'Record')}</small><a
										href={source(item.at_uri)}>{item.label}</a
									>
								</li>{/each}
						</ul>
					{:else}<p class="meta">
							No saved note or essay has been linked to this question yet.
						</p>{/if}
				{/key}
			{:else if questionId}<p role="status">
					{lookup || 'Loading question…'}
				</p>{/if}
			{#if docketStatus !== 'loading'}
			<div use:whileVisible={{read: readPreview, interval: 300_000}}>
			{#if preview}
				<h3>Memory map</h3>
				<AtlasPreview
					{preview}
					{center}
					onclick={() =>
						onExplore(center ? selected?.atlas_cluster_fine : undefined)}
				/>
				{#if selected}<small
						>{center
							? 'The ring marks this question’s cluster.'
							: 'This question has no matching position on the current map.'}</small
					>{/if}
			{:else}<p role="status">
					{atlasStatus === 'loading'
						? 'Loading map…'
						: atlasStatus === 'error'
							? 'Map could not be loaded.'
							: 'No map published yet.'}
				</p>{/if}
			</div>
			{/if}
			<nav class="coral" aria-label="Compare Coral views">
				<small>Coral · past week</small>
				<a href="https://coral.waow.tech/history?range=week">Global</a>
				<a href="https://coral.waow.tech/simcluster/history?range=week"
					>SimCluster</a
				>
				<a href="https://coral.waow.tech/delve/history?range=week">Delve Town</a
				>
			</nav>
		</article>
	</div>
</div>

<style>
	.question-toggle { display: none; text-decoration: underline; text-underline-offset: 5px; }
	.research {
		margin-bottom: 36px;
		padding-bottom: 28px;
		border-bottom: 1px solid var(--line-mid);
	}
	.research h1 {
		margin-bottom: 18px;
		font: 500 clamp(28px, 4vw, 44px)/1.1 var(--font-chrome);
		color: var(--text);
		letter-spacing: normal;
		text-transform: none;
	}
	.spread {
		margin-top: 18px;
		display: grid;
		grid-template-columns: minmax(190px, 1fr) minmax(0, 2fr);
		align-items: start;
		gap: 20px 46px;
	}
	.questions h2,
	.research h3 {
		font: 400 18px var(--font-chrome);
		text-transform: none;
		letter-spacing: normal;
	}
	.questions a {
		display: block;
		padding: 15px 0;
		color: var(--text-dim);
		overflow-wrap: anywhere;
		min-height: 44px;
		border-bottom: 1px solid var(--line-dim);
		line-height: 1.35;
	}
	.questions a[aria-current] {
		text-decoration: underline;
		color: var(--scan-hot);
	}
	article h2 {
		font: 500 clamp(19px, 2vw, 23px)/1.38 var(--font-mono);
		margin: 10px 0 18px;
		text-transform: none;
		letter-spacing: normal;
		overflow-wrap: anywhere;
	}
	.research a.permalink {
		color: var(--text);
	}
	article { min-width: 0; overflow-wrap: anywhere; }
	article p,
	article h3 {
		margin: 10px 0;
	}
	small,
	.meta {
		display: block;
		color: #aec2c9;
		font-size: 13px;
	}
	summary {
		min-height: 44px;
		align-content: center;
		color: var(--scan-hot);
		cursor: pointer;
		border-top: 1px solid var(--line-dim);
	}
	ul {
		padding: 0;
		list-style: none;
		margin: 0;
	}
	li {
		padding: 8px 0;
		overflow-wrap: anywhere;
	}
	.coral {
		display: flex;
		align-items: center;
		flex-wrap: wrap;
		gap: 0 12px;
	}
	.coral a {
		display: inline-flex;
		align-items: center;
		min-height: 44px;
		font-size: 14px;
	}
	@media (max-width: 720px) {
		.spread {
		margin-top: 18px;
			grid-template-columns: minmax(0, 1fr);
			gap: 18px;
		}
		.questions.collapsed { display: none; }
		.question-toggle { display: block; margin-bottom: 8px; }
	}
</style>
