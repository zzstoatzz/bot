<script lang="ts">
	import { publicPage, publicRecord } from '$lib/provenance';
	import { absoluteCT } from '$lib/time';
	import bluesky from '$lib/marks/bluesky.png';
	import library from '$lib/marks/semble.ico';
	import blog from '$lib/marks/greengale.png';
	import at from '$lib/marks/atproto.ico';

	const marks = { Bluesky: bluesky, 'semble.so': library, 'greengale.app': blog, 'AT Protocol': at };
	let {
		uri,
		text,
		time,
		destination,
		compact = false
	}: {
		uri: string;
		text: string;
		time?: string;
		destination?: string | null;
		compact?: boolean;
	} = $props();
	const record = $derived(publicRecord(uri));
	const original = $derived(publicPage(destination));
</script>

<div class="record" class:compact>
	{#snippet body()}
		<span class="meta">
			{#if record}
				<img alt="" src={marks[record.service]} width="16" height="16" />
				{record.service} · {record.label}{record.own ? ' by Phi' : ''}
			{:else}record unavailable{/if}
			{#if time && absoluteCT(time)}<time datetime={time}>{absoluteCT(time)}</time>{/if}
		</span>
		<span class="excerpt">{text || 'untitled record'}</span>
	{/snippet}
	{#if record}<a
			class="source"
			href={record.href}
			title={'open in ' + record.viewer}
			target="_blank"
			rel="noreferrer">{@render body()}</a
		>
	{:else}{@render body()}{/if}
	{#if original}<a class="original" href={original.href} target="_blank" rel="noreferrer"
			>saved from {original.hostname} ↗</a
		>{/if}
</div>

<style>
	.record {
		overflow-wrap: anywhere;
		padding: 9px 0;
	}
	.record .source {
		color: inherit;
		display: block;
		min-height: 44px;
	}
	.meta {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 3px 6px;
		color: var(--text-mid);
		font-size: 0.875rem;
		line-height: 1.6;
	}
	img {
		border-radius: 3px;
	}
	time {
		margin-left: auto;
		color: var(--text-dim);
		font-variant-numeric: tabular-nums;
	}
	.excerpt {
		display: block;
		white-space: pre-wrap;
		margin-top: 4px;
		line-height: 1.5;
	}
	.compact .excerpt {
		display: -webkit-box;
		-webkit-line-clamp: 2;
		line-clamp: 2;
		-webkit-box-orient: vertical;
		overflow: hidden;
	}
	.source:hover .excerpt,
	.source:focus-visible .excerpt {
		text-decoration: underline;
		text-underline-offset: 4px;
	}
	.original {
		display: inline-flex;
		align-items: center;
		min-height: 44px;
		font-size: 0.9rem;
		text-decoration: underline;
	}
</style>
