<script lang="ts">
	import { onMount, onDestroy } from 'svelte';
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
	<svg viewBox="0 0 40 40" fill="none" stroke="currentColor" aria-hidden="true">
		<ellipse cx="20" cy="20" rx="12" ry="10" stroke-width="2.4"/>
		<path d="M20 2V38" stroke-width="2.4" stroke-linecap="round"/>
		<circle cx="20" cy="20" r="18" opacity=".52" stroke-dasharray="19 9.27" transform="rotate(15 20 20)"/>
	</svg>
	<strong>Phi</strong>
	<span><i style:color={status.color}></i>{status.label}</span>
</a>

<style>
	a,
	span {
		display: flex;
		align-items: center;
		gap: 9px;
	}
	a {
		width: fit-content;
		color: #ddfaff;
		min-height: 44px;
	}
	svg {
		width: 35px;
		color: #8cefff;
		filter: drop-shadow(0 0 6px #66daff66);
	}
	strong {
		font: 600 24px var(--font-chrome);
		letter-spacing: 0.14em;
		text-transform: uppercase;
	}
	span {
		margin-left: 13px;
		text-transform: uppercase;
		letter-spacing: 0.08em;
		gap: 6px;
		font: 12px var(--font-content);
		color: #abc6d7;
	}
	i {
		width: 4px;
		height: 11px;
		transform: skewX(-22deg);
		background: currentColor;
		box-shadow:
			-6px 0 currentColor,
			-12px 0 currentColor,
			0 0 8px currentColor;
	}
	@media (max-width: 930px) and (min-width: 761px) {
		span {
			display: none;
		}
	}
</style>
