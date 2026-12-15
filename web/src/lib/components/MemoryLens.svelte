<script lang="ts">
	import type { AtlasPreview } from '$lib/atlas-preview';
	import { atlasPalette } from '$lib/atlas-palette';
	import { sampleKinds } from '$lib/atlas-sample';

	let { preview, large = false }: { preview: AtlasPreview; large?: boolean } = $props();
	const uid = $props.id();
	let keyboard = $state(false);
	let canvas: HTMLCanvasElement;
	let width = $state(0);
	let height = $state(0);
	let focus = $state<{ x: number; y: number } | null>(null);
	const dots = $derived(preview.dots.map(([u, v, kind]) => ({
		x: 6 + u * (width - 12), y: 6 + v * (height - 12), kind
	})));
	const radius = $derived(Math.min(width / 6, height * .39, 72));
	const nearby = $derived.by(() => {
		const lens = focus;
		return lens ? preview.dots.filter((_, i) =>
			Math.hypot(dots[i].x - lens.x, dots[i].y - lens.y) < radius) : [];
	});
	const kinds = $derived(sampleKinds(nearby));

	function inspect(event: PointerEvent) {
		keyboard = false;
		const rect = canvas.getBoundingClientRect();
		focus = { x: event.clientX - rect.left, y: event.clientY - rect.top };
	}

	function move(event: KeyboardEvent) {
		if (!event.key.startsWith('Arrow')) return;
		keyboard = true;
		event.preventDefault();
		const { x, y } = focus ?? { x: width / 2, y: height / 2 };
		const dx = Number(event.key === 'ArrowRight') - Number(event.key === 'ArrowLeft');
		const dy = Number(event.key === 'ArrowDown') - Number(event.key === 'ArrowUp');
		focus = { x: Math.max(0, Math.min(width, x + dx * 16)), y: Math.max(0, Math.min(height, y + dy * 16)) };
	}

	$effect(() => {
		if (!width || !height) return;
		const ctx = canvas.getContext('2d');
		if (!ctx) return;
		const ratio = Math.min(devicePixelRatio, 2);
		canvas.width = Math.round(width * ratio);
		canvas.height = Math.round(height * ratio);
		ctx.scale(ratio, ratio);
	});

	$effect(() => {
		const ctx = canvas.getContext('2d');
		if (!ctx) return;
		const lens = focus;
		const points = dots;
		const w = width, h = height, r = radius;
		const frame = requestAnimationFrame(() => {
			ctx.clearRect(0, 0, w, h);
			for (const point of points) {
				const { x, y, kind } = point;
				const distance = lens ? Math.hypot(x - lens.x, y - lens.y) : Infinity;
				const strength = Math.max(0, 1 - distance / r);
				const magnify = 1 + .95 * strength;
				ctx.globalAlpha = !lens ? .78 : strength ? 1 : .28;
				ctx.fillStyle = (atlasPalette[kind] ?? atlasPalette.other).core;
				ctx.beginPath();
				ctx.arc(lens ? lens.x + (x - lens.x) * magnify : x,
					lens ? lens.y + (y - lens.y) * magnify : y, 1 + strength * 1.6, 0, Math.PI * 2);
				ctx.fill();
			}
			if (lens) {
				ctx.globalAlpha = 1;
				ctx.strokeStyle = '#a2e5da77';
				ctx.beginPath();
				ctx.arc(lens.x, lens.y, r, 0, Math.PI * 2);
				ctx.stroke();
			}
		});
		return () => cancelAnimationFrame(frame);
	});
</script>

<button class:large aria-describedby={uid} aria-label="Inspect sampled memories. use arrow keys to move the lens."
	onpointerdown={inspect} onpointermove={inspect}
	onpointerleave={e => { if (e.pointerType === 'mouse') focus = null; }}
	onkeydown={move} onblur={() => focus = null}
	onclick={e => { if (!e.detail) { keyboard = true; focus = focus ? null : { x: width / 2, y: height / 2 }; } }}>
	<canvas bind:this={canvas} bind:clientWidth={width} bind:clientHeight={height}></canvas>
</button>
<div class="readout" id={uid} aria-atomic="true" aria-live={keyboard ? "polite" : "off"}>
	{#if focus}
		{#each kinds as group}
			<span style:color={group.color}>{group.count} {group.label}</span>
		{:else}no sampled points here{/each}
	{:else}
		tap or hover · {preview.dots.length} sampled points
	{/if}
</div>

<style>
	button {
		display: block; width: 100%; padding: 0; border: 0; background: transparent;
		height: clamp(102px, 30vw, 140px); cursor: crosshair; touch-action: pan-y pinch-zoom;
	}
	button.large { height: min(52dvh, 460px); }
	canvas { display: block; width: 100%; height: 100%; }
	.readout { display: flex; flex-wrap: wrap; gap: 0 12px; min-height: 2.8em; margin-top: 6px; color: var(--text-dim); font: 0.875rem/1.4 var(--font-content); }
</style>
