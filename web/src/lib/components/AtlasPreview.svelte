<script lang="ts">
	import type { AtlasPreview } from '$lib/atlas-preview';
	import { sampleKinds } from '$lib/atlas-sample';

	let { preview, center, opening, onclick }: {
		center?: readonly [number, number];
		preview: AtlasPreview;
		opening: boolean;
		onclick: () => void;
	} = $props();

	let canvas = $state<HTMLCanvasElement>();
	let width = $state(0);
	let height = $state(0);
	let selected = $state('');
	const groups = $derived(sampleKinds(preview.dots));
	const focus = $derived(groups.find(group => group.label === selected));
	const date = $derived(preview.generated_at ? new Date(preview.generated_at) : null);

	$effect(() => {
		if (!canvas || !width || !height) return;
		const ctx = canvas.getContext('2d');
		if (!ctx) return;
		const ratio = Math.min(window.devicePixelRatio, 2);
		canvas.width = Math.round(width * ratio);
		canvas.height = Math.round(height * ratio);
		ctx.scale(ratio, ratio);
		const x = (v: number) => 10 + v * (width - 20);
		const y = (v: number) => 10 + v * (height - 20);
		ctx.globalCompositeOperation = 'source-over';
		for (const group of groups) {
			const dim = focus && group !== focus;
			const radius = focus === group ? 1.9 : 1.28;
			const halo = ctx.createRadialGradient(0, 0, 0, 0, 0, 10);
			halo.addColorStop(0, group.color + '24');
			halo.addColorStop(1, group.color + '00');
			for (const [u, v, kind] of preview.dots) {
				if (!group.kinds.includes(kind)) continue;
				ctx.save();
				ctx.translate(x(u), y(v));
				if (!dim) {
					ctx.fillStyle = halo;
					ctx.fillRect(-10, -10, 20, 20);
				}
				ctx.globalAlpha = dim ? 0.08 : 0.83;
				ctx.fillStyle = group.color;
				ctx.beginPath();
				ctx.arc(0, 0, radius, 0, Math.PI * 2);
				ctx.fill();
				ctx.restore();
			}
		}
		if (center) {
			ctx.globalCompositeOperation = 'source-over';
			ctx.strokeStyle = 'white';
			ctx.lineWidth = 1.5;
			ctx.beginPath();
			ctx.arc(x(center[0]), y(center[1]), 9, 0, 2 * Math.PI);
			ctx.stroke();
		}
	});
</script>

<div class="sample">
	<button class="map" {onclick} disabled={opening} aria-label="Explore memory atlas">
		{#if preview.dots.length}
			<canvas bind:this={canvas} bind:clientWidth={width} bind:clientHeight={height} aria-hidden="true"></canvas>
		{:else}
			Map preview unavailable
		{/if}
		<span class="caption">
			<span>{preview.point_count.toLocaleString()} records in {preview.group_count} groups</span>
			{#if date && Number.isFinite(+date)}<time datetime={date.toISOString()}>{date.toLocaleDateString('en', {month: 'short', day: 'numeric', year: 'numeric'})}</time>{/if}
		</span>
	</button>
	{#if groups.length}
		<div class="bar" aria-hidden="true">
			{#each groups as group}
				<i style:flex={group.count} style:background={group.color} class:dim={focus && focus !== group}></i>
			{/each}
		</div>
		<div class="legend" role="group" aria-label="Highlight a record type in the sample">
			{#each groups as group}
				<button style:color={group.color} aria-pressed={focus === group}
					onclick={() => selected = focus === group ? '' : group.label}>
					{group.label} <span>{group.count}</span>
				</button>
			{/each}
		</div>
	{/if}
	<div class="foot">
		{#if groups.length}<span>{preview.dots.length} sampled points</span>{/if}
		<button {onclick} disabled={opening}>{opening ? 'Opening…' : 'Full atlas'}</button>
	</div>
</div>

<style>
	.sample { container-type: inline-size; font: 13px/1.45 var(--font-mono); color: var(--text-mid); }
	.sample button {
		background: transparent; padding: 0; border: 0; letter-spacing: normal;
		min-height: 44px; font: inherit; text-transform: none; color: inherit;
	}
	.map { width: 100%; display: block; text-align: left; }
	canvas { width: 100%; height: clamp(146px, 48cqw, 270px); display: block; }
	.caption, .foot { display: flex; justify-content: space-between; flex-wrap: wrap; align-items: center; gap: 2px 12px; }
	.caption { margin: 10px 0; color: var(--text); }
	time, .foot, .legend span { color: var(--text-dim); }
	.bar { display: flex; gap: 2px; height: 3px; border-radius: 4px; overflow: hidden; }
	.dim { opacity: .28; }
	.legend { display: flex; justify-content: space-between; gap: 0 6px; }
	.legend button { text-align: left; }
	.sample button:is(:hover, [aria-pressed=true]), .foot button {
		text-decoration: underline; text-underline-offset: 4px;
	}
	.foot button { color: var(--scan-hot); }
	@container (max-width: 460px) {
		.legend { display: grid; grid-template-columns: 1fr 1fr; column-gap: 18px; }
		.legend button { display: flex; justify-content: space-between; align-items: center; gap: 3px; }
	}
	@container (max-width: 315px) {
		.legend { font-size: 12px; column-gap: 10px; }
	}
</style>
