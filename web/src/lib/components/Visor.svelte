<script lang="ts">
	// Longitude lines on a rippled sphere, projected with a tilted axis.
	function meridian(i: number) {
		const a = (Math.PI * 2 * i) / 76;
		const points = [];
		for (let j = 0; j <= 90; j++) {
			const t = (Math.PI * j) / 90;
			const u = a + 2.1 * Math.sin(t * 2 + a * 0.65) + 0.32 * Math.sin(a * 3 - t * 4);
			const radius = 124 + 8 * Math.sin(3 * u + t * 5) * Math.sin(t);
			const x = radius * Math.sin(t) * Math.cos(u);
			const y = radius * Math.cos(t);
			const z = radius * Math.sin(t) * Math.sin(u);
			points.push(`${x.toFixed(1)},${(y * 0.72 + z * 0.69).toFixed(1)}`);
		}
		return points.join(' ');
	}
	const threads = Array.from({ length: 76 }, (_, i) => meridian(i));
</script>

<svg aria-hidden="true" viewBox="-240 -240 480 480" fill="none">
	<defs>
		<radialGradient id="aura"><stop stop-color="#24d8ff" stop-opacity=".65"/><stop offset=".58" stop-color="#008cdd" stop-opacity=".27"/><stop offset="1" stop-color="#007ddf" stop-opacity="0"/></radialGradient>
		<radialGradient id="lens" cx=".45" cy=".4" r=".63">
			<stop stop-color="#072647"/><stop offset=".57" stop-color="#063655"/>
			<stop offset=".77" stop-color="#0e749b"/><stop offset=".86" stop-color="#52d4e7"/>
			<stop offset=".9" stop-color="#0b7797"/><stop offset=".97" stop-color="#043c68"/><stop offset="1" stop-color="#a1f6ff"/>
		</radialGradient>
		<linearGradient id="stream" x1="0" y1=".2" x2="1" y2=".8">
			<stop stop-color="#fff"/><stop offset=".16" stop-color="#a6faff"/>
			<stop offset=".38" stop-color="#4ce0ff" stop-opacity=".13"/><stop offset=".68" stop-color="#5edaff" stop-opacity=".16"/>
			<stop offset=".89" stop-color="#9cffff"/><stop offset="1" stop-color="#fff"/>
		</linearGradient>
		<linearGradient id="shine" x1=".15" y1="0" x2=".7" y2=".8">
			<stop stop-color="#f8ffff"/><stop offset=".21" stop-color="#90eaff" stop-opacity=".48"/>
			<stop offset=".6" stop-color="#e0ffff" stop-opacity=".04"/><stop offset=".95" stop-color="#76fff8" stop-opacity=".44"/>
		</linearGradient>
		<clipPath id="rim"><circle r="128"/></clipPath>
	</defs>
	<circle r="239" fill="url(#aura)"/>
	<g stroke="#87dbff">
		<circle r="209" opacity=".14"/>
		<circle r="196" opacity=".48" stroke-dasharray="1 7.552"/>
		<circle r="184" opacity=".28" stroke-dasharray="125 8 3 8" transform="rotate(-19)"/>
		<circle r="167" opacity=".22" stroke-width="6" stroke-dasharray="1 4"/>
		<circle r="156" opacity=".44" stroke-dasharray="89 33" transform="rotate(8)"/>
		<circle r="140" opacity=".48"/>
	</g>
	{#each [0,90,180,270] as deg}
		<g transform="rotate({deg})">
			<path d="M-52 -191Q0 -205 52 -191" stroke="#95eaff" stroke-width="2"/>
			<path d="M-4 -207L0 -201L4 -207Z" fill="#ffc787"/>
			<path d="M0 -193V-176M-10 -182H10" stroke="#9cdcf4"/>
		</g>
	{/each}
	<circle r="128" fill="url(#lens)" stroke="#c1faff" stroke-width="2"/>
	<g clip-path="url(#rim)">
		<g class="flow">
			{#each threads as line}
				<polyline points={line} stroke="url(#stream)" stroke-width=".87" opacity=".66"/>
			{/each}
		</g>
		<path d="M-122 40A127 127 0 0 1 118 -49Q-74 -95 -122 40" fill="url(#shine)"/>
		<path d="M-95 82Q38 133 125 -30A127 127 0 0 1 -95 82" fill="url(#shine)"/>
		<circle r="123" stroke="url(#shine)" stroke-width="5"/>
	</g>
	<ellipse rx="164" ry="55" transform="rotate(-31)" stroke="url(#stream)" stroke-width="1.35"/>
	<circle cx="136" cy="-85" r="3.5" fill="#f8ffff"/>
	<g class="mark" stroke="#edffff" stroke-width="5" stroke-linecap="round">
		<ellipse rx="39" ry="32"/><path d="M0 -60V60"/>
	</g>
</svg>

<style>
	svg {
		display: block;
		width: 100%;
		overflow: visible;
	}
	.mark {
		filter: drop-shadow(0 0 7px #61eaff);
	}
	.flow {
		animation: drift 100s linear infinite;
	}
	@keyframes drift {
		to {
			transform: rotate(360deg);
		}
	}
	@media (prefers-reduced-motion: reduce) {
		.flow {
			animation: none;
		}
	}
</style>
