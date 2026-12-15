<script lang="ts">
	import { onMount } from 'svelte';
	import fragment from './orb.frag?raw';

	let { expanded = false, toggle }: { expanded?: boolean; toggle?: () => void } = $props();
	let started = 0;
	let canvas: HTMLCanvasElement;
	let ready = $state(false);
	let held = false;
	let redraw = () => {};

	function hold(value: boolean) {
		if (held === value) return;
		held = value;
		redraw();
	}
	let x = 0, y = 0;

	function aim(event: PointerEvent) {
		const rect = (event.currentTarget as HTMLElement).getBoundingClientRect();
		x = 2 * (event.clientX - rect.left) / rect.width - 1;
		y = 1 - 2 * (event.clientY - rect.top) / rect.height;
	}

	onMount(() => {
		const gl = canvas.getContext('webgl', { antialias: false, alpha: false });
		if (!gl) return;
		const program = gl.createProgram()!;
		function attach(type: number, source: string) {
			if (!gl) return;
			const shader = gl.createShader(type)!;
			gl.shaderSource(shader, source);
			gl.compileShader(shader);
			gl.attachShader(program, shader);
			gl.deleteShader(shader);
		}
		attach(gl.VERTEX_SHADER, 'attribute vec2 p; void main(){gl_Position=vec4(p,0.,1.);}');
		attach(gl.FRAGMENT_SHADER, fragment);
		gl.linkProgram(program);
		if (!gl.getProgramParameter(program, gl.LINK_STATUS)) {
			console.warn(gl.getProgramInfoLog(program));
			gl.deleteProgram(program);
			return;
		}
		gl.useProgram(program);
		const buffer = gl.createBuffer();
		gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
		gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1,-1,3,-1,-1,3]), gl.STATIC_DRAW);
		const position = gl.getAttribLocation(program, 'p');
		gl.enableVertexAttribArray(position);
		gl.vertexAttribPointer(position, 2, gl.FLOAT, false, 0, 0);
		const uniform = (key: string) => gl.getUniformLocation(program, key);
		const size = uniform('size'), time = uniform('time'), charge = uniform('charge'), point = uniform('touchPoint');
		const reduced = matchMedia('(prefers-reduced-motion: reduce)');
		let visible = false, frame = 0, last = 0, elapsed = 0, power = 0, dx = 0, dy = 0;
		const draw = (now: number) => {
			if (!visible) return;
			if (toggle && !reduced.matches) frame = requestAnimationFrame(draw);
			if (last && now-last < 32) return;
			const dt = Math.min(.08, (now-last)/1000);
			last = now;
			if (!reduced.matches) elapsed += dt;
			power += (Number(held)-power)*(1-Math.exp(-dt*(held ? .8 : 3)));
			dx += (x-dx)*dt*9;
			dy += (y-dy)*dt*9;
			gl.uniform1f(time, elapsed);
			gl.uniform1f(charge, reduced.matches ? Number(held) : power);
			gl.uniform2f(point, reduced.matches ? 0 : dx, reduced.matches ? 0 : dy);
			gl.drawArrays(gl.TRIANGLES, 0, 3);
			ready = true;
		};
		function refresh() {
			cancelAnimationFrame(frame);
			last = 0;
			frame = requestAnimationFrame(draw);
		}
		redraw = () => {
			if (reduced.matches) refresh();
		};
		const resize = new ResizeObserver(() => {
			const ratio = Math.min(devicePixelRatio, 1.7, 1500 / canvas.clientWidth);
			canvas.width = canvas.clientWidth * ratio;
			canvas.height = canvas.clientHeight * ratio;
			gl.viewport(0, 0, canvas.width, canvas.height);
			gl.uniform2f(size, canvas.width, canvas.height);
			refresh();
		});
		const view = new IntersectionObserver(([entry]) => {
			visible = entry.isIntersecting;
			refresh();
		});
		view.observe(canvas);
		resize.observe(canvas);
		reduced.addEventListener('change', refresh);
		return () => {
			view.disconnect();
			resize.disconnect();
			reduced.removeEventListener('change', refresh);
			cancelAnimationFrame(frame);
			gl.deleteBuffer(buffer);
			gl.deleteProgram(program);
		};
	});
</script>

<canvas class:ready bind:this={canvas} aria-hidden="true"></canvas>
{#if toggle}
<button aria-label={expanded ? 'Return to the orb' : 'About Phi. Hold to charge the orb'}
	aria-controls="about" aria-expanded={expanded}
	onclick={(event) => {
		if (event.detail === 0 || event.timeStamp - started < 450) toggle?.();
	}}
	onpointerdown={(e) => { started = e.timeStamp; e.currentTarget.setPointerCapture(e.pointerId); hold(true); }}
	onpointermove={aim} onpointerleave={() => { x = y = 0; }}
	onlostpointercapture={() => hold(false)}
	onkeydown={(e) => { if (e.key === ' ' || e.key === 'Enter') hold(true); }}
	onkeyup={() => hold(false)} onblur={() => hold(false)}
></button>
{:else if !ready}
	<span aria-hidden="true"></span>
{/if}

<style>
	canvas, button, span { position: absolute; }
	canvas { inset: 0; width: 100%; height: 100%; opacity: 0; pointer-events: none; }
	button, span {
		left: 50%; top: 50%; transform: translate(-50%, -50%);
		width: 66.667%; aspect-ratio: 1; border: none; border-radius: 50%;
		background: radial-gradient(circle, #fff, transparent 52%),
			conic-gradient(#64edff, #9688ff, #ff94ca, #ffdb96, #79ffda, #64edff);
		box-shadow: inset 0 0 28px white, 0 0 90px #87dbff66;
	}
	span { box-shadow: inset 0 0 4px white; }
	canvas.ready {
		opacity: 1; z-index: 1;
	}
	button:focus-visible { outline: 2px solid white; outline-offset: 12px; z-index: 2; }
	canvas.ready + button { background: transparent; box-shadow: none; }
	button:active { filter: brightness(1.35); }
</style>
