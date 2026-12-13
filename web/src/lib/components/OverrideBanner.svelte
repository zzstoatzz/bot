<script lang="ts">
	import { onMount } from 'svelte';
	import { fetchOverride, type Override } from '$lib/operator/override';

	let override = $state<Override | null>(null);

	onMount(() => {
		void fetchOverride().then(value => override = value);
		// keep it roughly as fresh as the bot's own 60s TTL
		const timer = setInterval(async () => {
			override = await fetchOverride();
		}, 60_000);
		return () => clearInterval(timer);
	});
</script>

{#if override?.active}
	<div class="override-banner" role="status">
		<span class="dot"></span>
		operator override active — phi's outward actions are held. {override.message}
	</div>
{/if}

<style>
	.override-banner {
		position:fixed;inset:auto 12px var(--chrome-bottom);z-index:11;max-height:25dvh;overflow:auto;background-color:#112132;border-radius:16px;
		padding: 0.5rem 1rem;
		box-shadow:var(--sheen);
		border-bottom: 1px solid #e0a458;
		color: inherit;
		text-decoration: none;
		font-size: 0.9em;
		line-height: 1.4;
	}
	.dot {
		display: inline-block;
		width: 0.55em;
		height: 0.55em;
		border-radius: 50%;
		background: #e0a458;
		margin-right: 0.5em;
		animation: pulse 2s ease-in-out infinite;
	}
	@keyframes pulse {
		50% {
			opacity: 0.3;
		}
	}
</style>
