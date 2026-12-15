<script lang="ts">
	import { whileVisible } from '$lib/reads';
	import Orb from './Orb.svelte';
	import { runtime, pollHealth } from '$lib/runtime.svelte';
	const health=$derived(runtime.health);

	const status = $derived.by(() => {
		if (!health) return { color: 'var(--text-dim)', label: 'status unavailable' };
		if (health.status === 'degraded') return { color: 'var(--danger)', label: 'degraded' };
		if (health.status !== 'healthy') return { color: 'var(--danger)', label: health.status };
		if (health.paused) return { color: 'var(--warn)', label: 'paused' };
		if (health.polling_active) return { color: '#76f7c7', label: 'online' };
		return { color: 'var(--text-dim)', label: 'idle' };
	});
</script>

<a use:whileVisible={{ read: pollHealth, interval: 15_000 }} href="/" aria-label="Phi home">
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
