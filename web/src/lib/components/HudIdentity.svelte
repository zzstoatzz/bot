<script lang="ts">
	import { onMount, onDestroy } from 'svelte';
	import Orb from './Orb.svelte';
	import { getHealth } from '$lib/api';
	import type { HealthInfo } from '$lib/types';

	let health = $state<HealthInfo | null>(null);
	let healthTimer: ReturnType<typeof setInterval> | null = null;

	async function pollHealth() {
		try {
			health = await getHealth();
		} catch {
			health = null;
		}
	}

	onMount(() => {
		pollHealth();
		healthTimer = setInterval(pollHealth, 15_000);
	});

	onDestroy(() => {
		if (healthTimer) clearInterval(healthTimer);
	});

	const status = $derived.by(() => {
		if (!health) return { color: 'var(--text-dim)', label: 'status unavailable' };
		if (health.status === 'degraded') return { color: 'var(--danger)', label: 'model unavailable' };
		if (health.status !== 'healthy') return { color: 'var(--danger)', label: 'stalled' };
		if (health.paused) return { color: 'var(--warn)', label: 'paused' };
		if (health.polling_active) return { color: '#76f7c7', label: 'online' };
		return { color: 'var(--text-dim)', label: 'idle' };
	});
</script>

<a href="/" aria-label="Phi home">
	<div class="mark"><Orb /></div>
	<strong>Phi</strong>
	<span><i style:color={status.color}></i>{status.label}</span>
</a>

<style>
	a, span { display: flex; align-items: center; }
	a { min-height: 44px; color: var(--text); width: fit-content; }
	.mark { width: 48px; aspect-ratio: 1; position: relative; }
	strong { font: 20px Chicago, monospace; }
	span { margin-left: 12px; gap: 6px; font-size: 12px; color: var(--text-dim); }
	i { width: 6px; height: 6px; border-radius: 50%; background: currentColor; }
	@media (min-width: 761px) and (max-width: 1000px) { span { display: none; } }
</style>
