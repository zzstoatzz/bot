<script lang="ts">
	import type { AtlasPreview } from '$lib/atlas-preview';
	import type { AtlasCluster } from '$lib/types';
	import { atlasPalette } from '$lib/atlas-palette';
	import { tilePoints } from '$lib/atlas-map';

	let { preview, focus }: { preview: AtlasPreview; focus?: AtlasCluster } = $props();
	let canvas: HTMLCanvasElement;
	let width = $state(0);
	let height = $state(0);
	const sample = $derived(tilePoints(preview, width, height));

	$effect(() => {
		if (!canvas || !width || !height) return;
		const ctx = canvas.getContext('2d');
		if (!ctx) return;
		const dpr = Math.min(devicePixelRatio, 2);
		canvas.width = Math.round(width * dpr);
		canvas.height = Math.round(height * dpr);
		ctx.scale(dpr, dpr);
		const { points, project } = sample;
		for (const { x, y, kind } of points) {
			const color = (atlasPalette[kind] ?? atlasPalette.other).core;
			ctx.fillStyle = color + '17';
			ctx.fillRect(x - 2.5, y - 2.5, 5, 5);
			ctx.fillStyle = color;
			ctx.fillRect(x - 0.8, y - 0.8, 1.6, 1.6);
		}
		if (focus?.x != null && focus?.y != null) {
			const { x, y } = project(focus.x, focus.y);
			ctx.strokeStyle = '#fff';
			ctx.beginPath();
			ctx.arc(x, y, 10, 0, 2 * Math.PI);
			ctx.stroke();
		}
	});
</script>

<canvas bind:this={canvas} bind:clientWidth={width} bind:clientHeight={height} aria-hidden="true"
></canvas>

<style>
	canvas {
		width: 100%;
		height: auto;
		aspect-ratio: 1.2;
		display: block;
	}
</style>
